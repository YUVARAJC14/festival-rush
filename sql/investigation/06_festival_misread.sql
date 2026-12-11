-- Query 1: did customers who used the Diwali promo order again after the festival?
-- Compares customers who ordered 10-21 Oct 2025 with and without DIWALI25.
SELECT CASE WHEN used_promo THEN 'used DIWALI25' ELSE 'no festival promo' END AS grp,
       COUNT(*) AS customers,
       COUNT(*) FILTER (WHERE came_back) AS came_back,
       ROUND(100.0 * COUNT(*) FILTER (WHERE came_back) / COUNT(*), 1) AS pct_came_back
FROM (
    SELECT o.customer_id,
           COALESCE(BOOL_OR(pr.code = 'DIWALI25'), false) AS used_promo,
           BOOL_OR(o.order_ts >= '2025-10-10' AND o.order_ts < '2025-10-22') AS in_window,
           BOOL_OR(o.order_ts >= '2025-10-22') AS came_back
    FROM orders o
    LEFT JOIN promotions pr ON pr.promo_id = o.promo_id
    GROUP BY o.customer_id
) t
WHERE in_window
GROUP BY 1
ORDER BY 1;

-- Query 2: daily orders around Diwali, total vs orders without the promo.
-- Shows whether the spike also happened without the discount, and what happened after.
SELECT o.order_ts::date AS day,
       COUNT(*) AS total_orders,
       COUNT(*) FILTER (WHERE pr.code IS DISTINCT FROM 'DIWALI25') AS orders_without_diwali_promo
FROM orders o
LEFT JOIN promotions pr ON pr.promo_id = o.promo_id
WHERE o.order_ts >= '2025-10-01' AND o.order_ts < '2025-11-10'
GROUP BY 1
ORDER BY 1;

-- Findings (from my results):
-- 1. DIWALI25 users came back 34.6% vs 97.5% for non-promo customers (65% never returned).
-- 2. Orders without the promo also rose by roughly 60-100% in Diwali week, so the festival
--    drove the spike, not the discount.
-- 3. Daily orders after the festival (22-31 Oct) were about 24% below pre-festival levels.