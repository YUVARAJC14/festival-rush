SELECT o.customer_id,
       COUNT(*) AS delivered_orders,
       COUNT(r.refund_id) AS refunds,
       ROUND(100.0 * COUNT(r.refund_id) / COUNT(*), 1) AS refund_rate
FROM orders o
LEFT JOIN refunds r ON r.order_id = o.order_id
WHERE o.status = 'delivered'
GROUP BY o.customer_id
HAVING COUNT(*) >= 10
ORDER BY refund_rate DESC
LIMIT 60;

WITH rates AS (
    SELECT o.customer_id,
           100.0 * COUNT(r.refund_id) / COUNT(*) AS rr
    FROM orders o
    LEFT JOIN refunds r ON r.order_id = o.order_id
    WHERE o.status = 'delivered'
    GROUP BY o.customer_id
    HAVING COUNT(*) >= 10
),
labeled AS (
    SELECT customer_id,
           CASE WHEN rr > 40 THEN 'suspect' ELSE 'normal' END AS grp
    FROM rates
)
SELECT l.grp,
       r.reason,
       COUNT(*) AS refunds,
       ROUND(AVG(r.amount / p.amount), 2) AS avg_share_of_payment
FROM labeled l
JOIN orders o ON o.customer_id = l.customer_id
JOIN refunds r ON r.order_id = o.order_id
JOIN payments p ON p.order_id = o.order_id
GROUP BY l.grp, r.reason
ORDER BY l.grp, refunds DESC;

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