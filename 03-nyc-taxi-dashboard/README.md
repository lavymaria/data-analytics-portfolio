# NYC Yellow Taxi Analytics Dashboard (2025–2026)

End-to-end analytics pipeline and Power BI dashboard analyzing NYC TLC Yellow Taxi trip records (Jan 2025 – Sep 2026) using Python, PostgreSQL, and Power BI.

## Architecture
1. **Extract (`scripts/download_data.py`)**: Streams monthly NYC TLC Parquet files and the taxi zone lookup CSV with atomic `.part` downloads.
2. **Load (`scripts/load_postgres.py`)**: Bulk-loads Parquet files into PostgreSQL via `COPY` with single-transaction idempotency tracked in `etl_file_log`.
3. **Transform (`sql/data_cleaning.sql`, `sql/analytics_table.sql`)**: Filters invalid dates, negative/zero values, >99th percentile outliers, implausible speeds (>100 mph), and duplicate records to build `fact_trip_summary`.
4. **Serve (`sql/create_views.sql`, `scripts/export_views.py`)**: Exposes pre-aggregated views (`vw_daily_metrics`, `vw_hourly_demand`, `vw_monthly_revenue`, `vw_borough_revenue`, `vw_zone_revenue`, `vw_top_pickups`).
5. **Visualize (`dashboard/nyc_taxi.pbix`)**: Interactive Power BI dashboard.

## Setup & Usage
1. Create a virtual environment and install dependencies: `pip install -r ../requirements.txt`
2. Copy `.env.example` to `.env` and fill in your PostgreSQL credentials.
3. Run:
   - `python scripts/download_data.py`
   - `python scripts/load_postgres.py`
   - `psql -U postgres -d nyc_taxi -f sql/data_cleaning.sql`
   - `psql -U postgres -d nyc_taxi -f sql/analytics_table.sql`
   - `psql -U postgres -d nyc_taxi -f sql/create_views.sql`
   - `python scripts/export_views.py`

## Dashboard Preview