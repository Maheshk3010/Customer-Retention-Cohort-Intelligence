# Method and definitions

## Active customer
A customer is active in a month when their net revenue that month is above zero: `sum(quantity × price)` over all lines, with cancellations (invoice starting "C", negative quantity) included, rounded to 2 decimals.

- Rounding removes floating-point remainders. Without it, 8 customer-months that net to exactly zero showed a tiny positive value (for example 5.7e-14) and counted as active. The SQL cross-check found this.
- 30 customers have no active month at all: their lines in the window are only cancellations (of orders placed before the data starts) or orders that were fully cancelled. They are listed in `output/customers_without_active_month.csv` (net −£1,406.13) and left out of cohorts and RFM.

## Purchase day
A calendar day with at least one purchase invoice (cancellations not counted). Repeat purchase and RFM frequency use purchase days, not invoices. In this data, for 7.4% of customers with two or more invoices, the second invoice came on the **same day** as the first, because wholesale customers often split one order into several invoices. Counting invoices would overstate repeat buying (71.8% vs 70.8%) and shorten the time to a second purchase (56 vs 64 days).

## Cohort
The month of a customer's first active month. Month index = months between the active month and the cohort month. Retention (cohort, k) = active customers in month k ÷ customers in the cohort.

The average retention curve is weighted by cohort size and leaves out the Dec 2009 group. The data starts on 1 Dec 2009, so that group holds every customer who already existed, not only new ones. The README chart only shows month indexes where at least 5 cohorts can be observed.

**Left-censoring:** for the same reason, a customer who last bought in, say, November 2009 and returned in February 2010 appears as "new" in February 2010. Early-2010 cohorts therefore contain some existing customers. Comparisons of new-customer counts use Sep–Nov (by then customers have had 9 months to appear).

## Seasonality test (Q4 cohorts)
Month-3 retention of Sep–Dec 2010 cohorts (11%) looked much lower than that of early-2011 cohorts (20%). But month 3 of a Q4 cohort falls in Jan–Mar, the quietest months for everyone. To compare fairly, both groups are measured over the **same calendar months**: Sep–Dec 2010 cohorts against Jun–Aug 2010 cohorts, active in Jan–Mar 2011, Apr–Jun 2011 and Sep–Nov 2011. A two-proportion z-test (two-sided) is used. No window shows a significant difference at the 5% level (`output/cohort_season_test.csv`).

## First-month spend test
For new customers from cohorts Jan–Nov 2010 (each can be followed for 12 months), net revenue in the first month is compared between customers who were active again within 12 months and those who were not. The 95% confidence interval of the difference in medians comes from 2,000 bootstrap resamples (seed 42) (`output/first_month_spend_test.csv`). This shows an association, not a cause: a bigger first order does not by itself make a customer return.

## Year-over-year retention
Year 1 = Dec 2009 – Nov 2010, Year 2 = Dec 2010 – Nov 2011. YoY retention = customers active in both years ÷ customers active in year 1.

## Lapsed
A customer is lapsed when they have made no purchase in the 180 days before 1 Dec 2011.

## RFM
Snapshot date: 1 Dec 2011 (the day after the analysis window).
- **Recency**: days since the last purchase day (lower is better)
- **Frequency**: number of purchase days
- **Monetary**: net revenue in GBP over the whole window (purchases − cancellations, all months)

Score 1–5 = `1 + floor(5 × customers_with_a_worse_value / n)`. Customers with the same value always get the same score, and the lowest value scores 1. Quintiles with `qcut` or `NTILE` split tied customers into different scores. That matters here because 29% of customers bought on exactly one day. In this data the Frequency bands are F1 = 1 purchase day, F2 = 2, F3 = 3–4, F4 = 5–7, F5 = 8+.

## Segment grid (Recency score × Frequency score)

| R \ F | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|
| **5** | New customers | Potential loyalists | Potential loyalists | Champions | Champions |
| **4** | Promising | Potential loyalists | Potential loyalists | Loyal customers | Loyal customers |
| **3** | About to sleep | About to sleep | Need attention | Loyal customers | Loyal customers |
| **2** | Hibernating | Hibernating | At risk | At risk | Cannot lose them |
| **1** | Hibernating | Hibernating | At risk | At risk | Cannot lose them |

The M score is reported but not used in the grid. Revenue per segment shows the monetary side.

## How the results are checked
- `src/sql_crosscheck.py` rebuilds the cohort matrix, YoY retention, monthly activity and every customer's R, F, M values and scores in SQLite, and fails if any differs from pandas.
- The Excel workbook recalculates retention and RFM segments with formulas. Its Checks sheet compares them with Python.
- `tests/` checks internal consistency (the cleaning log balances, segments add up, scores respect ties) and that every number quoted in the README matches the outputs.
