"""Shared evaluation harness. Every model is split and scored here.

Conventions
- Timestamps are UTC and hour-ending (EIA-930).
- An origin is local midnight. Its 24 targets are origin+1h ... origin+24h.
  On daylight saving days this is not exactly one local calendar day.
- At an origin, a model may only use demand up to origin - publication lag.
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


# ---- Data -------------------------------------------------------------
def load_series(kind):
    """Audited hourly series: 'D' (actual) or 'DF' (EIA day-ahead)."""
    path = (ROOT / "data" / "processed"
            / f"{settings.BALANCING_AUTHORITY}_{kind}_audited.parquet")
    df = pd.read_parquet(path)
    df = df.loc[~df["invalid_value"]]
    return df.set_index("timestamp_utc")["value_numeric"].sort_index().asfreq("h")


# ---- Splits -----------------------------------------------------------
def make_splits(end_date=settings.END_DATE_LOCAL,
                validation_days=settings.VALIDATION_DAYS,
                test_days=settings.TEST_DAYS,
                start_date=settings.START_DATE[:10]):
    """Fixed calendar blocks of daily origins, returned in UTC."""
    days = pd.date_range(start_date, end_date, freq="D")
    origins = days.tz_localize(settings.LOCAL_TIMEZONE).tz_convert("UTC")
    n_holdout = validation_days + test_days
    if len(origins) <= n_holdout:
        raise ValueError("Not enough days for the requested blocks")
    return {
        "train": origins[:-n_holdout],
        "validation": origins[-n_holdout:-test_days],
        "test": origins[-test_days:],
    }


def target_times(origin):
    return pd.DatetimeIndex([origin + pd.Timedelta(hours=int(h)) for h in HORIZONS])


def history(series, origin, lag_hours=settings.PUBLICATION_LAG_HOURS):
    """The only demand a model may see when forecasting from this origin."""
    return series.loc[:origin - pd.Timedelta(hours=lag_hours)]


def target_matrix(series, origins):
    """Rows are origins, columns are horizons 1..24. Missing hours are NaN."""
    rows = [series.reindex(target_times(o)).to_numpy(dtype=float) for o in origins]
    return pd.DataFrame(rows, index=origins, columns=HORIZONS)


def complete_origins(series, origins):
    """Origins with all 24 values present."""
    matrix = target_matrix(series, origins)
    return matrix.index[matrix.notna().all(axis=1)]


# ---- Reference forecast ----------------------------------------------
def seasonal_naive(series, origins, season,
                   lag_hours=settings.PUBLICATION_LAG_HOURS):
    """Same hour `season` hours earlier, stepping back further if that
    value was not yet published at the origin."""
    rows = []
    for origin in origins:
        seen = history(series, origin, lag_hours)
        cutoff = origin - pd.Timedelta(hours=lag_hours)
        row = []
        for t in target_times(origin):
            source = t - pd.Timedelta(hours=season)
            while source > cutoff:
                source -= pd.Timedelta(hours=season)
            row.append(seen.get(source, np.nan))
        rows.append(row)
    return pd.DataFrame(rows, index=origins, columns=HORIZONS)


# ---- Training-only constants -----------------------------------------
def training_data(series, splits):
    end = splits["validation"][0]      # midnight that starts validation
    return series.loc[splits["train"][0] + pd.Timedelta(hours=1):end]


def peak_threshold(train, quantile=settings.PEAK_QUANTILE):
    return float(train.quantile(quantile))


def mase_scale(train, season=24):
    """Training MAE of the plain seasonal-naive rule. season: 24 or 168."""
    return float(train.diff(season).abs().mean())


# ---- Metrics ----------------------------------------------------------
def metrics(actual, predicted, scale, threshold):
    a = np.asarray(actual, dtype=float)
    f = np.asarray(predicted, dtype=float)
    if a.shape != f.shape or a.ndim != 2 or a.shape[1] != len(HORIZONS):
        raise ValueError("Expected two arrays shaped (origins, 24)")
    if a.shape[0] == 0 or not np.isfinite(a).all() or not np.isfinite(f).all():
        raise ValueError("Empty or non-finite actuals or predictions")

    e = f - a
    abs_e = np.abs(e)
    peak = a > threshold
    rows = np.arange(len(a))
    actual_peak = a.argmax(axis=1)

    return {
        "n_origins": int(len(a)),
        "MAE": float(abs_e.mean()),
        "RMSE": float(np.sqrt(np.mean(e ** 2))),
        "WAPE": float(abs_e.sum() / np.abs(a).sum()),
        "MASE": float(abs_e.mean() / scale),
        "bias": float(e.mean()),
        "peak_MAE": float(abs_e[peak].mean()) if peak.any() else None,
        "n_peak_hours": int(peak.sum()),
        "daily_peak_MAE": float(abs_e[rows, actual_peak].mean()),
        "peak_timing_hit_rate": float(
            np.mean(np.abs(f.argmax(axis=1) - actual_peak) <= 1)),
    }


def score(actual_series, predictions, scale, threshold, exclude=()):
    """Score a predictions table (index=origins, columns=1..24).

    Origins with missing actuals are skipped. Pass the same `exclude`
    list to every model. A model with missing predictions raises an error
    rather than being scored on fewer days.
    """
    origins = predictions.index.difference(pd.DatetimeIndex(exclude, tz="UTC"))
    origins = complete_origins(actual_series, origins)
    return metrics(target_matrix(actual_series, origins),
                   predictions.loc[origins, HORIZONS], scale, threshold)


def timed(function, *args, **kwargs):
    start = perf_counter()
    result = function(*args, **kwargs)
    return result, perf_counter() - start


# ---- Sanity run (validation only, the test block stays untouched) -----
def main():
    demand, eia = load_series("D"), load_series("DF")
    splits = make_splits()
    for name, origins in splits.items():
        local = origins.tz_convert(settings.LOCAL_TIMEZONE)
        no_eia = len(origins) - len(complete_origins(eia, origins))
        print(f"{name:11s} {len(origins):4d} origins  "
              f"{local[0].date()} to {local[-1].date()}  "
              f"without full EIA forecast: {no_eia}")

    train = training_data(demand, splits)
    scale, threshold = mase_scale(train), peak_threshold(train)
    print(f"\nMASE scale (24 h): {scale:,.0f}   Peak threshold: {threshold:,.0f}")

    val = splits["validation"]
    exclude = val.difference(complete_origins(eia, val))
    models = {
        "Seasonal naive 24": seasonal_naive(demand, val, 24),
        "Seasonal naive 168": seasonal_naive(demand, val, 168),
        "EIA day-ahead": target_matrix(eia, val),
    }
    table = pd.DataFrame({
        name: score(demand, p, scale, threshold, exclude)
        for name, p in models.items()
    }).T
    out = ROOT / "reports"
    out.mkdir(exist_ok=True)
    table.to_csv(out / "validation_scorecard.csv")
    print("\nVALIDATION SCORECARD")
    print(table.astype(float).round(3).to_string())


if __name__ == "__main__":
    main()
