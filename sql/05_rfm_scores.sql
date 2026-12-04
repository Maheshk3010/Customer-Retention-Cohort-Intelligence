-- RFM per customer. Snapshot date: 2011-12-01.
-- Frequency = distinct purchase DAYS (wholesale customers often split one order into
-- several invoices on the same day). Monetary = net revenue over all months, including
-- months where cancellations of earlier orders made the month negative.
-- Score 1-5 = 1 + floor(5 * customers_strictly_below / n): equal values get equal scores,
-- and the lowest value always scores 1.
-- (NTILE is not used: it splits customers with the same value into different scores.)
WITH buyers AS (SELECT DISTINCT customer_id FROM customer_months),
base AS (
    SELECT t.customer_id,
           CAST(julianday('2011-12-01') - julianday(MAX(date(t.invoice_date))) AS INTEGER) AS recency_days,
           COUNT(DISTINCT date(t.invoice_date))                                          AS frequency_purchase_days
    FROM transactions t
    JOIN buyers b USING (customer_id)
    WHERE t.is_cancellation = 0
    GROUP BY t.customer_id
),
money AS (
    SELECT t.customer_id, ROUND(SUM(t.line_revenue), 2) AS monetary_net_gbp
    FROM transactions t
    JOIN buyers b USING (customer_id)
    GROUP BY t.customer_id
),
rfm AS (
    SELECT b.customer_id, b.recency_days, b.frequency_purchase_days, m.monetary_net_gbp,
           RANK() OVER (ORDER BY b.recency_days DESC) - 1  AS r_below,  -- more days = worse
           RANK() OVER (ORDER BY b.frequency_purchase_days) - 1 AS f_below,
           RANK() OVER (ORDER BY m.monetary_net_gbp) - 1   AS m_below,
           COUNT(*) OVER ()                              AS n
    FROM base b JOIN money m USING (customer_id)
)
SELECT customer_id, recency_days, frequency_purchase_days, monetary_net_gbp,
       1 + (5 * r_below) / n AS r_score,
       1 + (5 * f_below) / n AS f_score,
       1 + (5 * m_below) / n AS m_score
FROM rfm
ORDER BY customer_id;
