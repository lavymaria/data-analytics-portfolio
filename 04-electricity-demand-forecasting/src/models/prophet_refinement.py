import time
import logging

import numpy as np
import pandas as pd

from prophet import Prophet

from config import settings

from src.evaluation import (
    ROOT,
    HORIZONS,
    load_series,
    make_splits,
    history,
    target_times,
    target_matrix,
    metrics,
    mase_scale,
    peak_threshold,
    training_data,
)


# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

CANDIDATES = {
    "prophet_A_daily_180d": {
        "trailing_days": 180,
        "refit_every": 1,
    },

    "prophet_B_weekly_90d": {
        "trailing_days": 90,
        "refit_every": 7,
    },

    "prophet_C_daily_90d": {
        "trailing_days": 90,
        "refit_every": 1,
    },
}

OUT = ROOT / "reports" / "prophet_refinement"

LOG = logging.getLogger("cmdstanpy")
LOG.setLevel(logging.WARNING)


# --------------------------------------------------
# AVAILABLE HISTORY
# --------------------------------------------------

def available_history(series, origin, trailing_days):

    cutoff = origin - pd.Timedelta(
        hours=settings.PUBLICATION_LAG_HOURS
    )

    seen = history(series, origin)

    seen = seen.loc[
        seen.index <= cutoff
    ]

    n_hours = trailing_days * 24

    seen = seen.tail(n_hours)

    if len(seen) != n_hours:
        raise ValueError(
            f"Insufficient history at {origin}"
        )

    if seen.isna().any():
        raise ValueError(
            f"Missing demand observations at {origin}"
        )

    expected = pd.date_range(
        end=cutoff,
        periods=n_hours,
        freq="h",
        tz="UTC",
    )

    if not seen.index.equals(expected):
        raise ValueError(
            f"Non-consecutive history at {origin}"
        )

    return seen


# --------------------------------------------------
# FIT PROPHET
# --------------------------------------------------

def fit_prophet(seen):

    df = pd.DataFrame({
        "ds": seen.index.tz_localize(None),
        "y": seen.to_numpy(dtype=float),
    })

    model = Prophet(
        daily_seasonality=True,
        weekly_seasonality=True,
        yearly_seasonality=False,
        changepoint_prior_scale=0.05,
    )

    model.add_country_holidays(
        country_name="US"
    )

    model.fit(df)

    return model


# --------------------------------------------------
# VALIDATE ONE CANDIDATE
# --------------------------------------------------

def evaluate_candidate(
    name,
    config,
    series,
    origins,
    actual,
    scale,
    threshold,
):

    trailing_days = config["trailing_days"]
    refit_every = config["refit_every"]

    print("\n" + "=" * 60)
    print(f"RUNNING {name}")
    print("=" * 60)

    predictions_list = []

    model = None

    fit_seconds = 0.0
    fit_count = 0

    start = time.perf_counter()

    for i, origin in enumerate(origins):

        if model is None or i % refit_every == 0:

            seen = available_history(
                series,
                origin,
                trailing_days,
            )

            t0 = time.perf_counter()

            model = fit_prophet(seen)

            fit_seconds += (
                time.perf_counter() - t0
            )

            fit_count += 1

        targets = target_times(origin)

        future = pd.DataFrame({
            "ds": targets.tz_localize(None)
        })

        forecast = model.predict(future)

        values = forecast[
            "yhat"
        ].to_numpy(dtype=float)

        if len(values) != len(HORIZONS):
            raise ValueError(
                "Unexpected forecast length."
            )

        if not np.isfinite(values).all():
            raise ValueError(
                "Non-finite forecast values."
            )

        predictions_list.append(values)

        print(
            f"{name}: "
            f"{i + 1}/{len(origins)} origins",
            flush=True
        )

    predictions = pd.DataFrame(
        predictions_list,
        index=origins,
        columns=HORIZONS,
    )

    actual_values = actual.to_numpy(dtype=float)

    if predictions.shape != actual_values.shape:
        raise ValueError(
            "Prediction and actual shapes differ."
        )

    result = metrics(
        actual_values,
        predictions.to_numpy(),
        scale,
        threshold,
    )

    total_seconds = (
        time.perf_counter() - start
    )

    predictions.to_csv(
        OUT / f"{name}_predictions.csv"
    )

    scorecard = {
        "model": name,
        "trailing_days": trailing_days,
        "refit_every": refit_every,
        "fit_count": fit_count,
        "fit_seconds": fit_seconds,
        "total_seconds": total_seconds,
        **result,
    }

    print("\nRESULTS")

    for key, value in scorecard.items():
        print(f"{key}: {value}")

    return scorecard


# --------------------------------------------------
# MAIN
# --------------------------------------------------

def main():

    OUT.mkdir(
        parents=True,
        exist_ok=True
    )

    series = load_series("D")

    splits = make_splits()

    origins = pd.DatetimeIndex(
        splits["validation"]
    )

    train = training_data(
        series,
        splits
    )

    scale = mase_scale(train)
    threshold = peak_threshold(train)

    actual = target_matrix(
        series,
        origins
    )

    if not np.isfinite(
        actual.to_numpy(dtype=float)
    ).all():
        raise ValueError(
            "Missing validation actuals."
        )

    scorecards = []

    for name, config in CANDIDATES.items():

        scorecard = evaluate_candidate(
            name,
            config,
            series,
            origins,
            actual,
            scale,
            threshold,
        )

        scorecards.append(scorecard)

    comparison = pd.DataFrame(scorecards)

    comparison = comparison.sort_values(
        "MAE",
        ascending=True
    )

    comparison.to_csv(
        OUT / "prophet_refinement_comparison.csv",
        index=False
    )

    print("\n" + "=" * 60)
    print("PROPHET REFINEMENT COMPARISON")
    print("=" * 60)

    columns = [
        "model",
        "MAE",
        "RMSE",
        "WAPE",
        "MASE",
        "bias",
        "peak_MAE",
        "daily_peak_MAE",
        "peak_timing_hit_rate",
        "fit_seconds",
        "total_seconds",
    ]

    print(
        comparison[columns].to_string(
            index=False
        )
    )

    winner = comparison.iloc[0]

    print("\nBEST VALIDATION CANDIDATE")
    print(winner["model"])

    print("\nResults saved to:")
    print(OUT)


if __name__ == "__main__":
    main()