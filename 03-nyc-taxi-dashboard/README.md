# NYC Yellow Taxi Analytics

End-to-end analytics project on NYC TLC yellow-taxi trips, Jan 2025 – Sep 2026: Python ETL → PostgreSQL → SQL views → Power BI dashboard.


## Results

| | |
|---|---|
| Trips | 74.80M over 638 days (≈117K per day) |
| Revenue | $2.11bn (≈$3.30M per day), about $28 per trip |
| Share of revenue by pickup borough | Manhattan 77%, Queens 18%, Brooklyn 4%, rest under 1% |

**Key findings**

1. **Airports earn far more per trip than the core.** JFK is 4th by trips (2.55M) but 1st by revenue ($187M, about $73 per trip). With LaGuardia ($136M) it brings in 15% of revenue from 6% of trips.
2. **Demand and revenue peak in the evening.** Trips peak at 18:00 (5.0M) and revenue at 17:00–18:00 (about $139M each); the quietest hour is 04:00.
3. **Revenue per trip is rising.** For Jan–Sep, 2026 trips are 2% lower than 2025 but revenue is 5% higher, so revenue per trip is up about 7% ($27.20 → $29.12).
4. **Disruption days are visible.** The lowest-volume days (about 23K–43K trips in Jan–Feb 2026) look like weather events and still need confirming.

## Pipeline

```
download_data.py → load_postgre_sql.py → data_cleaning.sql → analytics_table.sql → create_views.sql → CSV export → Power BI
```

- Monthly parquet files are loaded one transaction per file and logged in `etl_file_log`, so reruns skip files already loaded.
- Cleaning, the fact table and six reporting views are plain SQL.
- The dashboard has four pages: executive summary, hourly demand, geography and monthly trends.

## Data cleaning

Rows are kept only if the pickup is in the date window, the dropoff is after the pickup, fare, total and distance are positive, both zones are present and speed is under 100 mph. Fares and distances above the dataset's 99th percentile are also dropped, then duplicates are removed.

January 2025 shows the scale: 3,475,226 raw rows → 3,207,505 kept (about 7.7% dropped). Rule-by-rule counts are not yet recorded.

## Metric definitions

- **Revenue**: sum of `total_amount` (passenger spend including tips, tolls, taxes and fees), not operator income.
- **Tip %**: tips ÷ fares on credit-card trips only (cash tips are not recorded).
- **Borough and zone**: pickup location.

## Known issues (being fixed)

- **Percentile cut-off.** The 99th-percentile cap (about $72 and 19.5 miles) probably removes legitimate long airport trips, so airport and Queens revenue are likely understated. Replacement rules and a row-count audit are written and awaiting the re-run.
- **Outer-borough tips.** Brooklyn (3.9%) and Bronx (0.7%) credit-card tip rates look implausibly low and are being checked.
- **Fare jump.** Average fare rose about 15% from Nov to Dec 2025 with no change in distance. It is not yet explained.

## Run it

```bash
pip install pandas sqlalchemy psycopg2-binary python-dotenv requests pyarrow
cp .env.example .env          # set DB_PASSWORD
python scripts/download_data.py
python scripts/load_postgre_sql.py
psql -d nyc_taxi -f sql/data_cleaning.sql -f sql/analytics_table.sql -f sql/create_views.sql
python scripts/export_views.py
```

## Limitations

Yellow taxis only. 2026 covers Jan–Sep, so compare like-for-like months.
