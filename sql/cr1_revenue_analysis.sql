
SELECT
    COUNT(*) AS total_trips,

    SUM(
        COALESCE(fare_amount, 0)
        + COALESCE(tip_amount, 0)
    ) AS revenue_excluding_surcharges,

    SUM(
        COALESCE(fare_amount, 0)
        + COALESCE(tip_amount, 0)
        + COALESCE(tolls_amount, 0)
        + COALESCE(extra, 0)
        + COALESCE(mta_tax, 0)
        + COALESCE(improvement_surcharge, 0)
        + COALESCE(congestion_surcharge, 0)
        + COALESCE(Airport_fee, 0)
        + COALESCE(cbd_congestion_fee, 0)
    ) AS revenue_including_surcharges,

    SUM(
        COALESCE(tolls_amount, 0)
        + COALESCE(extra, 0)
        + COALESCE(mta_tax, 0)
        + COALESCE(improvement_surcharge, 0)
        + COALESCE(congestion_surcharge, 0)
        + COALESCE(Airport_fee, 0)
        + COALESCE(cbd_congestion_fee, 0)
    ) AS surcharge_difference

FROM client_in_scope_trips
WHERE tpep_pickup_datetime >= TIMESTAMP '2025-01-01 00:00:00'
  AND tpep_pickup_datetime < TIMESTAMP '2026-01-01 00:00:00';
