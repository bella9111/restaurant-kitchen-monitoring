CREATE OR REPLACE VIEW station_queue_summary AS
SELECT
    COALESCE(kitchen_station, 'Unassigned') AS kitchen_station,
    COUNT(*) FILTER (WHERE current_status = 'in_preparation') AS active_queue_orders,
    COUNT(*) FILTER (WHERE current_status = 'completed') AS completed_orders,
    ROUND(AVG(prep_duration_minutes), 2) AS avg_prep_minutes,
    MAX(prep_duration_minutes) AS max_prep_minutes
FROM order_prep_summary
GROUP BY COALESCE(kitchen_station, 'Unassigned');

CREATE OR REPLACE VIEW service_alerts AS
SELECT
    order_id,
    menu_category,
    kitchen_station,
    prep_duration_minutes,
    ROUND(prep_duration_minutes - 15, 2) AS minutes_over_threshold
FROM order_prep_summary
WHERE prep_duration_minutes > 15;
