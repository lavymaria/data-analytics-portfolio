from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from statsmodels.graphics.tsaplots import plot_acf
from statsmodels.stats.diagnostic import acorr_ljungbox

from src.evaluation import (
    ROOT,
    HORIZONS,
    load_series,
    make_splits,
    target_matrix,
    target_times,
    training_data,
    peak_threshold,
)

# Identify the SARIMA models to analyze. The keys are used for labeling the output files and plots, while the values are the model names used in the saved predictions.

MODELS = {
    "SARIMA_best_overall":
        "sarima_(1,0,0)_(0,1,1,24)",

    "SARIMA_best_peak":
        "sarima_(1,0,1)_(1,1,1,24)",
}

REPORTS = ROOT / "reports"


# Load the actual and predicted values for the validation period of a given SARIMA model. The function reads the saved predictions from a CSV file and aligns them with the actual demand values.
def load_validation_results(model_name):

    series = load_series("D")

    splits = make_splits()

    origins = splits["validation"]

    actual = target_matrix(series, origins)

    path = (
        REPORTS
        / f"{model_name}_validation_predictions.csv"
    )

    if not path.exists():
        raise FileNotFoundError(path)

    predictions = pd.read_csv(
        path,
        index_col=0,
        parse_dates=True,
    )

    predictions.index = pd.to_datetime(
        predictions.index,
        utc=True,
    )

    predictions.columns = predictions.columns.astype(int)

    # Align actuals to the exact saved forecast origins.
    actual = actual.loc[
        predictions.index,
        predictions.columns,
    ]

    if not np.isfinite(actual.to_numpy()).all():
        raise ValueError("Missing actual demand values")

    if not np.isfinite(predictions.to_numpy()).all():
        raise ValueError("Missing SARIMA predictions")

    return actual, predictions


# Calculate the forecast errors, absolute errors, and squared errors for a given set of actual and predicted values. The function returns three DataFrames: errors, absolute_errors, and squared_errors, each with the same shape as the input DataFrames.

def calculate_errors(actual, predictions):

    errors = actual - predictions

    absolute_errors = errors.abs()

    squared_errors = errors ** 2

    return errors, absolute_errors, squared_errors


# Analyze forecast errors by horizon. The function computes the mean absolute error (MAE), root mean squared error (RMSE), and bias for each forecast horizon. It returns a DataFrame with the results.

def horizon_analysis(errors):

    result = pd.DataFrame({
        "horizon": errors.columns,
        "MAE": errors.abs().mean(axis=0).values,
        "RMSE": np.sqrt(
            (errors ** 2).mean(axis=0).values
        ),
        "bias": errors.mean(axis=0).values,
    })

    return result



# Plot the forecast errors (MAE and RMSE) by horizon for a given SARIMA model. The function creates a line plot with markers for each error metric and saves the figure to the reports directory.
def plot_horizon_errors(results, model_label):

    fig, ax = plt.subplots(figsize=(10, 5))

    ax.plot(
        results["horizon"],
        results["MAE"],
        marker="o",
        label="MAE",
    )

    ax.plot(
        results["horizon"],
        results["RMSE"],
        marker="s",
        label="RMSE",
    )

    ax.set_title(
        f"Forecast Error by Horizon: {model_label}"
    )

    ax.set_xlabel("Forecast horizon (hours)")
    ax.set_ylabel("Forecast error (MW)")

    ax.legend()
    ax.grid(alpha=0.3)

    fig.tight_layout()

    fig.savefig(
        REPORTS / f"{model_label}_horizon_errors.png",
        dpi=150,
    )

    plt.close(fig)

# Analyze forecast bias by horizon and plot the results.

def plot_forecast_bias(results, model_label):

    fig, ax = plt.subplots(figsize=(10, 5))

    ax.bar(
        results["horizon"],
        results["bias"],
    )

    ax.axhline(
        0,
        color="black",
        linewidth=1,
    )

    ax.set_title(
        f"Forecast Bias by Horizon: {model_label}"
    )

    ax.set_xlabel("Forecast horizon (hours)")
    ax.set_ylabel("Mean error (MW)")

    fig.tight_layout()

    fig.savefig(
        REPORTS / f"{model_label}_bias.png",
        dpi=150,
    )

    plt.close(fig)

# Peak Demand Forecasting Diagnostics

def peak_error_analysis(actual, predictions):

    series = load_series("D")
    splits = make_splits()

    train = training_data(series, splits)

    threshold = peak_threshold(train)

    actual_values = actual.to_numpy()
    predicted_values = predictions.to_numpy()

    errors = actual_values - predicted_values

    peak_mask = actual_values > threshold

    if not peak_mask.any():
        return {
            "peak_MAE": np.nan,
            "peak_bias": np.nan,
            "peak_hours": 0,
        }

    return {
        "peak_MAE": float(
            np.abs(errors[peak_mask]).mean()
        ),
        "peak_bias": float(
            errors[peak_mask].mean()
        ),
        "peak_hours": int(
            peak_mask.sum()
        ),
    }

def main():

    REPORTS.mkdir(
        parents=True,
        exist_ok=True,
    )

    summary = []

    for label, model_name in MODELS.items():

        print(f"\nAnalyzing {label}")

        actual, predictions = (
            load_validation_results(model_name)
        )

        errors, _, _ = calculate_errors(
            actual,
            predictions,
        )

        horizon_results = horizon_analysis(errors)

        horizon_results.to_csv(
            REPORTS / f"{label}_horizon_metrics.csv",
            index=False,
        )

        plot_horizon_errors(
            horizon_results,
            label,
        )

        plot_forecast_bias(
            horizon_results,
            label,
        )

        peak_results = peak_error_analysis(
            actual,
            predictions,
        )

        summary.append({
            "model": label,
            "overall_MAE": float(
                errors.abs().to_numpy().mean()
            ),
            "overall_bias": float(
                errors.to_numpy().mean()
            ),
            **peak_results,
        })

    summary_df = pd.DataFrame(summary)

    summary_df.to_csv(
        REPORTS / "sarima_error_analysis.csv",
        index=False,
    )

    print("\nFORECAST ERROR ANALYSIS")

    print(
        summary_df.round(3).to_string(
            index=False
        )
    )


if __name__ == "__main__":
    main()