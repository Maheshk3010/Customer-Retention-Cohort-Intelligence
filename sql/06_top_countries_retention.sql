-- Year-over-year retention by country (countries with at least 50 year-1 customers)
WITH y1 AS (
    SELECT DISTINCT cm.customer_id, t.country
    FROM customer_months cm
    JOIN (SELECT customer_id, country FROM transactions GROUP BY customer_id) t USING (customer_id)
    WHERE cm.month BETWEEN '2009-12' AND '2010-11'
),
y2 AS (SELECT DISTINCT customer_id FROM customer_months WHERE month BETWEEN '2010-12' AND '2011-11')
SELECT country,
       COUNT(*)                                              AS year1_customers,
       SUM(customer_id IN (SELECT customer_id FROM y2))      AS retained,
       ROUND(1.0 * SUM(customer_id IN (SELECT customer_id FROM y2)) / COUNT(*), 4) AS yoy_retention
FROM y1
GROUP BY country
HAVING COUNT(*) >= 50
ORDER BY year1_customers DESC;
