CREATE TABLE IF NOT EXISTS kitchen_order_events (
    event_id          VARCHAR(100) PRIMARY KEY,
    order_id          VARCHAR(100) NOT NULL,
    event_type        VARCHAR(50)  NOT NULL,
    event_time        TIMESTAMP    NOT NULL,
    restaurant_id     VARCHAR(100),
    restaurant_name   VARCHAR(255),
    menu_category     VARCHAR(100),
    kitchen_station   VARCHAR(100),
    prep_started_at   TIMESTAMP,
    prep_completed_at TIMESTAMP,
    created_at        TIMESTAMP    DEFAULT CURRENT_TIMESTAMP,
    updated_at        TIMESTAMP    DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT chk_event_id_not_empty
        CHECK (BTRIM(event_id) <> ''),
    CONSTRAINT chk_order_id_not_empty
        CHECK (BTRIM(order_id) <> ''),
    CONSTRAINT chk_event_type_valid
        CHECK (event_type IN ('order_created', 'prep_started', 'prep_completed')),
    CONSTRAINT chk_prep_timeline_valid
        CHECK (
            prep_started_at IS NULL
            OR prep_completed_at IS NULL
            OR prep_completed_at >= prep_started_at
        )
);

CREATE INDEX IF NOT EXISTS idx_kitchen_events_order_id
    ON kitchen_order_events (order_id);

CREATE INDEX IF NOT EXISTS idx_kitchen_events_station_time
    ON kitchen_order_events (kitchen_station, event_time);

CREATE INDEX IF NOT EXISTS idx_kitchen_events_category_time
    ON kitchen_order_events (menu_category, event_time);

CREATE INDEX IF NOT EXISTS idx_kitchen_events_event_type
    ON kitchen_order_events (event_type);

CREATE OR REPLACE FUNCTION set_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_kitchen_events_updated_at ON kitchen_order_events;

CREATE TRIGGER trg_kitchen_events_updated_at
BEFORE UPDATE ON kitchen_order_events
FOR EACH ROW
EXECUTE FUNCTION set_updated_at();

CREATE OR REPLACE VIEW order_prep_summary AS
WITH order_times AS (
    SELECT
        order_id,
        MAX(restaurant_id)   AS restaurant_id,
        MAX(restaurant_name) AS restaurant_name,
        MAX(menu_category)   AS menu_category,
        MAX(kitchen_station) AS kitchen_station,
        MIN(event_time) FILTER (WHERE event_type = 'order_created') AS order_created_at,
        MIN(COALESCE(prep_started_at, event_time))
            FILTER (WHERE event_type = 'prep_started' OR prep_started_at IS NOT NULL) AS prep_started_at,
        MAX(COALESCE(prep_completed_at, event_time))
            FILTER (WHERE event_type = 'prep_completed' OR prep_completed_at IS NOT NULL) AS prep_completed_at
    FROM kitchen_order_events
    GROUP BY order_id
)
SELECT
    order_id,
    restaurant_id,
    restaurant_name,
    menu_category,
    kitchen_station,
    order_created_at,
    prep_started_at,
    prep_completed_at,
    CASE
        WHEN prep_started_at IS NOT NULL AND prep_completed_at IS NOT NULL THEN
            ROUND(
                (EXTRACT(EPOCH FROM (prep_completed_at - prep_started_at)) / 60.0)::numeric,
                2
            )
        ELSE NULL
    END AS prep_duration_minutes,
    CASE
        WHEN prep_completed_at IS NOT NULL THEN 'completed'
        WHEN prep_started_at IS NOT NULL   THEN 'in_preparation'
        ELSE 'pending'
    END AS current_status
FROM order_times;

CREATE OR REPLACE VIEW category_prep_performance AS
SELECT
    COALESCE(menu_category, 'Unknown')    AS menu_category,
    COALESCE(kitchen_station, 'Unassigned') AS kitchen_station,
    COUNT(DISTINCT order_id)              AS total_orders,
    COUNT(*) FILTER (WHERE current_status = 'in_preparation') AS active_queue_orders,
    COUNT(*) FILTER (WHERE current_status = 'completed')      AS completed_orders,
    ROUND(AVG(prep_duration_minutes)::numeric, 2)             AS avg_prep_minutes,
    MAX(prep_duration_minutes)                                AS max_prep_minutes
FROM order_prep_summary
GROUP BY COALESCE(menu_category, 'Unknown'), COALESCE(kitchen_station, 'Unassigned');

/*
-- Reference UPSERT pattern (for updating existing event_id when new/non-null details arrive):
INSERT INTO kitchen_order_events (
    event_id, order_id, event_type, event_time,
    restaurant_id, restaurant_name, menu_category,
    kitchen_station, prep_started_at, prep_completed_at
) VALUES (
    $1, $2, $3, $4,
    $5, $6, $7,
    $8, $9, $10
)
ON CONFLICT (event_id) DO UPDATE SET
    restaurant_id     = COALESCE(EXCLUDED.restaurant_id, kitchen_order_events.restaurant_id),
    restaurant_name   = COALESCE(EXCLUDED.restaurant_name, kitchen_order_events.restaurant_name),
    menu_category     = COALESCE(EXCLUDED.menu_category, kitchen_order_events.menu_category),
    kitchen_station   = COALESCE(EXCLUDED.kitchen_station, kitchen_order_events.kitchen_station),
    prep_started_at   = COALESCE(EXCLUDED.prep_started_at, kitchen_order_events.prep_started_at),
    prep_completed_at = COALESCE(EXCLUDED.prep_completed_at, kitchen_order_events.prep_completed_at);
*/