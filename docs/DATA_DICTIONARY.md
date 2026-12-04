# Data dictionary

## Source: online_retail_II.csv (UCI Online Retail II)
| Column | Type | Description |
|---|---|---|
| Invoice | text | 6-digit invoice number. Starts with "C" for a cancellation |
| StockCode | text | 5-digit product code (some with a letter suffix). Non-product codes such as POST, M, D, C2 and BANK CHARGES are removed |
| Description | text | Product name |
| Quantity | integer | Units per line. Negative on cancellations |
| InvoiceDate | datetime | Date and time of the invoice |
| Price | decimal | Unit price in GBP |
| Customer ID | number | Customer identifier. Blank on 22.8% of lines |
| Country | text | Customer's country |

## Added in cleaning (data/processed/transactions.csv, not stored in git)
| Column | Description |
|---|---|
| is_cancellation | True when Invoice starts with "C" |
| month | YYYY-MM of InvoiceDate |
| customer_id | Customer ID as an integer |
| line_revenue | Quantity × Price (negative for cancellations) |

## Analysis outputs
| File | One row per | Key columns |
|---|---|---|
| customer_months.csv | customer × active month | net_revenue, cohort, month_index, country |
| cohort_retention_pct.csv | cohort | columns 0–23 = share of cohort active N months later |
| cohort_revenue.csv | cohort | columns 0–23 = net revenue N months later |
| retention_curve.csv | month index | customers_in_base, customers_active, retention_pct, revenue_per_active_customer |
| monthly_activity.csv | calendar month | new_customers, returning_customers, active_customers, net_revenue_gbp |
| cohort_season_test.csv | calendar window | active shares of Q4-2010 vs Jun–Aug-2010 cohorts, z, p_value |
| first_month_spend_test.csv | — | median first-month spend of returners vs non-returners, 95% CI |
| yoy_retention.csv | metric | year-1, year-2 and retained customers |
| repeat_purchase.csv | customer group | repeat_rate (purchase days), repeat_rate_if_counting_invoices, median_days_to_second_purchase |
| customers_rfm.csv | customer | recency_days, frequency_purchase_days, monetary_net_gbp, R, F, M, segment, lapsed_180d |
| rfm_segments.csv | segment | customers, revenue_gbp, customer_share, revenue_share |
| customers_without_active_month.csv | customer | the 30 customers left out, with the reason |
| cleaning_log.csv / excluded_stock_codes.csv | rule / code | what was removed and why |
| kpi_summary.json | — | every number quoted in the README |
