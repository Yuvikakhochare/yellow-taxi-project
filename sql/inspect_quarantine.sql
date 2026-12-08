-- FleetSense Phase 1
-- Verify excluded trips and quarantine reasons

-- 1. Total client out-of-scope trips
SELECT
    COUNT(*) AS total_out_of_scope_trips
FROM client_out_of_scope_trips;

-- 2. Out-of-scope trips grouped by reason
SELECT
    scope_reason_code,
    COUNT(*) AS trip_count
FROM client_out_of_scope_trips
GROUP BY scope_reason_code
ORDER BY trip_count DESC;

-- 3. Client scope exclusion summary
SELECT *
FROM client_scope_reason_summary
ORDER BY excluded_records DESC;

-- 4. Quarantined records grouped by validation reason
SELECT
    reason_code,
    COUNT(*) AS quarantined_count
FROM quarantined_trips
GROUP BY reason_code
ORDER BY quarantined_count DESC;

-- 5. Client scope run reconciliation
SELECT
    month,
    source_rows,
    in_scope_rows,
    out_of_scope_rows,
    long_trip_out_of_scope_count,
    reconciliation_difference
FROM client_scope_run_log
ORDER BY month;