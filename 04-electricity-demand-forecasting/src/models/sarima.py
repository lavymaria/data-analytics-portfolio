"""
SARIMA forecasting and validation for ERCOT hourly demand.

Run from the project root:
    python -m src.models.sarima

Uses the shared src.evaluation framework:
- UTC hourly, hour-ending observations
- Daily local-midnight forecast origins
- Publication-lag-aware historical observations
- Consecutive forecast horizons starting at 1
- Chronological validation
- Training-only MASE scale and peak threshold
"""

import time
import warnings

import numpy as np
import pandas as pd

from statsmodels.tsa.statespace.sarimax import SARIMAX
from statsmodels.tools.sm_exceptions import ConvergenceWarning

from src.evaluation import (
    ROOT,
    HORIZONS,
    load_series,
    make_splits,
    history,
    target_times,
    target_matrix,
    complete_origins,
    metrics,
    mase_scale,
    peak_threshold,
    training_data,
    seasonal_naive,
)


# ============================================================
# 1. MODEL CONFIGURATION
# ============================================================

CANDIDATES = [
    # Current validation winner
    ((1, 0, 0), (0, 1, 1, 24)),

    # Targeted refinement candidates
    ((2, 0, 0), (0, 1, 1, 24)),
    ((1, 0, 1), (0, 1, 1, 24)),
    ((2, 0, 1), (0, 1, 1, 24)),
]

WINDOW_HOURS = 90 * 24

# Validation origins are daily, so refit every 7 origins.
REFIT_EVERY = 7

MAX_ITER = 60


# ============================================================
# 2. VALIDATE HOURLY OBSERVATIONS
# ============================================================

def validate_hourly_window(series, expected_length=None):
    """
    Require a complete, UTC-indexed, consecutive hourly series.
    """

    if series.empty:
        raise ValueError("Empty SARIMA training/update window")

    if series.index.tz is None:
        raise ValueError("SARIMA timestamps must be timezone-aware")

    if series.index.has_duplicates:
        raise ValueError("Duplicate SARIMA timestamps")

    if not series.index.is_monotonic_increasing:
        raise ValueError("SARIMA timestamps are not sorted")

    if expected_length is not None:
        if len(series) != expected_length:
            raise ValueError(
                f"Expected {expected_length} observations, "
                f"received {len(series)}"
            )

    expected = pd.date_range(
        start=series.index[0],
        periods=len(series),
        freq="h",
    )

    if not series.index.equals(expected):
        raise ValueError(
            "SARIMA observations are not consecutive hourly data"
        )

    if not np.isfinite(series.to_numpy(dtype=float)).all():
        raise ValueError(
            "SARIMA observations contain missing/nonfinite values"
        )


# ============================================================
# 3. FIT SARIMA
# ============================================================

def fit_sarima(window, order, seasonal_order):
    """
    Fit SARIMA and return the fitted model, elapsed time,
    and convergence information.
    """

    validate_hourly_window(
        window,
        expected_length=WINDOW_HOURS,
    )

    start = time.perf_counter()

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")

        fit = SARIMAX(
            window,
            order=order,
            seasonal_order=seasonal_order,
            trend="n",
            enforce_stationarity=False,
            enforce_invertibility=False,
        ).fit(
            disp=False,
            maxiter=MAX_ITER,
        )

    elapsed = time.perf_counter() - start

    converged = bool(
        fit.mle_retvals.get("converged", False)
    )

    convergence_warnings = [
        str(w.message)
        for w in caught
        if issubclass(w.category, ConvergenceWarning)
    ]

    if not converged:
        warnings.warn(
            f"SARIMA {order}{seasonal_order} did not converge.",
            RuntimeWarning,
        )

    return fit, elapsed, converged, convergence_warnings


# ============================================================
# 4. FORECAST ONE ORIGIN
# ============================================================

def forecast_one(fit, cutoff, origin):
    """
    Forecast the exact target timestamps defined by
    src.evaluation.target_times().

    The first forecast step is one hour after cutoff.
    """

    targets = target_times(origin)

    if len(targets) != len(HORIZONS):
        raise ValueError("Unexpected number of forecast targets")

    if cutoff > origin:
        raise ValueError(
            "Latest available observation is after forecast origin"
        )

    offsets = (
        (targets - cutoff) / pd.Timedelta(hours=1)
    ).to_numpy()

    if not np.isfinite(offsets).all():
        raise ValueError("Invalid forecast offsets")

    steps = offsets.astype(int)

    if not np.array_equal(offsets, steps):
        raise ValueError(
            "Forecast targets are not aligned to hourly steps"
        )

    if (steps < 1).any():
        raise ValueError(
            "Forecast target occurs before model forecast start"
        )

    forecast_values = np.asarray(
        fit.forecast(steps=int(steps.max())),
        dtype=float,
    )

    predictions = forecast_values[steps - 1]

    if not np.isfinite(predictions).all():
        raise ValueError("SARIMA produced nonfinite predictions")

    return predictions


# ============================================================
# 5. ROLLING-ORIGIN VALIDATION
# ============================================================

def run_candidate(
    series,
    origins,
    order,
    seasonal_order,
):
    """
    Evaluate one SARIMA candidate.

    Refit every REFIT_EVERY origins and update the fitted
    model state with newly available observations between
    refits.
    """

    rows = []

    fit = None
    last_cutoff = None

    fit_seconds = 0.0
    update_seconds = 0.0

    convergence_records = []
    aic_records = []

    for i, origin in enumerate(origins):

        # Only observations available at this origin.
        seen = history(series, origin)

        if seen.empty:
            raise ValueError(
                f"No historical data at origin {origin}"
            )

        # Preserve missing timestamps for validation.
        cutoff = seen.index[-1]

        if i % REFIT_EVERY == 0 or fit is None:

            window = seen.tail(WINDOW_HOURS)

            fitted, elapsed, converged, conv_warnings = (
                fit_sarima(
                    window,
                    order,
                    seasonal_order,
                )
            )

            fit = fitted
            fit_seconds += elapsed

            convergence_records.append(converged)
            aic_records.append(float(fit.aic))

            if conv_warnings:
                print(
                    f"Convergence warnings at {origin}: "
                    f"{conv_warnings}",
                    flush=True,
                )

        elif cutoff > last_cutoff:

            # Use publication-aware observations only.
            new = seen.loc[
                (seen.index > last_cutoff)
                & (seen.index <= cutoff)
            ]

            expected = pd.date_range(
                start=last_cutoff + pd.Timedelta(hours=1),
                end=cutoff,
                freq="h",
            )

            if not new.index.equals(expected):
                raise ValueError(
                    f"Missing/irregular update timestamps "
                    f"at {origin}"
                )

            validate_hourly_window(new)

            start = time.perf_counter()

            fit = fit.append(
                new,
                refit=False,
            )

            update_seconds += (
                time.perf_counter() - start
            )

        elif cutoff < last_cutoff:
            raise ValueError(
                "Historical cutoff moved backwards"
            )

        last_cutoff = cutoff

        predictions = forecast_one(
            fit,
            cutoff,
            origin,
        )

        rows.append(predictions)

        print(
            f"SARIMA {order}{seasonal_order}: "
            f"origin {i + 1}/{len(origins)}",
            flush=True,
        )

    forecast_matrix = pd.DataFrame(
        rows,
        index=origins,
        columns=HORIZONS,
    )

    diagnostics = {
        "fit_seconds": fit_seconds,
        "update_seconds": update_seconds,
        "n_refits": len(convergence_records),
        "n_converged": sum(convergence_records),
        "all_converged": all(convergence_records),
        "mean_AIC": (
            float(np.mean(aic_records))
            if aic_records else np.nan
        ),
    }

    return forecast_matrix, diagnostics


# ============================================================
# 6. COMMON VALIDATION ORIGINS
# ============================================================

def get_validation_origins(series, splits):
    """
    Use validation origins with complete actual targets
    and complete seasonal-naive benchmark predictions.
    """

    validation = splits["validation"]

    eligible = complete_origins(
        series,
        validation,
    )

    baseline_24 = seasonal_naive(
        series,
        validation,
        season=24,
    )

    baseline_168 = seasonal_naive(
        series,
        validation,
        season=168,
    )

    for baseline in (baseline_24, baseline_168):

        complete = baseline.index[
            np.isfinite(
                baseline.to_numpy(dtype=float)
            ).all(axis=1)
        ]

        eligible = eligible.intersection(complete)

    if eligible.empty:
        raise ValueError(
            "No common complete validation origins"
        )

    return eligible, baseline_24, baseline_168


# ============================================================
# 7. MAIN VALIDATION EXPERIMENT
# ============================================================

def main():

    print("\nLoading audited ERCOT demand...")

    series = load_series("D")

    splits = make_splits()

    train = training_data(
        series,
        splits,
    )

    scale = mase_scale(train)
    threshold = peak_threshold(train)

    origins, baseline_24, baseline_168 = (
        get_validation_origins(
            series,
            splits,
        )
    )

    actual = target_matrix(
        series,
        origins,
    )

    out = ROOT / "reports"
    out.mkdir(
        parents=True,
        exist_ok=True,
    )

    records = []

    # --------------------------------------------------------
    # Score seasonal-naive benchmarks
    # --------------------------------------------------------

    for name, predictions in [
        ("seasonal_naive_24", baseline_24),
        ("seasonal_naive_168", baseline_168),
    ]:

        aligned = predictions.loc[
            origins,
            HORIZONS,
        ]

        result = metrics(
            actual.to_numpy(),
            aligned.to_numpy(),
            scale,
            threshold,
        )

        records.append({
            "name": name,
            "order": None,
            "seasonal_order": None,
            "fit_seconds": 0.0,
            "update_seconds": 0.0,
            "total_seconds": 0.0,
            "n_refits": 0,
            "n_converged": 0,
            "all_converged": True,
            "mean_AIC": np.nan,
            **result,
        })

    # --------------------------------------------------------
    # Evaluate SARIMA candidates
    # --------------------------------------------------------

    for order, seasonal_order in CANDIDATES:

        print(
            f"\nEvaluating SARIMA "
            f"{order}{seasonal_order}"
        )

        start = time.perf_counter()

        predictions, diagnostics = run_candidate(
            series,
            origins,
            order,
            seasonal_order,
        )

        elapsed = time.perf_counter() - start

        name = (
            f"sarima_{order}_{seasonal_order}"
            .replace(" ", "")
        )

        predictions.to_csv(
            out / f"{name}_validation_predictions.csv"
        )

        result = metrics(
            actual.to_numpy(),
            predictions.to_numpy(),
            scale,
            threshold,
        )

        records.append({
            "name": name,
            "order": str(order),
            "seasonal_order": str(seasonal_order),
            "total_seconds": elapsed,
            **diagnostics,
            **result,
        })

    # --------------------------------------------------------
    # Save and rank results
    # --------------------------------------------------------

    scores = pd.DataFrame(records)

    scores = scores.sort_values(
        "MAE",
        ascending=True,
    )

    output = (
        out / "sarima_validation_scorecard.csv"
    )

    scores.to_csv(
        output,
        index=False,
    )

    display_columns = [
        "name",
        "MAE",
        "RMSE",
        "MASE",
        "peak_MAE",
        "all_converged",
        "total_seconds",
    ]

    print("\nVALIDATION SCORECARD\n")

    print(
        scores[display_columns]
        .round(3)
        .to_string(index=False)
    )

    print(
        f"\nSaved scorecard: {output.resolve()}"
    )

    print(
        f"Common validation origins: {len(origins)}"
    )

    sarima_scores = scores[
        scores["name"].str.startswith("sarima_")
        & scores["all_converged"].eq(True)
    ]

    if sarima_scores.empty:
        print(
            "\nNo SARIMA candidate converged at every refit. "
            "Review convergence before selecting a model."
        )
    else:
        selected = sarima_scores.iloc[0]["name"]

        print(
            f"\nBest fully converged SARIMA "
            f"on validation MAE: {selected}"
        )


if __name__ == "__main__":
    main()