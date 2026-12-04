-- Year-over-year retention: customers active in year 1 who were also active in year 2
WITH y1 AS (SELECT DISTINCT customer_id FROM customer_months WHERE month BETWEEN '2009-12' AND '2010-11'),
     y2 AS (SELECT DISTINCT customer_id FROM customer_months WHERE month BETWEEN '2010-12' AND '2011-11')
SELECT (SELECT COUNT(*) FROM y1)                                        AS year1_customers,
       (SELECT COUNT(*) FROM y2)                                        AS year2_customers,
       (SELECT COUNT(*) FROM y1 WHERE customer_id IN y2)                AS retained_customers,
       ROUND(1.0 * (SELECT COUNT(*) FROM y1 WHERE customer_id IN y2)
                 / (SELECT COUNT(*) FROM y1), 4)                        AS yoy_retention;
