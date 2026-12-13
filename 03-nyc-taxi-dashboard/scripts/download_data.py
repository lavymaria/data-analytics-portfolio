import argparse
from pathlib import Path
import requests

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_DATA_PATH = PROJECT_ROOT / "data" / "raw"
LOOKUP_PATH = PROJECT_ROOT / "data" / "taxi_zone_lookup" / "taxi_zone_lookup.csv"

TRIP_BASE_URL = "https://d37ci6vzurychx.cloudfront.net/trip-data"
LOOKUP_URL = "https://d37ci6vzurychx.cloudfront.net/misc/taxi_zone_lookup.csv"


def generate_months(start_ym: str, end_ym: str) -> list[str]:
    start_year, start_month = map(int, start_ym.split("-"))
    end_year, end_month = map(int, end_ym.split("-"))

    months = []
    year, month = start_year, start_month
    while year < end_year or (year == end_year and month <= end_month):
        months.append(f"{year}-{month:02d}")
        month += 1
        if month > 12:
            month = 1
            year += 1
    return months


def download_file(url: str, destination: Path) -> None:
    if destination.exists():
        print(f"SKIPPING (already exists): {destination.name}")
        return

    destination.parent.mkdir(parents=True, exist_ok=True)
    temp_file = destination.with_suffix(destination.suffix + ".part")
    print(f"DOWNLOADING {destination.name}...")

    try:
        with requests.get(url, stream=True, timeout=(30, 300)) as response:
            if response.status_code != 200:
                print(f"FAILED ({response.status_code}): {destination.name}")
                return

            with open(temp_file, "wb") as f:
                for chunk in response.iter_content(chunk_size=1024 * 1024):
                    if chunk:
                        f.write(chunk)

        temp_file.replace(destination)
        size_mb = round(destination.stat().st_size / (1024 * 1024), 2)
        print(f"OK: {destination.name} ({size_mb} MB)")

    except requests.exceptions.RequestException as exc:
        if temp_file.exists():
            temp_file.unlink()
        print(f"ERROR downloading {destination.name}: {exc}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Download NYC Yellow Taxi parquet data.")
    parser.add_argument("--start", default="2025-01", help="Start month YYYY-MM")
    parser.add_argument("--end", default="2026-09", help="End month YYYY-MM")
    args = parser.parse_args()

    download_file(LOOKUP_URL, LOOKUP_PATH)

    for ym in generate_months(args.start, args.end):
        filename = f"yellow_tripdata_{ym}.parquet"
        download_file(f"{TRIP_BASE_URL}/{filename}", RAW_DATA_PATH / filename)

    print("Download process completed.")


if __name__ == "__main__":
    main()