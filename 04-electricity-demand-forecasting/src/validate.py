from pathlib import Path

import numpy as np
import pandas as pd


# --------------------------------------------------
# 1. PROJECT CONFIGURATION
# --------------------------------------------------

AUTHORITY = "ERCO"

RAW = Path("data/raw")
PROCESSED = Path("data/processed")

PROCESSED.mkdir(parents=True, exist_ok=True)


# --------------------------------------------------
# 2. VALIDATION FUNCTION
# --------------------------------------------------

def validate(kind):

    print(f"\nValidating {AUTHORITY} series: {kind}")

    # Find matching Parquet files
    pattern = f"{AUTHORITY}_{kind}_*.parquet"

    matching_files = sorted(RAW.glob(pattern))

    # Check whether files exist
    if not matching_files:
        raise FileNotFoundError(
            f"No Parquet files found matching: {RAW / pattern}"
        )

    # Select latest timestamped file
    input_file = matching_files[-1]

    print(f"Loading file: {input_file.name}")

    # IMPORTANT: Load the file into a DataFrame
    df = pd.read_parquet(input_file)

    # Check whether the DataFrame is empty
    if df.empty:
        raise ValueError(
            f"The {kind} dataset is empty."
        )
    # --------------------------------------------------
    # 3. CHECK REQUIRED COLUMNS
    # --------------------------------------------------

    needed = {"period", "value"}

    missing_columns = needed - set(df.columns)

    if missing_columns:
        raise ValueError(
            f"Missing required columns: {missing_columns}"
        )

    # --------------------------------------------------
    # 4. CONVERT TIMESTAMPS
    # --------------------------------------------------

    df["timestamp_utc"] = pd.to_datetime(
        df["period"],
        utc=True,
        errors="coerce"
    )

    invalid_timestamps = df["timestamp_utc"].isna()

    if invalid_timestamps.any():
        raise ValueError(
            f"{invalid_timestamps.sum()} unparseable timestamps"
        )

    # Check that timestamps are aligned to whole hours
    non_hourly = (
        df["timestamp_utc"]
        != df["timestamp_utc"].dt.floor("h")
    )

    if non_hourly.any():
        raise ValueError(
            f"{non_hourly.sum()} timestamps are not "
            "aligned to hourly boundaries"
        )

    # --------------------------------------------------
    # 5. PRESERVE ORIGINAL VALUES
    # --------------------------------------------------

    df["value_numeric"] = pd.to_numeric(
        df["value"],
        errors="coerce"
    )

    # --------------------------------------------------
    # 6. SORT CHRONOLOGICALLY
    # --------------------------------------------------

    df = df.sort_values(
        "timestamp_utc"
    ).reset_index(drop=True)

    # --------------------------------------------------
    # 7. CHECK DUPLICATE TIMESTAMPS
    # --------------------------------------------------

    duplicate_mask = df["timestamp_utc"].duplicated(
        keep=False
    )

    duplicate_rows = int(duplicate_mask.sum())

    if duplicate_rows > 0:

        print("\nDuplicate records:")

        print(
            df.loc[
                duplicate_mask,
                ["period", "value", "timestamp_utc"]
            ].head(20)
        )

        raise ValueError(
            f"{duplicate_rows} rows have duplicate "
            "UTC timestamps. Inspect raw data."
        )

    # --------------------------------------------------
    # 8. CREATE COMPLETE HOURLY TIMELINE
    # --------------------------------------------------

    full_index = pd.date_range(
        start=df["timestamp_utc"].min(),
        end=df["timestamp_utc"].max(),
        freq="h",
        tz="UTC"
    )

    observed_index = pd.DatetimeIndex(
        df["timestamp_utc"]
    )

    missing_hours = full_index.difference(
        observed_index
    )

    # --------------------------------------------------
    # 9. CHECK INVALID VALUES
    # --------------------------------------------------

    null_values = df["value_numeric"].isna()

    negative_values = df["value_numeric"] < 0

    non_finite = pd.Series(
        ~np.isfinite(
            df["value_numeric"].to_numpy(dtype=float)
        ),
        index=df.index
    )

    invalid_values = (
        null_values
        | negative_values
        | non_finite
    )

    df["invalid_value"] = invalid_values

    # --------------------------------------------------
    # 10. GENERATE QUALITY REPORT
    # --------------------------------------------------

    print("\nDATA QUALITY REPORT")
    print("-----------------------------")

    print(f"Authority: {AUTHORITY}")
    print(f"Series: {kind}")

    print(f"Total rows: {len(df)}")

    print(
        f"Missing UTC hours: {len(missing_hours)}"
    )

    print(
        f"Null values: {int(null_values.sum())}"
    )

    print(
        f"Negative values: {int(negative_values.sum())}"
    )

    print(
        f"Non-finite values: {int(non_finite.sum())}"
    )

    print(
        f"Total invalid rows: {int(invalid_values.sum())}"
    )

    print(
        f"Minimum demand: {df['value_numeric'].min()}"
    )

    print(
        f"Maximum demand: {df['value_numeric'].max()}"
    )

    if "value-units" in df.columns:

        print(
            "Units:",
            df["value-units"].unique().tolist()
        )

    else:
        print("Units: CHECK METADATA")

    # --------------------------------------------------
    # 11. SAVE AUDITED DATA
    # --------------------------------------------------

    output_file = (
        PROCESSED /
        f"{AUTHORITY}_{kind}_audited.parquet"
    )

    df.to_parquet(
        output_file,
        index=False
    )

    # --------------------------------------------------
    # 12. SAVE MISSING-HOURS REPORT
    # --------------------------------------------------

    missing_report = (
        PROCESSED /
        f"{AUTHORITY}_{kind}_missing_hours.csv"
    )

    pd.DataFrame({
        "missing_timestamp_utc": missing_hours
    }).to_csv(
        missing_report,
        index=False
    )

    print(f"\nAudited data saved: {output_file}")

    print(
        f"Missing-hours report saved: {missing_report}"
    )

    return df


# --------------------------------------------------
# 13. RUN VALIDATION FOR BOTH SERIES
# --------------------------------------------------

if __name__ == "__main__":

    for kind in ["D", "DF"]:

        validate(kind)