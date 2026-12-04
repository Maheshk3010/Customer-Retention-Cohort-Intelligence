# Customer Retention & Cohort Intelligence

Retention analysis of two years of real transactions from a UK online retailer. I built monthly acquisition cohorts, measured how many customers come back and when, tested whether customers acquired in the holiday season are less loyal, and used RFM segmentation to show where the revenue comes from and which valuable customers are drifting away. Built in Python (pandas), SQL (SQLite) and Excel.

![Cohort retention heatmap](docs/images/cohort_heatmap.png)

## Business questions

1. What share of new customers buy again, and how does that change over the following year?
2. When in the year do customers come back?
3. Are customers acquired in the busy Q4 season less loyal than others?
4. Which customers generate the revenue, and which valuable ones are lapsing?

## Data

[Online Retail II](https://archive.ics.uci.edu/dataset/502/online+retail+ii) from the UCI Machine Learning Repository (Chen, 2012; CC BY 4.0). It holds all transactions of a UK-based online retailer selling mainly giftware, from 1 Dec 2009 to 9 Dec 2011. According to UCI, many of its customers are wholesalers.

- 1,067,371 invoice lines, 8 columns (invoice, stock code, description, quantity, date, price, customer ID, country). Amounts are in GBP.
- `src/download_data.py` downloads the file (about 15 MB) and checks it against a SHA-256 checksum and the original row count before anything runs. The raw file is not stored in this repo.
- Column descriptions: [`docs/DATA_DICTIONARY.md`](docs/DATA_DICTIONARY.md)

## Data cleaning

| Rule | Rows removed | Rows left |
|---|---:|---:|
| Raw data | | 1,067,371 |
| Exact duplicate rows | 34,335 | 1,033,036 |
| Missing Customer ID (retention can't be tracked without it) | 235,151 | 797,885 |
| Non-merchandise codes (postage, manual entries, carriage, discounts, bank charges, test items) | 3,660 | 794,225 |
| Price ≤ 0 | 60 | 794,165 |
| December 2011 (only 9 days of data, not a full month) | 17,310 | **776,855** |

The 3,393 lines with zero or negative quantity that were not cancellations all had no customer ID, so the earlier rule had already removed them.

**Cancellations are kept as negative revenue.** A customer is active in a month only if their net revenue that month (purchases minus cancellations) is above zero. The data has orders of 74,215 and 80,995 units that were cancelled within minutes. If only purchases were counted, those customers would wrongly show as active. 30 customers have no active month at all (only cancellations), and they are listed separately with the reason.

**Repeat buying is counted in purchase days, not invoices.** Wholesale customers often split one order into several invoices on the same day. For 7.4% of customers with two or more invoices, the second invoice came on the same day as the first. Counting invoices would raise the repeat rate from 70.8% to 71.8%, so purchase days are used.

## Method

- **Cohorts.** Each customer belongs to the month of their first active purchase. For every cohort I count how many customers are active 1, 2, 3 … months later.
- **The Dec 2009 group is not a real cohort.** The data starts on 1 Dec 2009, so that month contains every existing customer. It is shown in the heatmap but left out of the new-customer averages.
- **Year-over-year retention.** Customers active from Dec 2009 to Nov 2010 who were also active from Dec 2010 to Nov 2011.
- **Seasonality test.** To check whether Q4 customers are less loyal, the Sep–Dec 2010 and Jun–Aug 2010 cohorts are compared over the **same calendar months**, using a two-proportion z-test.
- **RFM.** Recency (days since last purchase, snapshot 1 Dec 2011), Frequency (purchase days) and Monetary (net revenue). Each is scored 1–5, with equal values always getting equal scores. Segments come from a standard Recency × Frequency grid.
- **Checks.** The cohort matrix, YoY retention, monthly activity and every customer's R/F/M values and scores are rebuilt in SQL and must match pandas exactly. The Excel workbook recalculates retention and segments with formulas, and its Checks sheet compares them with Python. Full definitions: [`docs/METHOD.md`](docs/METHOD.md).

## Findings

**1. About 1 in 5 new customers comes back the next month.** Average retention of new customers is 20.7% after 1 month, 21.0% after 3 months and 18.4% after 6 months. It dips to 14.2% at months 9–11.

![Retention curve](docs/images/retention_curve.png)

**2. Customers come back in the September–November buying season.** In both years, active customers peak in Sep–Nov (1,599 in Nov 2010 and 1,653 in Nov 2011) and drop in Dec–Feb. This is when the shop's mostly wholesale customers stock up for Christmas. Customers first acquired in Sep–Nov 2010 show it clearly: 13.0% were active at month 11, and 22.4% at month 12, which is Sep–Nov 2011.

![Active customers per month](docs/images/monthly_active_customers.png)

**3. Q4 customers are not less loyal. The calendar only makes them look that way.** On a plain cohort view, Sep–Dec 2010 cohorts looked weak: 11% active at month 3, against 20% for early-2011 cohorts. But their month 3 falls in Jan–Mar, the quietest months for everyone. Measured over the same months, the difference disappears: 21.6% of Q4 customers were active in Jan–Mar 2011, against 23.4% of Jun–Aug customers (p = 0.40). No window showed a significant difference. I first drew the wrong conclusion here, and this test corrected it.

**4. Growth now relies on returning customers.** Comparing the same season, new customers fell from 939 in Sep–Nov 2010 to 599 in Sep–Nov 2011 (−36%), while returning customers rose from 3,277 to 3,659. 63.8% of year-1 customers (2,697 of 4,229) bought again in year 2.

**5. A bigger first month goes with coming back.** Among new customers from Jan–Nov 2010, those who returned within 12 months spent a median £317 in their first month, against £239 for those who did not (difference £78, 95% CI £60–£95). This is an association, not proof that a bigger first order causes loyalty, but it is a simple early signal for whom to follow up.

**6. Revenue is highly concentrated.** Champions are 12.6% of customers and bring 50.8% of net revenue. Together with Loyal customers, 30.1% of customers bring 78.1% of revenue.

![RFM segments](docs/images/rfm_segments.png)

**7. 645 valuable customers are drifting away.** The "At risk" and "Cannot lose them" segments used to buy regularly, but their median time since last purchase is 303–359 days. Together they spent **£1.29 million**. Overall, 40.8% of customers have not bought in the last 180 days.

## Recommendations

- **Plan retention around September–November.** Contact last year's customers in August, before the season starts, rather than in December when activity is already falling.
- **Start a win-back for the 645 At-risk / Cannot-lose customers** before the next season. They were worth £1.29M and already know the shop.
- **Look into new-customer acquisition.** New customers in the peak season fell 36% year on year, which the current numbers can't explain (for example, marketing spend or channel data would be needed).
- **Use first-month spend as an early flag.** New customers with a small first month are less likely to return. A second-order offer in their first weeks could be tested with an A/B test.
- **Protect the 735 Champions.** They bring half the revenue, so losing a few of them costs more than losing hundreds of one-time buyers.

## Outputs

- `output/Customer_Retention_Analysis.xlsx` has these sheets:
  - **Summary:** KPIs linked to the other sheets, plus key findings
  - **Cohort_Retention:** formula heatmap
  - **Checks**
  - **Monthly_Activity:** with chart
  - **Retention_Curve:** with chart
  - **Season_Test**
  - **Segment_Map:** the R × F grid
  - **RFM_Customers:** segment found with `INDEX/MATCH`
  - **Segment_Summary:** `COUNTIF`/`SUMIF` plus chart
  - **YoY_and_Repeat, Cleaning_Log, Excluded_Codes**
- `output/*.csv` and `output/kpi_summary.json`: every number in this README
- `output/sql_results/`: results of the SQL queries in `sql/`

## Run it

```bash
pip install -r requirements.txt
python src/run_all.py      # download (verified) → clean → analyse → SQL check → Excel → charts
python -m pytest -q
```

## Limitations

- Customers without an ID (22% of lines) are excluded, so the results describe registered customers only.
- Many customers are wholesalers, so their buying pattern is not typical of consumers.
- The data starts on 1 Dec 2009. Some customers in early-2010 cohorts had in fact bought before, so those cohorts and the 2010 new-customer counts are slightly overstated. Year-on-year comparisons of new customers use Sep–Nov for this reason.
- Only two years of data, so each seasonal pattern is seen twice at most.
- The first-month spend result is an association. Testing an offer would need an experiment.
- RFM covers the whole two-year window. A rolling 12-month RFM would reflect current value better.
- A Power BI dashboard is not built yet. The model and DAX measures are in [`powerbi/POWER_BI_GUIDE.md`](powerbi/POWER_BI_GUIDE.md).

## Folder structure

```
src/      config.py, download_data.py, clean.py, analysis.py, sql_crosscheck.py,
          build_excel.py, make_charts.py, run_all.py
sql/      01_schema.sql … 07_monthly_active_customers.sql
output/   Excel workbook, CSV results, SQL results, kpi_summary.json
docs/     METHOD.md, DATA_DICTIONARY.md, charts
powerbi/  Power BI build guide
tests/    pytest checks
```

## Data citation

Chen, D. (2012). *Online Retail II* [Dataset]. UCI Machine Learning Repository. https://doi.org/10.24432/C5CG6D
