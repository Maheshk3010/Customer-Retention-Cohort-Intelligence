-- One row per customer per ACTIVE month: net revenue (purchases minus cancellations) > 0
DROP VIEW IF EXISTS customer_months;
CREATE VIEW customer_months AS
WITH monthly AS (
    SELECT customer_id, month, ROUND(SUM(line_revenue), 2) AS net_revenue  -- round away float noise
    FROM transactions
    GROUP BY customer_id, month
),
active AS (
    SELECT * FROM monthly WHERE net_revenue > 0
),
first_month AS (
    SELECT customer_id, MIN(month) AS cohort FROM active GROUP BY customer_id
)
SELECT a.customer_id,
       a.month,
       a.net_revenue,
       f.cohort,
       (CAST(substr(a.month, 1, 4) AS INTEGER) - CAST(substr(f.cohort, 1, 4) AS INTEGER)) * 12
     + (CAST(substr(a.month, 6, 2) AS INTEGER) - CAST(substr(f.cohort, 6, 2) AS INTEGER)) AS month_index
FROM active a
JOIN first_month f USING (customer_id);
