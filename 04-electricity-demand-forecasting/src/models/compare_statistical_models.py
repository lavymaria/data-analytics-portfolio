import pandas as pd

from src.evaluation import ROOT


REPORTS = ROOT / "reports"

SARIMA_FILE = (
    REPORTS / "sarima_validation_scorecard.csv"
)

PROPHET_FILE = (
    REPORTS
    / "prophet_refinement"
    / "prophet_refinement_comparison.csv"
)

OUTPUT_FILE = (
    REPORTS / "statistical_model_comparison.csv"
)


METRICS = [
    "MAE",
    "RMSE",
    "WAPE",
    "MASE",
    "bias",
    "peak_MAE",
    "daily_peak_MAE",
    "peak_timing_hit_rate",
]


def load_sarima_results():

    df = pd.read_csv(SARIMA_FILE)

    required = ["name"] + METRICS

    missing = [
        col for col in required
        if col not in df.columns
    ]

    if missing:
        raise ValueError(
            f"Missing SARIMA columns: {missing}"
        )

    df = df[required].copy()

    df = df.rename(
        columns={"name": "model"}
    )

    return df


def load_prophet_results():

    df = pd.read_csv(PROPHET_FILE)

    selected = df.loc[
        df["model"] == "prophet_C_daily_90d"
    ].copy()

    if len(selected) != 1:
        raise ValueError(
            "Expected exactly one Prophet C row."
        )

    return selected[
        ["model"] + METRICS
    ]


def main():

    sarima = load_sarima_results()

    prophet = load_prophet_results()

    comparison = pd.concat(
        [sarima, prophet],
        ignore_index=True
    )

    # Ensure metrics are numeric.
    for metric in METRICS:
        comparison[metric] = pd.to_numeric(
            comparison[metric],
            errors="raise"
        )

    # Rank models by validation MAE.
    comparison = comparison.sort_values(
        "MAE",
        ascending=True
    ).reset_index(drop=True)

    comparison.insert(
        0,
        "rank",
        range(1, len(comparison) + 1)
    )

    REPORTS.mkdir(
        parents=True,
        exist_ok=True
    )

    comparison.to_csv(
        OUTPUT_FILE,
        index=False
    )

    print("\nSTATISTICAL MODEL COMPARISON")
    print("=" * 75)

    display_columns = [
        "rank",
        "model",
        "MAE",
        "RMSE",
        "WAPE",
        "MASE",
        "bias",
    ]

    print(
        comparison[display_columns]
        .round(4)
        .to_string(index=False)
    )

    print("\nBEST MODEL")
    print(comparison.iloc[0]["model"])

    print("\nCSV saved to:")
    print(OUTPUT_FILE)


if __name__ == "__main__":
    main()