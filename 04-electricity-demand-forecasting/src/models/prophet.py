import time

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


REFIT_EVERY = 7
TRAILING_DAYS = 180


def available_history(series, origin):
    """
    Retrieve demand observations available
    at the forecast publication cutoff.
    """

    cutoff = origin - pd.Timedelta(
        hours=settings.PUBLICATION_LAG_HOURS
    )

    seen = history(series, origin)

    seen = seen.loc[
        seen.index <= cutoff
    ]

    seen = seen.tail(
        TRAILING_DAYS * 24
    )

    if len(seen) < TRAILING_DAYS * 24:
        raise ValueError(
            f"Insufficient Prophet history at {origin}"
        )

    if seen.isna().any():
        raise ValueError(
            f"Missing demand observations at {origin}"
        )

    expected = pd.date_range(
        end=cutoff,
        periods=TRAILING_DAYS * 24,
        freq="h",
        tz="UTC",
    )

    if not seen.index.equals(expected):
        raise ValueError(
            f"Non-consecutive history at {origin}"
        )

    return seen


def fit_prophet(seen):
    """
    Fit Prophet using UTC-naive timestamps.
    """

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


def main():

    series = load_series("D")
    splits = make_splits()

    origins = splits["validation"]

    train = training_data(
        series,
        splits
    )

    scale = mase_scale(train)
    threshold = peak_threshold(train)

    rows = []

    model = None

    fit_seconds = 0.0

    start = time.perf_counter()

    for i, origin in enumerate(origins):

        if model is None or i % REFIT_EVERY == 0:

            seen = available_history(
                series,
                origin
            )

            t0 = time.perf_counter()

            model = fit_prophet(seen)

            fit_seconds += (
                time.perf_counter() - t0
            )

            print(
                f"Refitted Prophet at origin {i + 1}",
                flush=True
            )

        targets = target_times(origin)

        future = pd.DataFrame({
            "ds": targets.tz_localize(None)
        })

        forecast = model.predict(future)

        predictions = forecast[
            "yhat"
        ].to_numpy(dtype=float)

        if len(predictions) != len(HORIZONS):
            raise ValueError(
                "Incorrect Prophet forecast length."
            )

        if not np.isfinite(predictions).all():
            raise ValueError(
                "Non-finite Prophet predictions."
            )

        rows.append(predictions)

        print(
            f"Prophet origin {i + 1}/{len(origins)}",
            flush=True
        )

    predictions = pd.DataFrame(
        rows,
        index=origins,
        columns=HORIZONS
    )

    actual = target_matrix(
        series,
        origins
    )

    if not np.isfinite(
        actual.to_numpy()
    ).all():
        raise ValueError(
            "Missing validation actuals."
        )

    result = metrics(
        actual.to_numpy(),
        predictions.to_numpy(),
        scale,
        threshold
    )

    out = ROOT / "reports"

    out.mkdir(
        parents=True,
        exist_ok=True
    )

    predictions.to_csv(
        out / "prophet_validation_predictions.csv"
    )

    scorecard = {
        **result,
        "fit_seconds": fit_seconds,
        "total_seconds": (
            time.perf_counter() - start
        ),
        "refit_every_origins": REFIT_EVERY,
        "trailing_days": TRAILING_DAYS,
    }

    pd.DataFrame([
        scorecard
    ]).to_csv(
        out / "prophet_validation_scorecard.csv",
        index=False
    )

    print("\nPROPHET VALIDATION RESULTS")

    for metric, value in result.items():
        print(f"{metric}: {value}")

    print("\nTotal fitting time:", fit_seconds)

    print(
        "Total execution time:",
        time.perf_counter() - start
    )


if __name__ == "__main__":
    main()