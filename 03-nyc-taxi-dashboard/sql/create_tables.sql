-- ==========================================
-- RAW & REFERENCE SCHEMA DDL
-- ==========================================



CREATE TABLE IF NOT EXISTS taxi_trips (
    vendorid              SMALLINT,
    pickup_datetime       TIMESTAMP NOT NULL,
    dropoff_datetime      TIMESTAMP NOT NULL,
    passenger_count       SMALLINT,
    trip_distance         NUMERIC(12, 2),
    ratecodeid            SMALLINT,
    store_and_fwd_flag    VARCHAR(10),
    pulocationid          INTEGER,
    dolocationid          INTEGER,
    payment_type          SMALLINT,
    fare_amount           NUMERIC(12, 2),
    extra                 NUMERIC(10, 2),
    mta_tax               NUMERIC(10, 2),
    tip_amount            NUMERIC(10, 2),
    tolls_amount          NUMERIC(10, 2),
    improvement_surcharge NUMERIC(10, 2),
    total_amount          NUMERIC(12, 2),
    congestion_surcharge  NUMERIC(10, 2),
    airport_fee           NUMERIC(10, 2),
    cbd_congestion_fee    NUMERIC(10, 2),
    source_file           VARCHAR(100) NOT NULL
);

CREATE TABLE IF NOT EXISTS taxi_zones (
    locationid   INTEGER PRIMARY KEY,
    borough      VARCHAR(50),
    zone         VARCHAR(150),
    service_zone VARCHAR(50)
);

CREATE TABLE IF NOT EXISTS etl_file_log (
    file_name    VARCHAR(100) PRIMARY KEY,
    load_date    TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    record_count BIGINT NOT NULL
);

--CREATE TABLE IF NOT EXISTS
--public.etl_file_log_backup_20261213
--AS TABLE public.etl_file_log;

