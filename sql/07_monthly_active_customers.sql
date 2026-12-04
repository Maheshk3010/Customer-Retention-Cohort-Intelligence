-- Active customers per calendar month, split into new (first active month) and returning
SELECT month,
       SUM(month_index = 0)          AS new_customers,
       SUM(month_index > 0)          AS returning_customers,
       COUNT(*)                      AS active_customers,
       ROUND(SUM(net_revenue), 2)    AS net_revenue_gbp
FROM customer_months
GROUP BY month
ORDER BY month;
