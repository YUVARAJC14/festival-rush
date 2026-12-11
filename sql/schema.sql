SELECT (o.order_ts::date BETWEEN '2025-10-14' AND '2025-10-20') AS diwali_week,
       ROUND(100.0 * SUM(CASE WHEN c.name = 'Festival Specials' THEN oi.quantity ELSE 0 END)
             / SUM(oi.quantity), 1) AS festival_specials_pct
FROM orders o
JOIN order_items oi ON oi.order_id = o.order_id
JOIN products p ON p.product_id = oi.product_id
JOIN categories c ON c.category_id = p.category_id
WHERE o.order_ts >= '2025-10-01' AND o.order_ts < '2025-11-01'
GROUP BY 1;