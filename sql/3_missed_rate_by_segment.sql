-- Missed-payment rate next month, by current lateness and by credit limit.
SELECT 'months_late' AS segment_type,
       CASE WHEN m.months_late >= 4 THEN '4+' ELSE CAST(m.months_late AS TEXT) END AS segment,
       COUNT(*) AS clients, AVG(c.missed_next_month) AS missed_rate
FROM clients c JOIN monthly m ON m.client_id = c.client_id AND m.month_no = 6
GROUP BY 2
UNION ALL
SELECT 'credit_limit',
       CASE WHEN credit_limit < 50000  THEN '1: below 50k'
            WHEN credit_limit < 100000 THEN '2: 50k to 100k'
            WHEN credit_limit < 200000 THEN '3: 100k to 200k'
            WHEN credit_limit < 300000 THEN '4: 200k to 300k'
            ELSE '5: 300k and above' END,
       COUNT(*), AVG(missed_next_month)
FROM clients
GROUP BY 2
ORDER BY 1, 2;
