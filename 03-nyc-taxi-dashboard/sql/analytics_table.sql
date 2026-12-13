-- ==========================================
-- ANALYTICAL FACT TABLE
-- ==========================================

DROP TABLE IF EXISTS fact_trip_summary CASCADE;

CREATE TABLE fact_trip_summary AS
SELECT
    vendorid,
    pickup_datetime,
    dropoff_datetime,
    pulocationid,
    dolocationid,
    passenger_count,
    ratecodeid,
    payment_type,
    trip_distance,
    fare_amount,
    tip_amount,
    tolls_amount,
    congestion_surcharge,
    airport_fee,
    cbd_congestion_fee,
    total_amount,
    EXTRACT(EPOCH FROM (dropoff_datetime - pickup_datetime)) / 60.0 AS trip_duration_minutes,
    fare_amount / NULLIF(trip_distance, 0)                            AS fare_per_mile,
    (tip_amount / NULLIF(fare_amount, 0)) * 100.0                     AS tip_percentage,
    trip_distance / NULLIF(
        EXTRACT(EPOCH FROM (dropoff_datetime - pickup_datetime)) / 3600.0,
        0
    )                                                                 AS speed_mph,
    EXTRACT(HOUR  FROM pickup_datetime)::SMALLINT                     AS pickup_hour,
    EXTRACT(DOW   FROM pickup_datetime)::SMALLINT                     AS pickup_day,
    EXTRACT(MONTH FROM pickup_datetime)::SMALLINT                     AS pickup_month,
    EXTRACT(YEAR  FROM pickup_datetime)::SMALLINT                     AS pickup_year
FROM taxi_trips_clean;

CREATE INDEX idx_fact_pickup_dt   ON fact_trip_summary (pickup_datetime);
CREATE INDEX idx_fact_pu_location ON fact_trip_summary (pulocationid);
CREATE INDEX idx_fact_year_month  ON fact_trip_summary (pickup_year, pickup_month);
CREATE INDEX idx_fact_hour        ON fact_trip_summary (pickup_hour);

ANALYZE fact_trip_summary;

