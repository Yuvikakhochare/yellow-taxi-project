-- FleetSense Phase 1
-- Client Scope Validation Checks

-- 1. Check client-approved table structure
DESCRIBE client_in_scope_trips;

-- 2. Count accepted trips
SELECT
    COUNT(*) AS total_in_scope_trips
FROM client_in_scope_trips;

-- 3. Verify accepted trips follow client scope rule
SELECT
    COUNT(*) AS invalid_in_scope_trips
FROM client_in_scope_trips
WHERE NOT (
    trip_distance < 3
    OR duration_minutes < 20
);

-- 4. Check sample accepted records
SELECT *
FROM client_in_scope_trips
LIMIT 5;

-- 5. Check scope reason codes
SELECT
    scope_reason_code,
    COUNT(*) AS trip_count
FROM client_in_scope_trips
GROUP BY scope_reason_code
ORDER BY trip_count DESC;