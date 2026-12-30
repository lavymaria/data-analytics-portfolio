"""
Residual diagnostics for the selected ERCOT SARIMA model.

Selected model:
SARIMA(1,0,0)(0,1,1,24)

Run:
    python -m src.models.sarima_residuals

Outputs:
    reports/sarima_residual_diagnostics.png
    reports/sarima_residual_summary.csv
    reports/sarima_ljung_box.csv
    reports/sarima_residuals.csv
"""

import warnings

import numpy as np
import pandas as pd

import matplotlib
matplotlib.use("Agg")

import matplotlib.pyplot as plt

from statsmodels.tsa.statespace.sarimax import SARIMAX
from statsmodels.graphics.tsaplots import plot_acf
from statsmodels.stats.diagnostic import acorr_ljungbox
from statsmodels.tools.sm_exceptions import ConvergenceWarning

from src.evaluation import (
    ROOT,
    load_series,
    make_splits,
    history,
)


# ============================================================
# 1. CONFIGURATION
# ============================================================

ORDER = (1, 0, 0)
SEASONAL_ORDER = (0, 1, 1, 24)

WINDOW_HOURS = 90 * 24

MIN_BURN = 48

LJUNG_BOX_LAGS = [24, 48, 168]

REPORTS = ROOT / "reports"


# ============================================================
# 2. LOAD TRAINING DATA
# ============================================================

def prepare_training_window():

    series = load_series("D")

    splits = make_splits()

    first_validation_origin = splits["validation"][0]

    # Apply the same publication availability rules
    # used in SARIMA validation.
    available = history(
        series,
        first_validation_origin,
    )

    window = available.tail(WINDOW_HOURS)

    if len(window) != WINDOW_HOURS:
        raise ValueError(
            f"Expected {WINDOW_HOURS} observations, "
            f"received {len(window)}"
        )

    expected = pd.date_range(
        start=window.index[0],
        periods=len(window),
        freq="h",
    )

    if not window.index.equals(expected):
        raise ValueError(
            "Training window contains irregular timestamps"
        )

    if not np.isfinite(window.to_numpy(dtype=float)).all():
        raise ValueError(
            "Training window contains missing or invalid demand"
        )

    return window


# ============================================================
# 3. FIT SELECTED SARIMA
# ============================================================

def fit_selected_model(window):

    print("\nFitting selected SARIMA model...")

    with warnings.catch_warnings(record=True) as caught:

        warnings.simplefilter("always")

        model = SARIMAX(
            window,
            order=ORDER,
            seasonal_order=SEASONAL_ORDER,
            trend="n",
            enforce_stationarity=False,
            enforce_invertibility=False,
        )

        fit = model.fit(
            disp=False,
            maxiter=60,
        )

    converged = bool(
        fit.mle_retvals.get("converged", False)
    )

    for warning in caught:
        if issubclass(
            warning.category,
            ConvergenceWarning,
        ):
            print(
                "Convergence warning:",
                warning.message,
            )

    if not converged:
        raise RuntimeError(
            "SARIMA did not converge. "
            "Residual diagnostics may be unreliable."
        )

    print("Model converged successfully.")
    print(f"AIC: {fit.aic:.3f}")

    return fit


# ============================================================
# 4. EXTRACT RESIDUALS
# ============================================================

def extract_residuals(fit, index):

    # Standardized one-step-ahead forecast errors.
    standardized = np.asarray(
        fit.filter_results.standardized_forecasts_error[0],
        dtype=float,
    )

    # Raw one-step-ahead forecast errors in MW.
    raw = np.asarray(
        fit.resid,
        dtype=float,
    )

    # Account for model initialization.
    burn = max(
        MIN_BURN,
        int(fit.loglikelihood_burn),
    )

    residuals = pd.DataFrame(
        {
            "residual_MW": raw,
            "standardized_residual": standardized,
        },
        index=index,
    )

    residuals = residuals.iloc[burn:].copy()

    residuals = residuals.replace(
        [np.inf, -np.inf],
        np.nan,
    ).dropna()

    if len(residuals) <= max(LJUNG_BOX_LAGS):
        raise ValueError(
            "Insufficient residual observations "
            "for Ljung-Box testing"
        )

    print(
        f"Initialization burn-in: {burn} observations"
    )

    print(
        f"Residual observations retained: {len(residuals)}"
    )

    return residuals


# ============================================================
# 5. RESIDUAL SUMMARY
# ============================================================

def residual_summary(residuals):

    raw = residuals["residual_MW"]

    standardized = residuals["standardized_residual"]

    summary = pd.DataFrame([
        {
            "model": "SARIMA(1,0,0)(0,1,1,24)",
            "n_residuals": len(residuals),
            "mean_residual_MW": raw.mean(),
            "std_residual_MW": raw.std(),
            "MAE_residual_MW": raw.abs().mean(),
            "RMSE_residual_MW": np.sqrt(
                np.mean(raw ** 2)
            ),
            "mean_standardized": standardized.mean(),
            "std_standardized": standardized.std(),
            "max_absolute_residual_MW": raw.abs().max(),
        }
    ])

    return summary


# ============================================================
# 6. LJUNG-BOX TEST
# ============================================================

def ljung_box_analysis(residuals):

    standardized = residuals[
        "standardized_residual"
    ]

    result = acorr_ljungbox(
        standardized,
        lags=LJUNG_BOX_LAGS,
        model_df=2,
        return_df=True,
    )

    result.index.name = "lag"

    return result


# ============================================================
# 7. GENERATE DIAGNOSTIC PLOTS
# ============================================================

def plot_residual_diagnostics(residuals):

    raw = residuals["residual_MW"]

    standardized = residuals[
        "standardized_residual"
    ]

    fig, axes = plt.subplots(
        2,
        2,
        figsize=(14, 10),
    )

    # Plot 1: Residuals over time
    axes[0, 0].plot(
        raw.index,
        raw.values,
        linewidth=0.7,
    )

    axes[0, 0].axhline(
        0,
        color="black",
        linestyle="--",
    )

    axes[0, 0].set_title(
        "SARIMA Residuals Over Time"
    )

    axes[0, 0].set_ylabel(
        "Residual (MW)"
    )

    # Plot 2: Residual ACF
    plot_acf(
        standardized,
        lags=168,
        ax=axes[0, 1],
        zero=False,
    )

    axes[0, 1].set_title(
        "Standardized Residual ACF"
    )

    # Plot 3: Residual distribution
    axes[1, 0].hist(
        standardized,
        bins=40,
        density=True,
    )

    axes[1, 0].set_title(
        "Standardized Residual Distribution"
    )

    axes[1, 0].set_xlabel(
        "Standardized residual"
    )

    # Plot 4: Squared residuals
    axes[1, 1].plot(
        standardized.index,
        standardized.values ** 2,
        linewidth=0.7,
    )

    axes[1, 1].set_title(
        "Squared Standardized Residuals"
    )

    axes[1, 1].set_ylabel(
        "Squared residual"
    )

    fig.tight_layout()

    output = (
        REPORTS
        / "sarima_residual_diagnostics.png"
    )

    fig.savefig(
        output,
        dpi=150,
    )

    plt.close(fig)

    print(f"Saved plot: {output.resolve()}")


# ============================================================
# 8. MAIN
# ============================================================

def main():

    REPORTS.mkdir(
        parents=True,
        exist_ok=True,
    )

    window = prepare_training_window()

    print(
        f"\nTraining window: "
        f"{window.index[0]} to {window.index[-1]}"
    )

    fit = fit_selected_model(window)

    residuals = extract_residuals(
        fit,
        window.index,
    )

    summary = residual_summary(residuals)

    ljung_box = ljung_box_analysis(residuals)

    residuals.to_csv(
        REPORTS / "sarima_residuals.csv",
    )

    summary.to_csv(
        REPORTS / "sarima_residual_summary.csv",
        index=False,
    )

    ljung_box.to_csv(
        REPORTS / "sarima_ljung_box.csv",
    )

    plot_residual_diagnostics(residuals)

    print("\nRESIDUAL SUMMARY")
    print(
        summary.round(3).to_string(index=False)
    )

    print("\nLJUNG-BOX TEST")
    print(
        ljung_box.round(5).to_string()
    )

    print("\nResidual diagnostics completed.")


if __name__ == "__main__":
    main()