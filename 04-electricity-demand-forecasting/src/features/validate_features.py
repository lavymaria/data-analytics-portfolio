import pandas as pd

from src.evaluation import ROOT


ORIGIN_FEATURES = [
    "origin_lag_0",
    "origin_lag_1",
    "origin_lag_2",
    "origin_lag_3",
    "roll_mean_24",
    "roll_max_24",
    "roll_mean_168",
    "roll_max_168",
]


def validate_dataset(block):
    """
    Validate one feature dataset.
    """

    path = (
        ROOT
        / "data"
        / "processed"
        / f"features_{block}.parquet"
    )

    df = pd.read_parquet(path)

    print("\n" + "=" * 60)
    print(f"VALIDATING {block.upper()} DATASET")
    print("=" * 60)

    # 1. Dataset dimensions
    print("\nDATASET SHAPE")
    print(df.shape)

    # 2. Missing values
    missing = df.isna().sum()

    print("\nTOTAL MISSING VALUES")
    print(missing.sum())

    assert missing.sum() == 0, (
        "Dataset contains missing values."
    )

    # 3. Forecast horizons per origin
    horizons = (
        df.groupby("origin_utc")["horizon"]
        .nunique()
    )

    incomplete = (horizons != 24).sum()

    print("\nINCOMPLETE FORECAST ORIGINS")
    print(incomplete)

    assert incomplete == 0, (
        "Some origins do not have 24 horizons."
    )

    # 4. Duplicate origin-horizon combinations
    duplicates = df.duplicated(
        subset=["origin_utc", "horizon"]
    ).sum()

    print("\nDUPLICATE ORIGIN-HORIZON PAIRS")
    print(duplicates)

    assert duplicates == 0, (
        "Duplicate forecasting observations found."
    )

    # 5. Origin-anchored feature consistency
    violations = (
        df.groupby("origin_utc")[ORIGIN_FEATURES]
        .nunique()
        .gt(1)
        .any(axis=1)
        .sum()
    )

    print("\nINCONSISTENT ORIGIN FEATURES")
    print(violations)

    assert violations == 0, (
        "Historical features change across horizons."
    )

    # 6. Target timestamp alignment
    expected_targets = (
        df["origin_utc"]
        + pd.to_timedelta(
            df["horizon"],
            unit="h"
        )
    )

    mismatches = (
        df["target_utc"] != expected_targets
    ).sum()

    print("\nTARGET TIMESTAMP MISMATCHES")
    print(mismatches)

    assert mismatches == 0, (
        "Target timestamps are incorrectly aligned."
    )

    # 7. Target availability
    missing_targets = (
        df["target_value"].isna().sum()
    )

    print("\nMISSING TARGET VALUES")
    print(missing_targets)

    assert missing_targets == 0, (
        "Some training labels are missing."
    )

    # 8. Summary
    print("\nNUMBER OF FORECAST ORIGINS")
    print(df["origin_utc"].nunique())

    print("\nTARGET DEMAND SUMMARY")
    print(df["target_value"].describe())

    print(
        f"\nSUCCESS: {block.upper()} "
        "DATASET PASSED ALL CHECKS."
    )


def main():

    for block in ["train", "validation"]:
        validate_dataset(block)

    print("\n" + "=" * 60)
    print("ALL FEATURE VALIDATION CHECKS PASSED")
    print("=" * 60)


if __name__ == "__main__":
    main()