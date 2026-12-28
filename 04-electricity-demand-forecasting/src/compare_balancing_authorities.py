from pathlib import Path
import os
import time

import pandas as pd
import requests
from dotenv import load_dotenv

# --------------------------------------------------
# 1. Project configuration
# --------------------------------------------------

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")

API_KEY = os.getenv("EIA_API_KEY")

if not API_KEY:
    raise ValueError("EIA_API_KEY is missing from .env")

BASE_URL = (
    "https://api.eia.gov/v2/electricity/"
    "rto/region-data"
)

CANDIDATES = ["PJM", "ERCO"]

START = "2026-01-01T00"
END = "2026-11-30T23"

OUTPUT = ROOT / "reports"
OUTPUT.mkdir(parents=True, exist_ok=True)

session = requests.Session()


# --------------------------------------------------
# 2. Make API requests
# --------------------------------------------------

def get_json(url, params=None):
    response = session.get(
        url,
        params=params,
        timeout=60
    )

    response.raise_for_status()

    result = response.json()

    if "error" in result:
        raise RuntimeError(result["error"])

    return result


# --------------------------------------------------
# 3. Verify respondent IDs
# --------------------------------------------------

def verify_respondents():

    url = f"{BASE_URL}/facet/respondent/"

    result = get_json(
        url,
        {"api_key": API_KEY}
    )

    options = result["response"]["facets"]

    print("\nAVAILABLE CANDIDATES")

    for candidate in CANDIDATES:

        matches = [
            item for item in options
            if item.get("id") == candidate
        ]

        if not matches:
            raise ValueError(
                f"Respondent {candidate} not found"
            )

        print(candidate, matches[0])


# --------------------------------------------------
# 4. Download hourly data
# --------------------------------------------------

def download_data(respondent, data_type):

    records = []
    offset = 0
    page_size = 5000

    while True:

        params = {
            "api_key": API_KEY,
            "frequency": "hourly",
            "data[0]": "value",
            "facets[respondent][]": respondent,
            "facets[type][]": data_type,
            "start": START,
            "end": END,
            "sort[0][column]": "period",
            "sort[0][direction]": "asc",
            "offset": offset,
            "length": page_size
        }

        result = get_json(
            f"{BASE_URL}/data/",
            params
        )

        batch = result["response"]["data"]

        if not batch:
            break

        records.extend(batch)

        offset += len(batch)

        print(
            respondent,
            data_type,
            "Downloaded:",
            len(records)
        )

        if len(batch) < page_size:
            break

        time.sleep(0.2)

    return pd.DataFrame(records)


# --------------------------------------------------
# 5. Assess data quality
# --------------------------------------------------

def assess_quality(df, respondent, data_type):

    expected_hours = 8016  
    if df.empty:
        return {
            "respondent": respondent,
            "type": data_type,
            "records": 0,
            "unique_hours": 0,
            "missing_hours": expected_hours,
            "completeness_pct": 0,
            "duplicate_timestamps": 0,
            "negative_values": 0,
            "zero_values": 0,
            "missing_values": 0
        }

    df = df.copy()

    df["period"] = pd.to_datetime(
        df["period"],
        utc=True
    )

    df["value"] = pd.to_numeric(
        df["value"],
        errors="coerce"
    )

    unique_hours = df["period"].nunique()

    duplicates = df["period"].duplicated().sum()

    missing_hours = max(
        0,
        expected_hours - unique_hours
    )

    completeness = (
        unique_hours / expected_hours
    ) * 100

    return {
        "respondent": respondent,
        "type": data_type,
        "records": len(df),
        "unique_hours": unique_hours,
        "missing_hours": missing_hours,
        "completeness_pct": round(completeness, 2),
        "duplicate_timestamps": duplicates,
        "negative_values": int(
            (df["value"] < 0).sum()
        ),
        "zero_values": int(
            (df["value"] == 0).sum()
        ),
        "missing_values": int(
            df["value"].isna().sum()
        )
    }


# --------------------------------------------------
# 6. Compare actual demand and forecasts
# --------------------------------------------------

def paired_forecast_hours(actual, forecast):

    if actual.empty or forecast.empty:
        return 0

    actual = actual.copy()
    forecast = forecast.copy()

    actual["value"] = pd.to_numeric(
        actual["value"], errors="coerce"
    )

    forecast["value"] = pd.to_numeric(
        forecast["value"], errors="coerce"
    )

    actual = actual.dropna(subset=["value"])
    forecast = forecast.dropna(subset=["value"])

    paired = actual[["period"]].merge(
        forecast[["period"]],
        on="period",
        how="inner"
    )

    return paired["period"].nunique()



# --------------------------------------------------
# 7. Main execution
# --------------------------------------------------

def main():

    verify_respondents()

    results = []

    for respondent in CANDIDATES:

        print(
            f"\nChecking {respondent}"
        )

        # D = Actual demand
        actual = download_data(
            respondent, "D"
        )

        # DF = Day-ahead demand forecast
        forecast = download_data(
            respondent, "DF"
        )

        actual_stats = assess_quality(
            actual, respondent, "D"
        )

        forecast_stats = assess_quality(
            forecast, respondent, "DF"
        )

        paired = paired_forecast_hours(
            actual, forecast
        )

        actual_stats["paired_forecast_hours"] = paired

        results.append(actual_stats)
        results.append(forecast_stats)

        comparison = pd.DataFrame(results)

        output_file = OUTPUT / f"ba_comparison_{START[:4]}.csv"

        comparison.to_csv(
            output_file,
            index=False
        )

        print("\nCOMPARISON RESULTS")
        print(comparison.to_string(index=False))

        print("\nSaved report to:", output_file)


if __name__ == "__main__":
    main()