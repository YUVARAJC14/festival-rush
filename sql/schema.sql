SELECT date_trunc('month', o.order_ts)::date AS month,
       o.store_id,
       COUNT(*) AS orders
FROM orders o
WHERE o.store_id IN (
    SELECT store_id FROM stores
    WHERE city_id = (SELECT city_id FROM stores WHERE store_id = 16)
)
GROUP BY 1, 2
ORDER BY 1, 2;