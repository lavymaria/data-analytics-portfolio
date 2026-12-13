-- ==========================================
-- DATA CLEANING & DEDUPLICATION
-- ==========================================

DROP TABLE IF EXISTS taxi_trips_clean CASCADE;

CREATE TABLE taxi_trips_clean AS
WITH valid_base AS (
    SELECT *
    FROM taxi_trips
    WHERE pickup_datetime >= TIMESTAMP '2025-01-01 00:00:00'
      AND pickup_datetime <  TIMESTAMP '2026-10-01 00:00:00'
      AND dropoff_datetime > pickup_datetime
      AND fare_amount > 0
      AND total_amount > 0
      AND trip_distance > 0
      AND pulocationid IS NOT NULL
      AND dolocationid IS NOT NULL
      -- Exclude physically implausible speeds (> 100 mph)
      AND (
          trip_distance / (EXTRACT(EPOCH FROM (dropoff_datetime - pickup_datetime)) / 3600.0)
      ) <= 100.0
),
thresholds AS (
    SELECT
        PERCENTILE_CONT(0.99) WITHIN GROUP (ORDER BY fare_amount)   AS fare_limit,
        PERCENTILE_CONT(0.99) WITHIN GROUP (ORDER BY trip_distance) AS distance_limit
    FROM valid_base
),
deduplicated AS (
    SELECT
        v.*,
        ROW_NUMBER() OVER (
            PARTITION BY
                v.vendorid,
                v.pickup_datetime,
                v.dropoff_datetime,
                v.pulocationid,
                v.dolocationid,
                v.trip_distance,
                v.fare_amount,
                v.total_amount
            ORDER BY v.source_file
        ) AS rn
    FROM valid_base v
    CROSS JOIN thresholds th
    WHERE v.fare_amount   <= th.fare_limit
      AND v.trip_distance <= th.distance_limit
)
SELECT
    vendorid,
    pickup_datetime,
    dropoff_datetime,
    passenger_count,
    trip_distance,
    ratecodeid,
    store_and_fwd_flag,
    pulocationid,
    dolocationid,
    payment_type,
    fare_amount,
    extra,
    mta_tax,
    tip_amount,
    tolls_amount,
    improvement_surcharge,
    total_amount,
    congestion_surcharge,
    airport_fee,
    cbd_congestion_fee,
    source_file
FROM deduplicated
WHERE rn = 1;

ANALYZE taxi_trips_clean;