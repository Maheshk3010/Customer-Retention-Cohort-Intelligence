-- Cohort retention in long format: cohort, month index, active customers, retention %
WITH sizes AS (
    SELECT cohort, COUNT(*) AS cohort_size
    FROM customer_months
    WHERE month_index = 0
    GROUP BY cohort
)
SELECT cm.cohort,
       cm.month_index,
       COUNT(DISTINCT cm.customer_id)                               AS active_customers,
       s.cohort_size,
       ROUND(1.0 * COUNT(DISTINCT cm.customer_id) / s.cohort_size, 4) AS retention_pct
FROM customer_months cm
JOIN sizes s USING (cohort)
GROUP BY cm.cohort, cm.month_index
ORDER BY cm.cohort, cm.month_index;
