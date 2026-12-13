-- ==========================================
-- REPORTING VIEWS FOR POWER BI
-- ==========================================

-- 1. Daily metrics view
CREATE OR REPLACE VIEW vw_daily_metrics AS
SELECT
    DATE(pickup_datetime)                  AS trip_date,
    COUNT(*)                               AS total_trips,
    ROUND(SUM(total_amount)::NUMERIC, 2)   AS revenue,
    ROUND(AVG(fare_amount)::NUMERIC, 2)    AS avg_fare,
    ROUND(AVG(trip_distance)::NUMERIC, 2)  AS avg_distance
FROM fact_trip_summary
GROUP BY 1
ORDER BY 1;

-- 2. Hourly demand view
CREATE OR REPLACE VIEW vw_hourly_demand AS
SELECT
    pickup_hour,
    COUNT(*)                             AS trips,
    ROUND(SUM(total_amount)::NUMERIC, 2) AS revenue
FROM fact_trip_summary
GROUP BY pickup_hour
ORDER BY pickup_hour;

-- 3. Zone revenue view
CREATE OR REPLACE VIEW vw_zone_revenue AS
SELECT
    COALESCE(z.zone, 'Unknown')            AS zone,
    COALESCE(z.borough, 'Unknown')         AS borough,
    COUNT(*)                               AS trips,
    ROUND(SUM(f.total_amount)::NUMERIC, 2) AS revenue
FROM fact_trip_summary f
LEFT JOIN taxi_zones z
    ON z.locationid = f.pulocationid
GROUP BY 1, 2
ORDER BY revenue DESC;

-- 4. Monthly revenue view
CREATE OR REPLACE VIEW vw_monthly_revenue AS
SELECT
    pickup_year,
    pickup_month,
    COUNT(*)                             AS total_trips,
    ROUND(SUM(total_amount)::NUMERIC, 2) AS total_revenue,
    ROUND(AVG(fare_amount)::NUMERIC, 2)  AS avg_fare,
    ROUND(AVG(tip_amount)::NUMERIC, 2)   AS avg_tip
FROM fact_trip_summary
GROUP BY pickup_year, pickup_month
ORDER BY pickup_year, pickup_month;

-- 5. Borough revenue view (weighted credit-card tip %)
CREATE OR REPLACE VIEW vw_borough_revenue AS
SELECT
    COALESCE(z.borough, 'Unknown')         AS borough,
    COUNT(*)                               AS trips,
    ROUND(SUM(f.total_amount)::NUMERIC, 2) AS revenue,
    ROUND(AVG(f.trip_distance)::NUMERIC, 2) AS avg_distance,
    ROUND(
        (
            SUM(CASE WHEN f.payment_type = 1 THEN f.tip_amount ELSE 0 END)
            / NULLIF(SUM(CASE WHEN f.payment_type = 1 THEN f.fare_amount ELSE 0 END), 0)
            * 100.0
        )::NUMERIC,
        2
    ) AS avg_tip_pct
FROM fact_trip_summary f
LEFT JOIN taxi_zones z
    ON f.pulocationid = z.locationid
GROUP BY 1
ORDER BY revenue DESC;

-- 6. Top pickup zones view
CREATE OR REPLACE VIEW vw_top_pickups AS
SELECT
    COALESCE(z.zone, 'Unknown')    AS zone,
    COALESCE(z.borough, 'Unknown') AS borough,
    COUNT(*)                       AS trip_count
FROM fact_trip_summary f
LEFT JOIN taxi_zones z
    ON f.pulocationid = z.locationid
GROUP BY 1, 2
ORDER BY trip_count DESC;