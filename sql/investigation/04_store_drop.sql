-- Query 1: month-over-month change per store (LAG), biggest drops first
WITH monthly AS (
    SELECT store_id,
           date_trunc('month', order_ts)::date AS month,
           COUNT(*) AS orders
    FROM orders
    GROUP BY 1, 2
),
changes AS (
    SELECT store_id, month, orders,
           LAG(orders) OVER (PARTITION BY store_id ORDER BY month) AS prev_orders
    FROM monthly
)
SELECT store_id, month, prev_orders, orders,
       ROUND(100.0 * (orders - prev_orders) / prev_orders, 1) AS pct_change
FROM changes
WHERE prev_orders IS NOT NULL
ORDER BY pct_change ASC
LIMIT 15;

-- Query 2: store 16 vs the other stores in its city, side by side
SELECT date_trunc('month', order_ts)::date AS month,
       COUNT(*) FILTER (WHERE store_id = 14) AS store_14,
       COUNT(*) FILTER (WHERE store_id = 15) AS store_15,
       COUNT(*) FILTER (WHERE store_id = 16) AS store_16,
       COUNT(*) FILTER (WHERE store_id = 17) AS store_17
FROM orders
WHERE store_id IN (14, 15, 16, 17)
  AND order_ts >= '2025-12-01' AND order_ts < '2026-04-01'
GROUP BY 1
ORDER BY 1;

-- Query 3: store 16 week by week, with average delivery time
SELECT date_trunc('week', order_ts)::date AS week,
       COUNT(*) AS orders,
       ROUND(AVG(delivery_minutes), 1) AS avg_delivery_minutes
FROM orders
WHERE store_id = 16
  AND order_ts >= '2026-01-01' AND order_ts < '2026-04-01'
GROUP BY 1
ORDER BY 1;

-- Query 4: store 16 day by day around the drop
SELECT order_ts::date AS day,
       COUNT(*) AS orders
FROM orders
WHERE store_id = 16
  AND order_ts >= '2026-01-24' AND order_ts < '2026-02-08'
GROUP BY 1
ORDER BY 1;

-- Findings (from my results):
-- Store 16 fell about 71% in February 2026 while the other stores in its city held up.
-- Orders collapse from 2026-02-03 and stay low; average delivery time rises from ~30 to ~43 minutes.
-- Points to an operational problem at the store, not a drop in demand.