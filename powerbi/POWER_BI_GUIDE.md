# Power BI dashboard — build guide (not yet built)

There is no `.pbix` in this repository yet. These are the tables and measures for building it from `output/`.

## Tables
- `customer_months` ← `output/customer_months.csv` (customer_id, month, net_revenue, cohort, month_index, country)
- `monthly_activity` ← `output/monthly_activity.csv` (new vs returning customers per month)
- `customers_rfm` ← `output/customers_rfm.csv`
- `cohort_sizes` ← `output/cohort_sizes.csv`
- Relationships: `customer_months[customer_id]` → `customers_rfm[customer_id]` (many-to-one); `customer_months[cohort]` → `cohort_sizes[cohort]`

## DAX measures
```DAX
Active Customers = DISTINCTCOUNT ( customer_months[customer_id] )
Cohort Size = SUM ( cohort_sizes[new_customers] )
Retention % = DIVIDE ( [Active Customers], [Cohort Size] )
Net Revenue = SUM ( customer_months[net_revenue] )
Customers = COUNTROWS ( customers_rfm )
Segment Revenue = SUM ( customers_rfm[monetary_net_gbp] )
Revenue Share = DIVIDE ( [Segment Revenue], CALCULATE ( [Segment Revenue], ALL ( customers_rfm[segment] ) ) )
Customer Share = DIVIDE ( [Customers], CALCULATE ( [Customers], ALL ( customers_rfm[segment] ) ) )
```

## Pages
1. **Cohort retention**: matrix visual with rows = `cohort`, columns = `month_index`, values = `Retention %`, and conditional formatting as a colour scale.
2. **Retention curve**: line chart of `Retention %` by `month_index`, filtered to `cohort` ≠ "2009-12".
3. **Seasonality**: stacked column of `monthly_activity[new_customers]` and `[returning_customers]` by month.
4. **RFM**: clustered bar of `Customer Share` and `Revenue Share` by `segment`; a table of At risk / Cannot lose them customers sorted by `monetary_net_gbp`.

**Validation:** the cohort matrix must match the Cohort_Retention sheet in `output/Customer_Retention_Analysis.xlsx` (for example Jan 2010 cohort = 369 customers, M1 = 20.9%).
