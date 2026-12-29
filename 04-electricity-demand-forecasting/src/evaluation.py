"""
Shared evaluation framework for ERCOT electricity demand forecasting.

Conventions
-----------
1. EIA timestamps are UTC and hour-ending.
2. Forecast origins occur at local midnight.
3. Each origin forecasts the next 24 elapsed hours.
4. Models may only use demand available before the publication cutoff.
5. Training, validation and test periods are chronological.
6. EIA day-ahead forecasts are provisional benchmarks until their
   historical publication availability has been verified.

Run from the project root:
    python -m src.evaluation
"""

import sys
from pathlib import Path
from time import perf_counter

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from config import settings


HORIZONS = np.arange(1, settings.FORECAST_HORIZON + 1)


# ============================================================
# 1. DATA LOADING
# ============================================================

def load_series(kind):
    """
    Load an audited hourly demand or forecast series.

    Parameters
    ----------
    kind : str
        'D' for actual demand or 'DF' for EIA day-ahead forecast.

    Returns
    -------
    pd.Series
        UTC-indexed, hourly series with missing hours represented by NaN.
    """

    if kind not in {"D", "DF"}:
        raise ValueError("kind must be 'D' or 'DF'")

    path = (
        ROOT
        / "data"
        / "processed"
        / f"{settings.BALANCING_AUTHORITY}_{kind}_audited.parquet"
    )

    if not path.exists():
        raise FileNotFoundError(f"Missing audited file: {path}")

    df = pd.read_parquet(path)

    required = {
        "timestamp_utc",
        "value_numeric",
        "invalid_value",
    }

    missing = required - set(df.columns)

    if missing:
        raise ValueError(f"Missing required columns: {missing}")

    timestamps = pd.to_datetime(
        df["timestamp_utc"],
        utc=True,
        errors="raise",
    )

    if timestamps.isna().any():
        raise ValueError("Null timestamps detected")

    if timestamps.duplicated().any():
        raise ValueError(
            "Duplicate timestamps detected in audited data"
        )

    valid = df["invalid_value"].eq(False)

    series = pd.Series(
        pd.to_numeric(
            df.loc[valid, "value_numeric"],
            errors="coerce",
        ).to_numpy(dtype=float),
        index=pd.DatetimeIndex(timestamps.loc[valid]),
        name=kind,
    )

    series = series.sort_index()

    if series.empty:
        raise ValueError(f"No valid observations for {kind}")

    if not np.isfinite(series.dropna().to_numpy()).all():
        raise ValueError("Nonfinite demand values detected")

    return series.asfreq("h")


# ============================================================
# 2. CHRONOLOGICAL SPLITS
# ============================================================

def make_splits(
    end_date=None,
    validation_days=None,
    test_days=None,
    start_date=None,
):
    """
    Create fixed chronological blocks of daily forecast origins.

    Returns
    -------
    dict
        train, validation and test origin DatetimeIndexes in UTC.
    """

    if end_date is None:
        end_date = settings.END_DATE_LOCAL

    if validation_days is None:
        validation_days = settings.VALIDATION_DAYS

    if test_days is None:
        test_days = settings.TEST_DAYS

    if start_date is None:
        start_date = settings.START_DATE[:10]

    if not isinstance(validation_days, (int, np.integer)):
        raise ValueError("validation_days must be an integer")

    if not isinstance(test_days, (int, np.integer)):
        raise ValueError("test_days must be an integer")

    if validation_days <= 0 or test_days <= 0:
        raise ValueError("Validation and test days must be positive")

    days = pd.date_range(
        start=start_date,
        end=end_date,
        freq="D",
    )

    n_holdout = validation_days + test_days

    if len(days) <= n_holdout:
        raise ValueError(
            "Not enough days for the requested splits"
        )

    origins = (
        days
        .tz_localize(settings.LOCAL_TIMEZONE)
        .tz_convert("UTC")
    )

    return {
        "train": origins[:-n_holdout],
        "validation": origins[-n_holdout:-test_days],
        "test": origins[-test_days:],
    }


def target_times(origin):
    """
    Return target timestamps for a forecast origin.

    Targets are origin + 1 hour through origin + horizon hours.
    """

    return pd.DatetimeIndex([
        origin + pd.Timedelta(hours=int(h))
        for h in HORIZONS
    ])


def training_data(series, splits):
    """
    Return training observations strictly before validation begins.

    The first validation origin is excluded.
    """

    start = splits["train"][0]
    validation_start = splits["validation"][0]

    return series.loc[
        (series.index >= start)
        & (series.index < validation_start)
    ].copy()


# ============================================================
# 3. INFORMATION AVAILABILITY
# ============================================================

def history(
    series,
    origin,
    lag_hours=None,
):
    """
    Return demand observations available at forecast origin.

    Publication lag determines the latest accessible observation.
    """

    if lag_hours is None:
        lag_hours = settings.PUBLICATION_LAG_HOURS

    if not np.isfinite(lag_hours) or lag_hours < 0:
        raise ValueError(
            "Publication lag must be finite and nonnegative"
        )

    cutoff = origin - pd.Timedelta(hours=lag_hours)

    return series.loc[:cutoff].copy()


def target_matrix(series, origins):
    """
    Convert an hourly series into a forecast target matrix.

    Rows: forecast origins
    Columns: forecast horizons
    """

    rows = [
        series.reindex(target_times(origin)).to_numpy(
            dtype=float
        )
        for origin in origins
    ]

    return pd.DataFrame(
        rows,
        index=origins,
        columns=HORIZONS,
    )


def complete_origins(series, origins):
    """
    Return origins whose complete target horizons are available.
    """

    matrix = target_matrix(series, origins)

    return matrix.index[
        np.isfinite(matrix.to_numpy(dtype=float)).all(axis=1)
    ]


# ============================================================
# 4. SEASONAL NAIVE BASELINES
# ============================================================

def seasonal_naive(
    series,
    origins,
    season,
    lag_hours=None,
):
    """
    Generate seasonal naive forecasts without future leakage.

    For each target:
        forecast = demand at target - season

    If that observation was not published by the origin,
    step backward by another seasonal interval.
    """

    if lag_hours is None:
        lag_hours = settings.PUBLICATION_LAG_HOURS

    if not isinstance(season, (int, np.integer)) or season <= 0:
        raise ValueError("Season must be a positive integer")

    rows = []

    for origin in origins:

        seen = history(
            series,
            origin,
            lag_hours=lag_hours,
        )

        cutoff = origin - pd.Timedelta(hours=lag_hours)

        row = []

        for target in target_times(origin):

            source = target - pd.Timedelta(hours=season)

            while source > cutoff:
                source -= pd.Timedelta(hours=season)

            row.append(seen.get(source, np.nan))

        rows.append(row)

    return pd.DataFrame(
        rows,
        index=origins,
        columns=HORIZONS,
    )


# ============================================================
# 5. TRAINING-ONLY CONSTANTS
# ============================================================

def peak_threshold(train, quantile=None):
    """
    Calculate the high-demand threshold using training data only.
    """

    if quantile is None:
        quantile = settings.PEAK_QUANTILE

    if not np.isfinite(quantile) or not 0 < quantile < 1:
        raise ValueError(
            "Peak quantile must be strictly between 0 and 1"
        )

    values = train.dropna()

    if values.empty:
        raise ValueError("Training data is empty")

    return float(values.quantile(quantile))


def mase_scale(train, season=24):
    """
    Calculate the seasonal naive MAE denominator for MASE.
    """

    if not isinstance(season, (int, np.integer)) or season <= 0:
        raise ValueError("Season must be a positive integer")

    values = train.asfreq("h")

    scale = float(
        values.diff(season).abs().mean()
    )

    if not np.isfinite(scale) or scale <= 0:
        raise ValueError(
            "MASE scale must be finite and greater than zero"
        )

    return scale


# ============================================================
# 6. FORECAST METRICS
# ============================================================

def metrics(
    actual,
    predicted,
    scale,
    threshold,
):
    """
    Calculate forecast accuracy and peak-demand metrics.
    """

    a = np.asarray(actual, dtype=float)
    f = np.asarray(predicted, dtype=float)

    if (
        a.ndim != 2
        or f.ndim != 2
        or a.shape != f.shape
        or a.shape[1] != len(HORIZONS)
    ):
        raise ValueError(
            "Expected arrays shaped (origins, forecast horizon)"
        )

    if a.shape[0] == 0:
        raise ValueError("Cannot score empty forecasts")

    if not np.isfinite(a).all():
        raise ValueError("Actual values must be finite")

    if not np.isfinite(f).all():
        raise ValueError("Predictions must be finite")

    if not np.isfinite(scale) or scale <= 0:
        raise ValueError(
            "MASE scale must be finite and positive"
        )

    if not np.isfinite(threshold):
        raise ValueError("Peak threshold must be finite")

    denominator = np.abs(a).sum()

    if denominator <= 0:
        raise ValueError(
            "WAPE denominator must be greater than zero"
        )

    error = f - a
    absolute_error = np.abs(error)

    peak = a > threshold

    rows = np.arange(len(a))

    actual_peak = a.argmax(axis=1)
    forecast_peak = f.argmax(axis=1)

    return {
        "n_origins": int(len(a)),

        "MAE": float(absolute_error.mean()),

        "RMSE": float(
            np.sqrt(np.mean(error ** 2))
        ),

        "WAPE": float(
            absolute_error.sum() / denominator
        ),

        "MASE": float(
            absolute_error.mean() / scale
        ),

        "bias": float(error.mean()),

        "peak_MAE": (
            float(absolute_error[peak].mean())
            if peak.any()
            else None
        ),

        "n_peak_hours": int(peak.sum()),

        "daily_peak_MAE": float(
            absolute_error[rows, actual_peak].mean()
        ),

        "peak_timing_hit_rate": float(
            np.mean(
                np.abs(forecast_peak - actual_peak) <= 1
            )
        ),
    }


# ============================================================
# 7. MODEL SCORING
# ============================================================

def score(
    actual_series,
    predictions,
    scale,
    threshold,
    exclude=(),
):
    """
    Score a forecast matrix.

    Missing actual target hours are excluded.

    Missing predictions for retained origins raise an error.

    All models should use the same eligible origins.
    """

    if predictions.index.has_duplicates:
        raise ValueError("Duplicate forecast origins detected")

    if not predictions.columns.equals(
        pd.Index(HORIZONS)
    ):
        raise ValueError(
            "Prediction columns must match forecast horizons"
        )

    excluded = pd.DatetimeIndex(exclude)

    if excluded.tz is None:
        excluded = excluded.tz_localize("UTC")
    else:
        excluded = excluded.tz_convert("UTC")

    origins = predictions.index.difference(excluded)

    origins = complete_origins(
        actual_series,
        origins,
    )

    actual = target_matrix(
        actual_series,
        origins,
    )

    predicted = predictions.loc[
        origins,
        HORIZONS,
    ]

    return metrics(
        actual,
        predicted,
        scale,
        threshold,
    )


# ============================================================
# 8. TIMING UTILITY
# ============================================================

def timed(function, *args, **kwargs):
    """
    Measure execution time of a forecasting function.
    """

    start = perf_counter()

    result = function(*args, **kwargs)

    elapsed = perf_counter() - start

    return result, elapsed


# ============================================================
# 9. VALIDATION SANITY RUN
# ============================================================

def main():

    print("\nLoading audited ERCOT data...")

    demand = load_series("D")
    eia = load_series("DF")

    splits = make_splits()

    print("\nCHRONOLOGICAL SPLITS")

    for name, origins in splits.items():

        local = origins.tz_convert(
            settings.LOCAL_TIMEZONE
        )

        print(
            f"{name:11s}: "
            f"{len(origins):4d} origins | "
            f"{local[0].date()} to {local[-1].date()}"
        )

    train = training_data(demand, splits)

    scale = mase_scale(train)

    threshold = peak_threshold(train)

    print(
        f"\nMASE scale: {scale:,.2f}"
        f"\nPeak threshold: {threshold:,.2f}"
    )

    validation = splits["validation"]

    # EIA benchmark availability is not yet verified.
    # This is a retrospective comparison, not proof of
    # operationally achievable forecasting performance.

    models = {
        "Seasonal naive 24": seasonal_naive(
            demand,
            validation,
            season=24,
        ),

        "Seasonal naive 168": seasonal_naive(
            demand,
            validation,
            season=168,
        ),

        "EIA day-ahead (provisional)": target_matrix(
            eia,
            validation,
        ),
    }

    # Common evaluation origins for all three models.
    # This avoids comparing models on different days.

    eligible = complete_origins(
        demand,
        validation,
    )

    for predictions in models.values():
        eligible = eligible.intersection(
            predictions.index[
                np.isfinite(
                    predictions.to_numpy(dtype=float)
                ).all(axis=1)
            ]
        )

    if eligible.empty:
        raise ValueError(
            "No common complete validation origins"
        )

    excluded = validation.difference(eligible)

    results = {}

    for name, predictions in models.items():

        results[name] = score(
            demand,
            predictions,
            scale,
            threshold,
            exclude=excluded,
        )

    table = pd.DataFrame(results).T

    reports = ROOT / "reports"
    reports.mkdir(exist_ok=True)

    output = reports / "validation_scorecard.csv"

    table.to_csv(output)

    print("\nVALIDATION SCORECARD")
    print(table.round(3).to_string())

    print(f"\nSaved: {output}")
    print(f"Common evaluation origins: {len(eligible)}")
    print(f"Excluded validation origins: {len(excluded)}")

    print(
        "\nWARNING: EIA day-ahead publication availability "
        "has not been verified. Treat its score as provisional."
    )


if __name__ == "__main__":
    main()
