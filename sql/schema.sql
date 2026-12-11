SELECT c.customer_id,
       c.signup_date,
       c.channel,
       c.city_id,
       COUNT(*) AS total_orders,
       COUNT(*) FILTER (WHERE pr.code = 'RAIN10') AS rain10_orders,
       ROUND(100.0 * COUNT(*) FILTER (WHERE pr.code = 'RAIN10') / COUNT(*), 0) AS pct_with_rain10,
       COUNT(DISTINCT o.rider_id) AS different_riders
FROM customers c
JOIN orders o ON o.customer_id = c.customer_id
LEFT JOIN promotions pr ON pr.promo_id = o.promo_id
GROUP BY c.customer_id, c.signup_date, c.channel, c.city_id
HAVING COUNT(*) FILTER (WHERE pr.code = 'RAIN10') > 15
ORDER BY rain10_orders DESC;