-- Check A: payments recorded before their order (impossible), per day
SELECT o.order_ts::date AS day,
       COUNT(*) AS payments_before_order
FROM payments p
JOIN orders o ON o.order_id = p.order_id
WHERE p.paid_ts < o.order_ts
GROUP BY 1
ORDER BY 1;

-- Check B: orders with more than one payment, per day
SELECT o.order_ts::date AS day,
       COUNT(*) AS orders_with_duplicate_payments
FROM (SELECT order_id FROM payments GROUP BY order_id HAVING COUNT(*) > 1) d
JOIN orders o ON o.order_id = d.order_id
GROUP BY 1
ORDER BY 1;

-- Check C: how wrong are the timestamps inside the window (15 to 21 March 2026)?
SELECT (p.paid_ts < o.order_ts) AS before_order,
       COUNT(*) AS payments,
       ROUND(AVG(EXTRACT(EPOCH FROM (p.paid_ts - o.order_ts)) / 3600)::numeric, 2) AS avg_hours_after_order
FROM payments p
JOIN orders o ON o.order_id = p.order_id
WHERE o.order_ts >= '2026-03-15' AND o.order_ts < '2026-03-22'
GROUP BY 1;

-- Check D: business impact, extra payment rows and the revenue counted twice
SELECT COUNT(*) AS extra_payment_rows,
       ROUND(SUM(amount), 0) AS extra_revenue
FROM (
    SELECT amount,
           ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY payment_id) AS rn
    FROM payments
) t
WHERE rn > 1;

-- Findings (from my results):
-- Window: 2026-03-15 to 2026-03-21, the same 7 days in both checks.
-- Timestamps: 12,277 payments about 5.42 hours before their order (consistent with a UTC vs IST mix-up).
-- Duplicates: 2,819 extra payment rows, about 786,875 in revenue counted twice.