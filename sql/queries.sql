-- Q1
SELECT id, warehouse_id, event_type, event_time
FROM tracking_events
WHERE parcel_id = ?
ORDER BY id;

-- Q2
SELECT id, customer_id, status, weight_g
FROM parcels
WHERE status = 'delivered';

-- Q3
SELECT id, warehouse_id, event_type, event_time
FROM tracking_events
WHERE parcel_id = ?
ORDER BY event_time DESC, id DESC
LIMIT 10;

-- Q4
SELECT w.id, w.name, COUNT(*) AS events, COUNT(DISTINCT e.parcel_id) AS parcels
FROM warehouses AS w
JOIN tracking_events AS e ON e.warehouse_id = w.id
GROUP BY w.id, w.name
ORDER BY w.id;

-- Q5
SELECT id, parcel_id, warehouse_id, event_type, event_time
FROM tracking_events
WHERE event_type = ? AND event_time >= ? AND event_time < ?
ORDER BY id;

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
