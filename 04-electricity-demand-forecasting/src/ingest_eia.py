"""
ERCOT Electricity Demand Ingestion Pipeline

Downloads:
    D  - Actual electricity demand
    DF - Day-ahead demand forecast

Includes:
    - EIA API pagination
    - UTC timestamps
    - Extraction timestamps
    - Hourly completeness checks
    - Missing and duplicate detection
    - Actual/forecast pairing checks
    - Parquet and JSON outputs
"""

import json
import os
import sys
import time

from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd
import requests

from dotenv import load_dotenv


# ==========================================================
# 1. PROJECT PATHS
# ==========================================================

PROJECT_ROOT = Path(__file__).resolve().parents[1]

sys.path.insert(0, str(PROJECT_ROOT))

from config import settings


RAW_DIR = PROJECT_ROOT / "data" / "raw"

RAW_DIR.mkdir(
    parents=True,
    exist_ok=True
)


# ==========================================================
# 2. LOAD CONFIGURATION
# ==========================================================

load_dotenv(PROJECT_ROOT / ".env")

API_KEY = os.getenv("EIA_API_KEY")

if not API_KEY or API_KEY.startswith("PASTE_"):
    raise RuntimeError(
        "EIA_API_KEY is missing or invalid in .env"
    )

AUTHORITY = settings.BALANCING_AUTHORITY

if AUTHORITY != "ERCO":
    raise ValueError(
        "This ingestion pipeline is configured for ERCO."
    )

START = settings.START_DATE[:13]

PAGE_SIZE = settings.API_PAGE_SIZE

BASE_URL = (
    "https://api.eia.gov/v2/electricity/"
    "rto/region-data/data/"
)

# Use the latest fully elapsed UTC hour.
# This is a provisional cutoff, not proof of EIA availability.
END = (
    datetime.now(timezone.utc) - timedelta(hours=1)
).strftime("%Y-%m-%dT%H")

EXTRACTED_AT = datetime.now(timezone.utc).isoformat()

RUN_ID = datetime.now(timezone.utc).strftime(
    "%Y%m%dT%H%M%SZ"
)


# ==========================================================
# 3. REQUEST DATA FROM EIA
# ==========================================================

def download_series(series_type):

    print(f"\nDownloading ERCO {series_type}...")

    rows = []
    offset = 0
    reported_total = None

    with requests.Session() as session:

        while True:

            params = {
                "api_key": API_KEY,
                "frequency": "hourly",
                "data[0]": "value",
                "facets[respondent][]": AUTHORITY,
                "facets[type][]": series_type,
                "start": START,
                "end": END,
                "sort[0][column]": "period",
                "sort[0][direction]": "asc",
                "offset": offset,
                "length": PAGE_SIZE
            }

            response = session.get(
                BASE_URL,
                params=params,
                timeout=60
            )

            response.raise_for_status()

            payload = response.json()

            if "error" in payload:
                raise RuntimeError(
                    str(payload["error"])
                )

            result = payload.get("response", {})

            block = result.get("data", [])

            total = int(result.get("total", 0))

            if reported_total is None:
                reported_total = total

            if not block and offset < reported_total:
                raise RuntimeError(
                    "Unexpected empty API page before "
                    "all records were downloaded."
                )

            rows.extend(block)

            offset += len(block)

            print(
                f"{series_type}: "
                f"{offset:,} / {reported_total:,} records"
            )

            if offset >= reported_total:
                break

            time.sleep(0.2)

    if not rows:
        raise ValueError(
            f"No observations returned for {series_type}"
        )

    if len(rows) != reported_total:
        raise RuntimeError(
            f"Incomplete API retrieval: "
            f"{len(rows)} of {reported_total} records"
        )

    return pd.DataFrame(rows)


# ==========================================================
# 4. VALIDATE OBSERVATIONS
# ==========================================================

def validate_series(df, series_type):

    df = df.copy()

    # Preserve original EIA timestamp labels.
    df["period_original"] = df["period"]

    # Parse the labels as UTC.
    df["timestamp_utc"] = pd.to_datetime(
        df["period"],
        utc=True,
        errors="coerce"
    )

    df["value_numeric"] = pd.to_numeric(
        df["value"],
        errors="coerce"
    )

    # Keep extraction metadata.
    df["extracted_at_utc"] = EXTRACTED_AT

    # Check whether timestamp parsing failed.
    invalid_timestamps = int(
        df["timestamp_utc"].isna().sum()
    )

    valid_timestamps = df[
        "timestamp_utc"
    ].dropna()

    duplicate_timestamps = int(
        valid_timestamps.duplicated().sum()
    )

    # Build the expected hourly UTC index.
    expected_index = pd.date_range(
        start=pd.Timestamp(START, tz="UTC"),
        end=pd.Timestamp(END, tz="UTC"),
        freq="h"
    )

    observed_index = pd.DatetimeIndex(
        valid_timestamps.unique()
    )

    missing_hours = expected_index.difference(
        observed_index
    )

    unexpected_hours = observed_index.difference(
        expected_index
    )

    missing_values = int(
        df["value_numeric"].isna().sum()
    )

    negative_values = int(
        (df["value_numeric"] < 0).sum()
    )

    zero_values = int(
        (df["value_numeric"] == 0).sum()
    )

    # Count hours with at least one valid numeric value.
    usable_hours = df.loc[
        df["timestamp_utc"].notna()
        & df["value_numeric"].notna(),
        "timestamp_utc"
    ].nunique()

    expected_hours = len(expected_index)

    completeness_pct = (
        100 * usable_hours / expected_hours
        if expected_hours
        else 0
    )

    report = {
        "authority": AUTHORITY,
        "series_type": series_type,
        "extracted_at_utc": EXTRACTED_AT,
        "requested_start_utc": START,
        "requested_end_utc": END,
        "expected_hours": expected_hours,
        "downloaded_records": len(df),
        "unique_timestamps": int(
            observed_index.nunique()
        ),
        "usable_numeric_hours": int(usable_hours),
        "missing_timestamp_hours": len(missing_hours),
        "missing_numeric_values": missing_values,
        "duplicate_timestamps": duplicate_timestamps,
        "invalid_timestamps": invalid_timestamps,
        "unexpected_timestamp_hours": len(
            unexpected_hours
        ),
        "negative_values": negative_values,
        "zero_values": zero_values,
        "usable_completeness_pct": round(
            completeness_pct, 4
        ),
        "first_observed_timestamp": (
            valid_timestamps.min().isoformat()
            if not valid_timestamps.empty
            else None
        ),
        "last_observed_timestamp": (
            valid_timestamps.max().isoformat()
            if not valid_timestamps.empty
            else None
        ),
        "timestamp_label_convention": "unverified"
    }

    return df, report


# ==========================================================
# 5. SAVE DATA AND METADATA
# ==========================================================

def save_series(df, report, series_type):

    prefix = f"{AUTHORITY}_{series_type}_{RUN_ID}"

    parquet_path = RAW_DIR / f"{prefix}.parquet"

    manifest_path = RAW_DIR / (
        f"{prefix}_manifest.json"
    )

    df.to_parquet(
        parquet_path,
        index=False
    )

    manifest = {
        **report,
        "endpoint": BASE_URL,
        "data_file": parquet_path.name,
        "api_page_size": PAGE_SIZE,
        "value_units": (
            df["value-units"].dropna().unique().tolist()
            if "value-units" in df.columns
            else []
        )
    }

    manifest_path.write_text(
        json.dumps(manifest, indent=2),
        encoding="utf-8"
    )

    print(f"\nSaved: {parquet_path.name}")
    print(f"Saved: {manifest_path.name}")


# ==========================================================
# 6. CHECK ACTUAL/FORECAST PAIRING
# ==========================================================

def check_forecast_pairs(actual, forecast):

    actual_valid = actual.loc[
        actual["timestamp_utc"].notna()
        & actual["value_numeric"].notna(),
        ["timestamp_utc"]
    ].drop_duplicates()

    forecast_valid = forecast.loc[
        forecast["timestamp_utc"].notna()
        & forecast["value_numeric"].notna(),
        ["timestamp_utc"]
    ].drop_duplicates()

    paired = actual_valid.merge(
        forecast_valid,
        on="timestamp_utc",
        how="inner"
    )

    return {
        "valid_actual_hours": len(actual_valid),
        "valid_forecast_hours": len(forecast_valid),
        "paired_valid_hours": len(paired),
        "pairing_pct_of_actual": round(
            100 * len(paired) / len(actual_valid),
            4
        ) if len(actual_valid) else 0
    }


# ==========================================================
# 7. MAIN PIPELINE
# ==========================================================

def main():

    print("\nERCOT EIA INGESTION PIPELINE")
    print("Authority:", AUTHORITY)
    print("Start:", START)
    print("End:", END)
    print("Extraction:", EXTRACTED_AT)

    datasets = {}
    reports = {}

    for series_type in ["D", "DF"]:

        raw = download_series(series_type)

        validated, report = validate_series(
            raw,
            series_type
        )

        datasets[series_type] = validated
        reports[series_type] = report

        save_series(
            validated,
            report,
            series_type
        )

        print(
            f"\n{series_type} completeness: "
            f"{report['usable_completeness_pct']}%"
        )

        print(
            "Missing timestamp hours:",
            report["missing_timestamp_hours"]
        )

        print(
            "Missing numeric values:",
            report["missing_numeric_values"]
        )

    pairing = check_forecast_pairs(
        datasets["D"],
        datasets["DF"]
    )

    quality_summary = {
        "authority": AUTHORITY,
        "run_id": RUN_ID,
        "extracted_at_utc": EXTRACTED_AT,
        "actual_demand": reports["D"],
        "day_ahead_forecast": reports["DF"],
        "forecast_pairing": pairing
    }

    summary_path = RAW_DIR / (
        f"{AUTHORITY}_{RUN_ID}_quality_summary.json"
    )

    summary_path.write_text(
        json.dumps(quality_summary, indent=2),
        encoding="utf-8"
    )

    print("\nFORECAST PAIRING")
    print(json.dumps(pairing, indent=2))

    print("\nQuality summary:", summary_path.name)
    print("\nIngestion completed.")


if __name__ == "__main__":
    main()