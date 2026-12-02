
-- Calculate trip duration and apply client scope rule

CREATE OR REPLACE TABLE client_scope_staging AS
SELECT
    *,
    date_diff(
        'second',
        tpep_pickup_datetime,
        tpep_dropoff_datetime
    ) / 60.0 AS trip_duration_minutes
FROM raw_trips;


-- Accepted trips

CREATE OR REPLACE TABLE client_in_scope_trips AS
SELECT *
FROM client_scope_staging
WHERE trip_distance < 3
   OR trip_duration_minutes < 20;


-- Excluded trips

CREATE OR REPLACE TABLE client_out_of_scope_trips AS
SELECT
    *,
    'LONG_TRIP_OUT_OF_SCOPE' AS exclusion_reason
FROM client_scope_staging
WHERE trip_distance >= 3
  AND trip_duration_minutes >= 20;


-- Scope validation summary

SELECT
    COUNT(*) AS total_source_trips,
    COUNT(*) FILTER (
        WHERE trip_distance < 3
           OR trip_duration_minutes < 20
    ) AS in_scope_count,
    COUNT(*) FILTER (
        WHERE trip_distance >= 3
          AND trip_duration_minutes >= 20
    ) AS out_of_scope_count
FROM client_scope_staging;
