from pathlib import Path
import pandas as pd


# --------------------------------------------------
# 1. PROJECT PATHS
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parent.parent

PROCESSED = PROJECT_ROOT / "data" / "processed"


# --------------------------------------------------
# 2. LOAD MISSING FORECAST HOURS
# --------------------------------------------------

missing_df = pd.read_csv(
    PROCESSED / "ERCO_DF_missing_hours.csv"
)

missing_df["timestamp"] = pd.to_datetime(
    missing_df["missing_timestamp_utc"],
    utc=True
)

missing_df["date"] = missing_df["timestamp"].dt.date

missing_df["month"] = (
    missing_df["timestamp"].dt.strftime("%Y-%m")
)


# --------------------------------------------------
# 3. SUMMARIZE MISSING HOURS
# --------------------------------------------------

print("\nTOTAL MISSING HOURS")
print(len(missing_df))

print("\nMISSING HOURS BY MONTH")
print(missing_df.groupby("month").size())

print("\nMISSING HOURS BY DATE")
print(missing_df.groupby("date").size())


# --------------------------------------------------
# 4. IDENTIFY CONSECUTIVE MISSING BLOCKS
# --------------------------------------------------

missing = (
    missing_df["timestamp"]
    .sort_values()
    .reset_index(drop=True)
)

time_difference = missing.diff()

new_block = time_difference.ne(
    pd.Timedelta(hours=1)
)

block_id = new_block.cumsum()

gap_summary = (
    pd.DataFrame({
        "timestamp": missing,
        "block_id": block_id
    })
    .groupby("block_id")
    .agg(
        start_utc=("timestamp", "min"),
        end_utc=("timestamp", "max"),
        missing_hours=("timestamp", "size")
    )
    .reset_index(drop=True)
)

print("\nCONSECUTIVE MISSING-HOUR BLOCKS")
print(gap_summary.to_string(index=False))

print("\nTOTAL HOURS ACROSS BLOCKS")
print(gap_summary["missing_hours"].sum())


# --------------------------------------------------
# 5. CHECK ACTUAL AND FORECAST DATE COVERAGE
# --------------------------------------------------

actual_df = pd.read_parquet(
    PROCESSED / "ERCO_D_audited.parquet"
)

forecast_df = pd.read_parquet(
    PROCESSED / "ERCO_DF_audited.parquet"
)

for name, dataset in [
    ("Actual demand", actual_df),
    ("Day-ahead forecast", forecast_df)
]:

    print(f"\n{name}")

    print(
        "Start:",
        dataset["timestamp_utc"].min()
    )

    print(
        "End:",
        dataset["timestamp_utc"].max()
    )

    print("Rows:", len(dataset))


# --------------------------------------------------
# 6. SAVE GAP SUMMARY
# --------------------------------------------------

output_file = (
    PROCESSED / "ERCO_DF_missing_blocks.csv"
)

gap_summary.to_csv(
    output_file,
    index=False
)

print(f"\nGap summary saved: {output_file}")