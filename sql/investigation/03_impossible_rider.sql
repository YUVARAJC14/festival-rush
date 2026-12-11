SELECT r.rider_id,
       r.city_id AS rider_city,
       COUNT(*) AS orders_total,
       COUNT(*) FILTER (WHERE s.city_id <> r.city_id) AS out_of_city_orders
FROM orders o
JOIN riders r ON r.rider_id = o.rider_id
JOIN stores s ON s.store_id = o.store_id
GROUP BY r.rider_id, r.city_id
HAVING COUNT(*) FILTER (WHERE s.city_id <> r.city_id) > 0
ORDER BY out_of_city_orders DESC
LIMIT 20;

SELECT (s.city_id <> r.city_id) AS out_of_city,
       COUNT(*) AS orders,
       MIN(o.delivery_minutes) AS fastest,
       ROUND(AVG(o.delivery_minutes), 1) AS avg_minutes,
       MAX(o.delivery_minutes) AS slowest
FROM orders o
JOIN riders r ON r.rider_id = o.rider_id
JOIN stores s ON s.store_id = o.store_id
WHERE o.rider_id = 220
  AND o.delivery_minutes IS NOT NULL
GROUP BY (s.city_id <> r.city_id);