SELECT COUNT(*) AS members,
       array_agg(customer_id ORDER BY customer_id) AS ids
FROM (
    SELECT customer_id
    FROM orders
    WHERE promo_id = (SELECT promo_id FROM promotions WHERE code = 'RAIN10')
    GROUP BY customer_id
    HAVING COUNT(*) > 15
) t;

-- Findings: 45 accounts (IDs 60001-60045) created 22-30 Sep 2025, all 'referral', all Chennai,
-- 100% of their orders use RAIN10, 3 riders each.
-- Clear gap in usage counts (10-17 uses: nobody), then a separate cluster at 18-36.