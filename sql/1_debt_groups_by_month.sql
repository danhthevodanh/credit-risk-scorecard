-- Accounts and balance by debt group each month. NPL = groups 3 to 5.
-- Credit balances (the bank owes the client) count as zero exposure.
SELECT month_no, month,
       COUNT(*)                                                   AS accounts,
       SUM(MAX(balance, 0))                                       AS balance,
       1.0 * SUM(CASE WHEN months_late >= 1 THEN 1 ELSE 0 END)
           / COUNT(*)                                             AS late_account_ratio,
       1.0 * SUM(CASE WHEN debt_group >= 2 THEN MAX(balance, 0) ELSE 0 END)
           / SUM(MAX(balance, 0))                                 AS group2plus_ratio,
       1.0 * SUM(CASE WHEN debt_group >= 3 THEN MAX(balance, 0) ELSE 0 END)
           / SUM(MAX(balance, 0))                                 AS npl_ratio
FROM monthly
GROUP BY month_no, month
ORDER BY month_no;
