import os
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv
from sqlalchemy import create_engine

PROJECT_ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = PROJECT_ROOT / "data" / "processed"
OUT_DIR.mkdir(parents=True, exist_ok=True)

load_dotenv(PROJECT_ROOT / ".env")

EXPORTS = {
    "vw_daily_metrics.csv": "SELECT * FROM vw_daily_metrics",
    "vw_hourly_demand.csv": "SELECT * FROM vw_hourly_demand",
    "vw_zone_revenues.csv": "SELECT * FROM vw_zone_revenue",
    "monthly_revenue_view.csv": "SELECT * FROM vw_monthly_revenue",
    "borough_revenue_view.csv": "SELECT * FROM vw_borough_revenue",
    "top_pickup_zones.csv": "SELECT * FROM vw_top_pickups",
    "taxi_zones.csv": "SELECT * FROM taxi_zones ORDER BY locationid",
}


def main() -> None:
    db_user = os.getenv("DB_USER", "postgres")
    db_password = os.getenv("DB_PASSWORD")
    db_host = os.getenv("DB_HOST", "localhost")
    db_port = os.getenv("DB_PORT", "5432")
    db_name = os.getenv("DB_NAME", "nyc_taxi")

    if not db_password:
        raise RuntimeError("DB_PASSWORD environment variable is not set.")

    engine = create_engine(
        f"postgresql+psycopg2://{db_user}:{db_password}@{db_host}:{db_port}/{db_name}"
    )

    for filename, query in EXPORTS.items():
        df = pd.read_sql(query, engine)
        out_path = OUT_DIR / filename
        df.to_csv(out_path, index=False)
        print(f"EXPORTED {filename} ({len(df):,} rows)")


if __name__ == "__main__":
    main()
    