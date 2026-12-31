from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt

from src.evaluation import (
    ROOT,
    HORIZONS,
    load_series,
    make_splits,
    target_matrix,
)


OUT = ROOT / "reports" / "prophet_diagnostics"


def load_forecasts():

    path = (
        ROOT
        / "reports"
        / "prophet_validation_predictions.csv"
    )

    predictions = pd.read_csv(
        path,
        index_col=0
    )

    predictions.index = pd.to_datetime(
        predictions.index,
        utc=True
    )

    predictions.columns = predictions.columns.astype(int)

    return predictions


def prepare_errors():

    series = load_series("D")
    splits = make_splits()

    origins = pd.DatetimeIndex(
        splits["validation"]
    )

    predictions = load_forecasts()

    expected_columns = list(HORIZONS)

    if not predictions.index.equals(origins):
        raise ValueError(
            "Prediction origins do not match validation origins."
        )

    if list(predictions.columns) != expected_columns:
        raise ValueError(
            "Prediction horizons do not match HORIZONS."
        )

    actual = target_matrix(
        series,
        origins
    )

    actual_values = actual.to_numpy(dtype=float)
    predicted_values = predictions.to_numpy(dtype=float)

    if actual_values.shape != predicted_values.shape:
        raise ValueError(
            "Actual and prediction shapes differ."
        )

    if not np.isfinite(actual_values).all():
        raise ValueError("Non-finite actual demand values.")

    if not np.isfinite(predicted_values).all():
        raise ValueError("Non-finite Prophet predictions.")

    rows = []

    for i, origin in enumerate(origins):

        for j, horizon in enumerate(HORIZONS):

            actual_value = actual_values[i, j]
            predicted_value = predicted_values[i, j]

            error = actual_value - predicted_value

            rows.append({
                "origin_utc": origin,
                "horizon": int(horizon),
                "target_utc": (
                    origin
                    + pd.Timedelta(hours=int(horizon))
                ),
                "actual": actual_value,
                "predicted": predicted_value,
                "error": error,
                "absolute_error": abs(error),
                "squared_error": error ** 2,
                "forecast_minus_actual": -error,
            })

    return pd.DataFrame(rows)


def calculate_summary(df):

    errors = df["error"].to_numpy()
    actual = df["actual"].to_numpy()

    mae = np.mean(np.abs(errors))

    rmse = np.sqrt(np.mean(errors ** 2))

    wape = (
        np.sum(np.abs(errors))
        / np.sum(np.abs(actual))
    )

    bias_actual_minus_forecast = np.mean(errors)

    bias_forecast_minus_actual = -bias_actual_minus_forecast

    summary = {
        "n_forecasts": len(df),
        "MAE": mae,
        "RMSE": rmse,
        "WAPE": wape,
        "bias_actual_minus_forecast":
            bias_actual_minus_forecast,
        "bias_forecast_minus_actual":
            bias_forecast_minus_actual,
        "error_std": np.std(errors, ddof=1),
        "error_median": np.median(errors),
        "error_min": np.min(errors),
        "error_max": np.max(errors),
    }

    return summary


def plot_actual_vs_predicted(df):

    fig, ax = plt.subplots(figsize=(8, 6))

    ax.scatter(
        df["actual"],
        df["predicted"],
        alpha=0.25,
        s=12
    )

    low = min(
        df["actual"].min(),
        df["predicted"].min()
    )

    high = max(
        df["actual"].max(),
        df["predicted"].max()
    )

    ax.plot(
        [low, high],
        [low, high],
        linestyle="--",
        color="black",
        label="Perfect forecast"
    )

    ax.set_xlabel("Actual demand (MW)")
    ax.set_ylabel("Predicted demand (MW)")
    ax.set_title("Prophet: Actual vs Predicted Demand")
    ax.legend()

    fig.tight_layout()
    fig.savefig(
        OUT / "actual_vs_predicted.png",
        dpi=150
    )

    plt.close(fig)


def plot_error_distribution(df):

    fig, ax = plt.subplots(figsize=(9, 5))

    ax.hist(
        df["error"],
        bins=40,
        edgecolor="black"
    )

    ax.axvline(
        0,
        color="red",
        linestyle="--",
        label="Zero error"
    )

    ax.set_xlabel("Forecast error: Actual - Predicted (MW)")
    ax.set_ylabel("Frequency")
    ax.set_title("Prophet Forecast Error Distribution")
    ax.legend()

    fig.tight_layout()
    fig.savefig(
        OUT / "error_distribution.png",
        dpi=150
    )

    plt.close(fig)


def analyse_horizons(df):

    horizon_stats = (
        df.groupby("horizon")
        .agg(
            MAE=("absolute_error", "mean"),
            MSE=("squared_error", "mean"),
            bias=("error", "mean"),
            n=("error", "size"),
        )
    )

    horizon_stats["RMSE"] = np.sqrt(
        horizon_stats["MSE"]
    )

    horizon_stats = horizon_stats.drop(
        columns=["MSE"]
    )

    horizon_stats.to_csv(
        OUT / "errors_by_horizon.csv"
    )

    fig, ax = plt.subplots(figsize=(10, 5))

    ax.plot(
        horizon_stats.index,
        horizon_stats["MAE"],
        marker="o",
        label="MAE"
    )

    ax.plot(
        horizon_stats.index,
        horizon_stats["RMSE"],
        marker="s",
        label="RMSE"
    )

    ax.set_xlabel("Forecast horizon (hours)")
    ax.set_ylabel("Error (MW)")
    ax.set_title("Prophet Error by Forecast Horizon")
    ax.legend()

    fig.tight_layout()
    fig.savefig(
        OUT / "error_by_horizon.png",
        dpi=150
    )

    plt.close(fig)

    return horizon_stats


def analyse_origins(df):

    origin_stats = (
        df.groupby("origin_utc")
        .agg(
            MAE=("absolute_error", "mean"),
            bias=("error", "mean"),
            RMSE_squared=("squared_error", "mean"),
        )
    )

    origin_stats["RMSE"] = np.sqrt(
        origin_stats["RMSE_squared"]
    )

    origin_stats = origin_stats.drop(
        columns=["RMSE_squared"]
    )

    origin_stats.to_csv(
        OUT / "errors_by_origin.csv"
    )

    fig, ax = plt.subplots(figsize=(11, 5))

    ax.plot(
        origin_stats.index,
        origin_stats["MAE"],
        label="Daily-origin MAE"
    )

    ax.set_xlabel("Forecast origin")
    ax.set_ylabel("MAE (MW)")
    ax.set_title("Prophet Forecast Error Across Validation")
    ax.tick_params(axis="x", rotation=45)

    fig.tight_layout()
    fig.savefig(
        OUT / "error_over_time.png",
        dpi=150
    )

    plt.close(fig)

    return origin_stats


def plot_error_vs_actual(df):

    fig, ax = plt.subplots(figsize=(8, 6))

    ax.scatter(
        df["actual"],
        df["error"],
        alpha=0.25,
        s=12
    )

    ax.axhline(
        0,
        color="red",
        linestyle="--"
    )

    ax.set_xlabel("Actual demand (MW)")
    ax.set_ylabel("Actual - Predicted (MW)")
    ax.set_title("Prophet Error vs Demand Level")

    fig.tight_layout()
    fig.savefig(
        OUT / "error_vs_demand.png",
        dpi=150
    )

    plt.close(fig)


def analyse_demand_levels(df):

    result = df.copy()

    result["demand_group"] = pd.qcut(
        result["actual"],
        q=4,
        labels=[
            "Q1_low",
            "Q2",
            "Q3",
            "Q4_high"
        ]
    )

    summary = (
        result.groupby(
            "demand_group",
            observed=True
        )
        .agg(
            MAE=("absolute_error", "mean"),
            bias=("error", "mean"),
            n=("error", "size"),
        )
    )

    summary.to_csv(
        OUT / "errors_by_demand_level.csv"
    )

    return summary


def main():

    OUT.mkdir(
        parents=True,
        exist_ok=True
    )

    df = prepare_errors()

    df.to_csv(
        OUT / "prophet_forecast_errors.csv",
        index=False
    )

    summary = calculate_summary(df)

    pd.DataFrame([summary]).to_csv(
        OUT / "diagnostic_summary.csv",
        index=False
    )

    plot_actual_vs_predicted(df)
    plot_error_distribution(df)
    plot_error_vs_actual(df)

    horizon_stats = analyse_horizons(df)
    origin_stats = analyse_origins(df)
    demand_stats = analyse_demand_levels(df)

    print("\nPROPHET DIAGNOSTIC SUMMARY")

    for key, value in summary.items():
        print(f"{key}: {value}")

    print("\nERROR BY HORIZON")
    print(horizon_stats.round(2))

    print("\nWORST FIVE FORECAST ORIGINS")
    print(
        origin_stats
        .sort_values("MAE", ascending=False)
        .head(5)
        .round(2)
    )

    print("\nERROR BY DEMAND LEVEL")
    print(demand_stats.round(2))

    print("\nDiagnostics saved to:")
    print(OUT)


if __name__ == "__main__":
    main()