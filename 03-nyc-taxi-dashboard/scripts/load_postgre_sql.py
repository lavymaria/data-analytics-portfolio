import io
import os
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv
from sqlalchemy import create_engine, text

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_PATH = PROJECT_ROOT / "data" / "raw"
ZONES_CSV = PROJECT_ROOT / "data" / "taxi_zone_lookup" / "taxi_zone_lookup.csv"
DDL_PATH = PROJECT_ROOT / "sql" / "create_tables.sql"

load_dotenv(PROJECT_ROOT / ".env")

TABLE_COLUMNS = [
    "vendorid",
    "pickup_datetime",
    "dropoff_datetime",
    "passenger_count",
    "trip_distance",
    "ratecodeid",
    "store_and_fwd_flag",
    "pulocationid",
    "dolocationid",
    "payment_type",
    "fare_amount",
    "extra",
    "mta_tax",
    "tip_amount",
    "tolls_amount",
    "improvement_surcharge",
    "total_amount",
    "congestion_surcharge",
    "airport_fee",
    "cbd_congestion_fee",
    "source_file",
]

INT_COLUMNS = [
    "vendorid",
    "passenger_count",
    "ratecodeid",
    "pulocationid",
    "dolocationid",
    "payment_type",
]


def get_engine():
    db_user = os.getenv("DB_USER", "postgres")
    db_password = os.getenv("DB_PASSWORD")
    db_host = os.getenv("DB_HOST", "localhost")
    db_port = os.getenv("DB_PORT", "5432")
    db_name = os.getenv("DB_NAME", "nyc_taxi")

    if not db_password:
        raise RuntimeError(
            "DB_PASSWORD environment variable is not set. "
            "Create a .env file in 03-nyc-taxi-dashboard/ from .env.example."
        )

    return create_engine(
        f"postgresql+psycopg2://{db_user}:{db_password}@{db_host}:{db_port}/{db_name}"
    )


def ensure_schema(engine) -> None:
    ddl_sql = DDL_PATH.read_text(encoding="utf-8")
    with engine.begin() as conn:
        conn.execute(text(ddl_sql))


def load_taxi_zones(engine) -> None:
    if not ZONES_CSV.exists():
        raise FileNotFoundError(f"Missing zone lookup file: {ZONES_CSV}")

    with engine.begin() as conn:
        existing = conn.execute(text("SELECT COUNT(*) FROM taxi_zones")).scalar()
        if existing and existing > 0:
            print(f"SKIPPING taxi_zones (already contains {existing} rows)")
            return

        zones_df = pd.read_csv(ZONES_CSV)
        zones_df.columns = zones_df.columns.str.lower()
        zones_df.to_sql("taxi_zones", conn, if_exists="append", index=False)
        print(f"LOADED taxi_zones: {len(zones_df)} rows")


def get_loaded_files(engine) -> set[str]:
    df = pd.read_sql("SELECT file_name FROM etl_file_log", engine)
    return set(df["file_name"])


def prepare_dataframe(df: pd.DataFrame, filename: str) -> pd.DataFrame:
    df.columns = df.columns.str.lower()
    df = df.rename(
        columns={
            "tpep_pickup_datetime": "pickup_datetime",
            "tpep_dropoff_datetime": "dropoff_datetime",
        }
    )

    if "cbd_congestion_fee" not in df.columns:
        df["cbd_congestion_fee"] = 0.0

    df["source_file"] = filename

    missing = set(TABLE_COLUMNS) - set(df.columns)
    if missing:
        raise ValueError(f"Missing required columns in {filename}: {sorted(missing)}")

    # Select exact columns in table order (drops unexpected extra columns like request_source)
    df = df[TABLE_COLUMNS].copy()

    # Coerce nullable float-encoded integers (e.g., 1.0 -> 1) so PostgreSQL SMALLINT/INTEGER COPY succeeds
    for col in INT_COLUMNS:
        df[col] = pd.to_numeric(df[col], errors="coerce").round().astype("Int64")

    return df


def copy_dataframe(conn, df: pd.DataFrame, chunk_size: int = 250_000) -> None:
    raw_conn = conn.connection
    cols_sql = ", ".join(TABLE_COLUMNS)
    copy_sql = f"COPY taxi_trips ({cols_sql}) FROM STDIN WITH (FORMAT csv, NULL '\\N')"

    with raw_conn.cursor() as cur:
        for start in range(0, len(df), chunk_size):
            chunk = df.iloc[start : start + chunk_size]
            buffer = io.StringIO()
            chunk.to_csv(buffer, index=False, header=False, na_rep="\\N")
            buffer.seek(0)
            cur.copy_expert(copy_sql, buffer)


def main() -> None:
    engine = get_engine()
    ensure_schema(engine)
    load_taxi_zones(engine)

    loaded_files = get_loaded_files(engine)
    files = sorted(RAW_PATH.glob("yellow_tripdata_*.parquet"))
    print(f"Found {len(files)} parquet files")

    for file in files:
        filename = file.name
        if filename in loaded_files:
            print(f"SKIPPING {filename}")
            continue

        print(f"LOADING {filename}...")
        df = pd.read_parquet(file)
        df = prepare_dataframe(df, filename)
        rows_loaded = len(df)

        # Single atomic transaction: bulk COPY + ETL log insert commit or roll back together
        with engine.begin() as conn:
            copy_dataframe(conn, df)
            conn.execute(
                text(
                    """
                    INSERT INTO etl_file_log (file_name, record_count)
                    VALUES (:file, :count)
                    """
                ),
                {"file": filename, "count": rows_loaded},
            )

        print(f"SUCCESS: {filename} ({rows_loaded:,} rows)")

    print("ETL COMPLETE")


if __name__ == "__main__":
    main()