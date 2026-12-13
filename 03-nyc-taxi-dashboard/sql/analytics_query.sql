-- highest revenue borough
SELECT

z.borough,

SUM(f.total_amount)
AS revenue

FROM fact_trip_summary f

JOIN taxi_zones z

ON f.pulocationid = z.locationid

GROUP BY z.borough

ORDER BY revenue DESC;


-- busiest pickup hour
SELECT

pickup_hour,

COUNT(*)

FROM fact_trip_summary

GROUP BY pickup_hour

ORDER BY 2 DESC;

-- average tip by payment type
SELECT

payment_type,

AVG(tip_percentage)

FROM fact_trip_summary

GROUP BY payment_type;

-- Highest revenue borough
SELECT
    COALESCE(z.borough, 'Unknown')         AS borough,
    ROUND(SUM(f.total_amount)::NUMERIC, 2) AS revenue
FROM fact_trip_summary f
LEFT JOIN taxi_zones z
    ON f.pulocationid = z.locationid
GROUP BY 1
ORDER BY revenue DESC;

-- Busiest pickup hour
SELECT
    pickup_hour,
    COUNT(*) AS trips
FROM fact_trip_summary
GROUP BY pickup_hour
ORDER BY trips DESC;

-- Weighted tip percentage by payment type
SELECT
    CASE f.payment_type
        WHEN 1 THEN 'Credit card'
        WHEN 2 THEN 'Cash'
        WHEN 3 THEN 'No charge'
        WHEN 4 THEN 'Dispute'
        WHEN 5 THEN 'Unknown'
        WHEN 6 THEN 'Voided trip'
        ELSE 'Other'
    END AS payment_method,
    COUNT(*) AS trips,
    ROUND(
        (SUM(f.tip_amount) / NULLIF(SUM(f.fare_amount), 0) * 100.0)::NUMERIC,
        2
    ) AS weighted_tip_pct
FROM fact_trip_summary f
GROUP BY f.payment_type
ORDER BY trips DESC;
