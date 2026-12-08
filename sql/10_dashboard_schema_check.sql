
-- FleetSense Week 4: Dashboard Schema Inspection

-- 1. List all tables
SELECT
    table_name
FROM information_schema.tables
WHERE table_schema = 'main'
ORDER BY table_name;

-- 2. List all columns and their data types
SELECT
    table_name,
    column_name,
    data_type
FROM information_schema.columns
WHERE table_schema = 'main'
ORDER BY table_name, ordinal_position;
