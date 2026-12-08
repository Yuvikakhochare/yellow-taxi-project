
-- 1. Invalid records, including dates outside 2025
CREATE OR REPLACE VIEW client_scope_invalid_trips AS
SELECT
    *,
    CASE
        WHEN tpep_pickup_datetime IS NULL THEN 'MISSING_PICKUP_DATETIME'
        WHEN YEAR(tpep_pickup_datetime) <> 2025 THEN 'PICKUP_OUTSIDE_2025'
        WHEN tpep_dropoff_datetime IS NULL THEN 'MISSING_DROPOFF_DATETIME'
        WHEN tpep_dropoff_datetime < tpep_pickup_datetime THEN 'INVALID_TRIP_DURATION'
        WHEN trip_distance IS NULL THEN 'MISSING_TRIP_DISTANCE'
        WHEN trip_distance < 0 THEN 'INVALID_TRIP_DISTANCE'
        ELSE 'INVALID_RECORD'
    END AS invalid_reason
FROM raw_trips
WHERE
    tpep_pickup_datetime IS NULL
    OR YEAR(tpep_pickup_datetime) <> 2025
    OR tpep_dropoff_datetime IS NULL
    OR tpep_dropoff_datetime < tpep_pickup_datetime
    OR trip_distance IS NULL
    OR trip_distance < 0;


-- 2. Valid 2025 trips with calculated duration
CREATE OR REPLACE VIEW client_scope_staging AS
SELECT
    *,
    DATE_DIFF(
        'second',
        tpep_pickup_datetime,
        tpep_dropoff_datetime
    ) / 60.0 AS trip_duration_minutes,
    STRFTIME(tpep_pickup_datetime, '%Y-%m') AS trip_month
FROM raw_trips
WHERE
    YEAR(tpep_pickup_datetime) = 2025
    AND tpep_dropoff_datetime IS NOT NULL
    AND tpep_dropoff_datetime >= tpep_pickup_datetime
    AND trip_distance IS NOT NULL
    AND trip_distance >= 0;


-- 3. Apply client scope rule
CREATE OR REPLACE VIEW client_scope_trips AS
SELECT
    *,
    CASE
        WHEN trip_distance < 3 OR trip_duration_minutes < 20
        THEN 'IN_SCOPE'
        ELSE 'OUT_OF_SCOPE'
    END AS scope_status,
    CASE
        WHEN trip_distance >= 3 AND trip_duration_minutes >= 20
        THEN 'LONG_TRIP_OUT_OF_SCOPE'
        ELSE NULL
    END AS scope_reason_code
FROM client_scope_staging;


-- 4. Accepted trips
CREATE OR REPLACE VIEW client_in_scope_trips AS
SELECT *
FROM client_scope_trips
WHERE scope_status = 'IN_SCOPE';


-- 5. Excluded long trips
CREATE OR REPLACE VIEW client_out_of_scope_trips AS
SELECT *
FROM client_scope_trips
WHERE scope_status = 'OUT_OF_SCOPE';


-- 6. Monthly run log
CREATE OR REPLACE VIEW client_scope_run_log AS
SELECT
    trip_month AS month,
    COUNT(*) AS source_rows,
    COUNT(*) FILTER (
        WHERE scope_status = 'IN_SCOPE'
    ) AS in_scope_rows,
    COUNT(*) FILTER (
        WHERE scope_status = 'OUT_OF_SCOPE'
    ) AS out_of_scope_rows,
    COUNT(*) FILTER (
        WHERE scope_reason_code = 'LONG_TRIP_OUT_OF_SCOPE'
    ) AS long_trip_out_of_scope_count,
    COUNT(*) -
    COUNT(*) FILTER (WHERE scope_status = 'IN_SCOPE') -
    COUNT(*) FILTER (WHERE scope_status = 'OUT_OF_SCOPE')
        AS reconciliation_difference
FROM client_scope_trips
GROUP BY trip_month;


-- 7. Overall summary
CREATE OR REPLACE VIEW client_scope_summary AS
SELECT
    (SELECT COUNT(*) FROM raw_trips) AS total_raw_rows,
    (SELECT COUNT(*) FROM client_scope_invalid_trips) AS invalid_rows,
    (SELECT COUNT(*) FROM client_in_scope_trips) AS in_scope_rows,
    (SELECT COUNT(*) FROM client_out_of_scope_trips) AS out_of_scope_rows,
    (SELECT COUNT(*) FROM client_scope_invalid_trips)
      + (SELECT COUNT(*) FROM client_in_scope_trips)
      + (SELECT COUNT(*) FROM client_out_of_scope_trips)
      AS reconciled_rows;


-- 8. Invalid record reasons
CREATE OR REPLACE VIEW client_scope_reason_summary AS
SELECT
    invalid_reason AS reason_code,
    COUNT(*) AS excluded_records
FROM client_scope_invalid_trips
GROUP BY invalid_reason;
