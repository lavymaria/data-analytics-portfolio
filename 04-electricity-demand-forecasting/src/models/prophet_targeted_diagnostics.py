import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt

from statsmodels.stats.diagnostic import acorr_ljungbox
from statsmodels.tsa.stattools import acf

from src.evaluation import ROOT

# Reusing prophet_forecast_errors.csv from prophet_diagnostics.py for targeted diagnostics


INPUT = (
    ROOT
    / "reports"
    / "prophet_diagnostics"
    / "prophet_forecast_errors.csv"
)

OUT = (
    ROOT
    / "reports"
    / "prophet_diagnostics"
    / "targeted"
)

REFIT_EVERY = 7


def load_data():

    df = pd.read_csv(
        INPUT,
        parse_dates=[
            "origin_utc",
            "target_utc"
        ]
    )

    df = df.sort_values(
        ["origin_utc", "horizon"]
    ).reset_index(drop=True)

    required = [
        "origin_utc",
        "target_utc",
        "horizon",
        "actual",
        "predicted",
        "error",
    ]

    if df[required].isna().any().any():
        raise ValueError(
            "Missing values in diagnostic dataset."
        )

    if not np.allclose(
        df["error"],
        df["actual"] - df["predicted"]
    ):
        raise ValueError(
            "Forecast error convention is inconsistent."
        )

    return df


def daily_profiles(df):

    daily = (
        df.groupby("origin_utc")
        .agg(
            actual_mean=("actual", "mean"),
            predicted_mean=("predicted", "mean"),
            actual_min=("actual", "min"),
            actual_max=("actual", "max"),
            predicted_min=("predicted", "min"),
            predicted_max=("predicted", "max"),
        )
    )

    daily["actual_range"] = (
        daily["actual_max"] - daily["actual_min"]
    )

    daily["predicted_range"] = (
        daily["predicted_max"]
        - daily["predicted_min"]
    )

    daily["range_ratio"] = (
        daily["predicted_range"]
        / daily["actual_range"].replace(0, np.nan)
    )

    daily["mean_error"] = (
        daily["actual_mean"]
        - daily["predicted_mean"]
    )

    daily.to_csv(
        OUT / "daily_profile_comparison.csv"
    )

    print("\nDAILY AMPLITUDE COMPARISON")

    print(
        daily[
            [
                "actual_range",
                "predicted_range",
                "range_ratio",
            ]
        ].describe().round(3)
    )

    fig, ax = plt.subplots(figsize=(11, 5))

    ax.plot(
        daily.index,
        daily["actual_range"],
        label="Actual daily range"
    )

    ax.plot(
        daily.index,
        daily["predicted_range"],
        label="Predicted daily range"
    )

    ax.set_title(
        "Actual vs Predicted Daily Demand Amplitude"
    )

    ax.set_ylabel("Daily demand range (MW)")
    ax.set_xlabel("Forecast origin")
    ax.legend()

    fig.autofmt_xdate()
    fig.tight_layout()

    fig.savefig(
        OUT / "daily_amplitude.png",
        dpi=150
    )

    plt.close(fig)

    return daily


def refit_age_analysis(df):

    origins = pd.DatetimeIndex(
        sorted(df["origin_utc"].unique())
    )

    mapping = {
        origin: i % REFIT_EVERY
        for i, origin in enumerate(origins)
    }

    result = df.copy()

    result["days_since_refit"] = (
        result["origin_utc"].map(mapping)
    )

    result["absolute_error"] = (
        result["error"].abs()
    )

    summary = (
        result.groupby("days_since_refit")
        .agg(
            MAE=("absolute_error", "mean"),
            bias=("error", "mean"),
            n=("error", "size"),
        )
    )

    summary.to_csv(
        OUT / "errors_by_refit_age.csv"
    )

    print("\nERROR BY DAYS SINCE REFIT")
    print(summary.round(2))

    fig, ax = plt.subplots(figsize=(8, 5))

    ax.plot(
        summary.index,
        summary["MAE"],
        marker="o"
    )

    ax.set_title(
        "Prophet MAE by Days Since Last Refit"
    )

    ax.set_xlabel("Days since refit")
    ax.set_ylabel("MAE (MW)")

    fig.tight_layout()

    fig.savefig(
        OUT / "error_by_refit_age.png",
        dpi=150
    )

    plt.close(fig)

    return summary


def late_validation_analysis(daily):

    selected = daily.loc[
        daily.index >= pd.Timestamp(
            "2026-09-25",
            tz="UTC"
        )
    ].copy()

    selected.to_csv(
        OUT / "late_validation_analysis.csv"
    )

    print("\nLATE VALIDATION ANALYSIS")

    print(
        selected[
            [
                "actual_mean",
                "predicted_mean",
                "mean_error",
                "range_ratio",
            ]
        ].round(2)
    )

    fig, ax = plt.subplots(figsize=(10, 5))

    ax.plot(
        selected.index,
        selected["actual_mean"],
        marker="o",
        label="Actual mean demand"
    )

    ax.plot(
        selected.index,
        selected["predicted_mean"],
        marker="s",
        label="Predicted mean demand"
    )

    ax.set_title(
        "Late Validation: Actual vs Predicted Daily Mean"
    )

    ax.set_ylabel("Mean demand (MW)")
    ax.set_xlabel("Forecast origin")
    ax.legend()

    fig.autofmt_xdate()
    fig.tight_layout()

    fig.savefig(
        OUT / "late_validation_mean_demand.png",
        dpi=150
    )

    plt.close(fig)


def mean_level_analysis(daily):

    print("\nDAILY MEAN DEMAND BIAS")

    print(
        daily["mean_error"]
        .describe()
        .round(2)
    )

    overpredicted = (
        daily["mean_error"] < 0
    ).sum()

    print(
        "Origins with overpredicted mean demand:",
        overpredicted,
        "/",
        len(daily)
    )

    fig, ax = plt.subplots(figsize=(11, 5))

    ax.plot(
        daily.index,
        daily["mean_error"]
    )

    ax.axhline(
        0,
        color="red",
        linestyle="--"
    )

    ax.set_title(
        "Daily Mean Forecast Bias"
    )

    ax.set_ylabel(
        "Actual - Predicted (MW)"
    )

    ax.set_xlabel("Forecast origin")

    fig.autofmt_xdate()
    fig.tight_layout()

    fig.savefig(
        OUT / "daily_mean_bias.png",
        dpi=150
    )

    plt.close(fig)


def horizon_autocorrelation(df):

    rows = []

    for horizon, group in df.groupby("horizon"):

        errors = (
            group.sort_values("origin_utc")["error"]
            .to_numpy(dtype=float)
        )

        lag1 = pd.Series(errors).autocorr(lag=1)

        test = acorr_ljungbox(
            errors,
            lags=[7],
            return_df=True
        )

        rows.append({
            "horizon": int(horizon),
            "lag1_autocorrelation": lag1,
            "ljungbox_stat_7":
                test["lb_stat"].iloc[0],
            "ljungbox_pvalue_7":
                test["lb_pvalue"].iloc[0],
        })

    summary = pd.DataFrame(rows)

    summary.to_csv(
        OUT / "horizon_autocorrelation.csv",
        index=False
    )

    print("\nHORIZON AUTOCORRELATION")
    print(summary.round(4))

    fig, ax = plt.subplots(figsize=(10, 5))

    ax.bar(
        summary["horizon"],
        summary["lag1_autocorrelation"]
    )

    ax.axhline(
        0,
        color="black",
        linewidth=1
    )

    ax.set_title(
        "Lag-1 Forecast Error Autocorrelation by Horizon"
    )

    ax.set_xlabel("Forecast horizon")
    ax.set_ylabel("Lag-1 autocorrelation")

    fig.tight_layout()

    fig.savefig(
        OUT / "horizon_autocorrelation.png",
        dpi=150
    )

    plt.close(fig)

    return summary


def main():

    OUT.mkdir(
        parents=True,
        exist_ok=True
    )

    df = load_data()

    daily = daily_profiles(df)

    refit_age_analysis(df)

    late_validation_analysis(daily)

    mean_level_analysis(daily)

    horizon_autocorrelation(df)

    print("\nTARGETED DIAGNOSTICS COMPLETE")
    print("Results saved to:", OUT)


if __name__ == "__main__":
    main()