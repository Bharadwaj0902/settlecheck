-- Collapse to one row per reference BEFORE comparing the two sides.
-- This avoids multiplying rows when the same ID repeats in both exports.
WITH balances AS (
    SELECT reference,
           COUNT(CASE WHEN source = 'orders' THEN 1 END) AS orders,
           COUNT(CASE WHEN source = 'settlements' THEN 1 END) AS settlements,
           SUM(CASE WHEN source = 'orders' THEN amount END) AS expected,
           SUM(CASE WHEN source = 'settlements' THEN amount END) AS received
    FROM entries
    GROUP BY reference
)
SELECT *, COALESCE(received, 0) - COALESCE(expected, 0) AS delta,
       CASE WHEN orders > 1 OR settlements > 1 THEN 'Duplicate'
            WHEN orders = 0 THEN 'No order'
            WHEN settlements = 0 THEN 'Unsettled'
            WHEN expected != received THEN 'Mismatch'
            ELSE 'Matched' END AS status
FROM balances
ORDER BY (status = 'Matched'), reference;
