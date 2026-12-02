
-- 1. Keep trips that satisfy the client rule

CREATE OR REPLACE TABLE client_in_scope_trips AS
SELECT *,
       'IN_SCOPE' AS scope_status
FROM fact_trips
WHERE trip_distance < 3
   OR trip_duration_minutes < 20;


-- 2. Separate excluded trips

CREATE OR REPLACE TABLE client_out_of_scope_trips AS
SELECT *,
       'LONG_TRIP_OUT_OF_SCOPE' AS exclusion_reason
FROM fact_trips
WHERE trip_distance >= 3
  AND trip_duration_minutes >= 20;


-- 3. Validation counts

SELECT
    COUNT(*) AS total_source_trips,
    COUNT(*) FILTER (
        WHERE trip_distance < 3
           OR trip_duration_minutes < 20
    ) AS in_scope_trips,
    COUNT(*) FILTER (
        WHERE trip_distance >= 3
          AND trip_duration_minutes >= 20
    ) AS out_of_scope_trips
FROM fact_trips;


-- 4. Exclusion reason summary

SELECT
    'LONG_TRIP_OUT_OF_SCOPE' AS exclusion_reason,
    COUNT(*) AS excluded_count
FROM client_out_of_scope_trips;
