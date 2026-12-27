-- Roll rates: where does an account in each bucket sit one month later?
WITH bucketed AS (
  SELECT client_id, month_no,
         CASE WHEN months_late = 0  THEN 'On time'
              WHEN months_late <= 2 THEN '1-2 months'
              WHEN months_late = 3  THEN '3 months'
              ELSE '4+ months' END AS bucket
  FROM monthly
),
moves AS (
  SELECT month_no, bucket AS from_bucket,
         LEAD(bucket) OVER (PARTITION BY client_id ORDER BY month_no) AS to_bucket
  FROM bucketed
)
SELECT month_no, from_bucket, to_bucket, COUNT(*) AS accounts
FROM moves
WHERE to_bucket IS NOT NULL
GROUP BY month_no, from_bucket, to_bucket;
