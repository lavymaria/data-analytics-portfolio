-- Run via psql from 03-nyc-taxi-dashboard/ directory:
\copy (SELECT * FROM vw_daily_metrics)    TO 'data/processed/vw_daily_metrics.csv'    WITH (FORMAT csv, HEADER true);
\copy (SELECT * FROM vw_hourly_demand)    TO 'data/processed/vw_hourly_demand.csv'    WITH (FORMAT csv, HEADER true);
\copy (SELECT * FROM vw_zone_revenue)     TO 'data/processed/vw_zone_revenues.csv'    WITH (FORMAT csv, HEADER true);
\copy (SELECT * FROM vw_monthly_revenue)  TO 'data/processed/monthly_revenue_view.csv' WITH (FORMAT csv, HEADER true);
\copy (SELECT * FROM vw_borough_revenue)  TO 'data/processed/borough_revenue_view.csv' WITH (FORMAT csv, HEADER true);
\copy (SELECT * FROM vw_top_pickups)      TO 'data/processed/top_pickup_zones.csv'    WITH (FORMAT csv, HEADER true);
\copy (SELECT * FROM taxi_zones ORDER BY locationid) TO 'data/processed/taxi_zones.csv' WITH (FORMAT csv, HEADER true);