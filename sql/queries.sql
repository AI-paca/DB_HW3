-- Q1
SELECT id, warehouse_id, event_type, event_time
FROM tracking_events
WHERE parcel_id = ?
ORDER BY id;

-- Q3
SELECT id, warehouse_id, event_type, event_time
FROM tracking_events
WHERE parcel_id = ?
ORDER BY event_time DESC, id DESC
LIMIT 10;

-- Q6
WITH ranked_events AS (
    SELECT warehouse_id, id, parcel_id, event_time,
           ROW_NUMBER() OVER (
               PARTITION BY warehouse_id
               ORDER BY event_time DESC, id DESC
           ) AS event_rank
    FROM tracking_events
)
SELECT warehouse_id, id, parcel_id, event_time
FROM ranked_events
WHERE event_rank <= 3
ORDER BY warehouse_id, event_rank;
