WITH rates AS (
    SELECT o.customer_id,
           100.0 * COUNT(r.refund_id) / COUNT(*) AS rr
    FROM orders o
    LEFT JOIN refunds r ON r.order_id = o.order_id
    WHERE o.status = 'delivered'
    GROUP BY o.customer_id
    HAVING COUNT(*) >= 10
)
SELECT COUNT(*) AS suspects,
       array_agg(customer_id ORDER BY customer_id) AS ids
FROM rates
WHERE rr > 40;