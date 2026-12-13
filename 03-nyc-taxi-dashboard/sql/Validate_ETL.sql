SELECT COUNT(*)
FROM taxi_trips;

SELECT *
FROM etl_file_log;

SELECT COUNT(*) AS raw_rows FROM taxi_trips;
SELECT COUNT(*) AS clean_rows FROM taxi_trips_clean;
SELECT COUNT(*) AS fact_rows FROM fact_trip_summary;

SELECT * FROM etl_file_log ORDER BY file_name;

-- Should return 0 rows (no out-of-range dates)
SELECT * FROM vw_monthly_revenue
WHERE pickup_year < 2025 OR (pickup_year = 2026 AND pickup_month > 9);

-- Check realistic borough averages & weighted tip percentages (~15-22%)
SELECT * FROM vw_borough_revenue;

SELECT COUNT(*) AS raw_rows FROM taxi_trips;
SELECT COUNT(*) AS clean_rows FROM taxi_trips_clean;
SELECT COUNT(*) AS fact_rows FROM fact_trip_summary;

SELECT
    current_database() AS database_name,
    current_schema()   AS schema_name,
    current_user AS user_name;

SELECT
    schemaname,
    tablename
FROM pg_tables
WHERE tablename IN(
    'taxi_trips',
    'taxi_trips_clean',
    'fact_trip_summary',
    'taxi_zones',
    'etl_file_log'
)
ORDER BY schemaname, tablename;
 
SELECT COUNT(*) AS raw_rows 
FROM public.taxi_trips;

--SELECT COUNT(*)
--FROM public.etl_file_log_backup_20261213;

SELECT COUNT(*) AS original_logs
FROM public.etl_file_log;

--SELECT COUNT(*) AS backup_logs
--FROM public.etl_file_log_backup_20261213;

--BEGIN;

--DELETE FROM public.etl_file_log;

--SELECT COUNT(*) AS remaining_logs
--FROM public.etl_file_log;
--COMMIT;

--SELECT COUNT(*) AS files_loaded,
--       SUM(record_count) AS total_records
--FROM public.etl_file_log;