"""Build the Excel workbook: output/Customer_Retention_Analysis.xlsx

Formula-driven parts:
  Cohort_Retention  - retention % = active customers / cohort size (formulas), heatmap colour scale
  RFM_Customers     - segment looked up from the R x F grid with INDEX/MATCH
  Segment_Summary   - COUNTIFS / SUMIFS over RFM_Customers
  Checks            - Excel results compared with the Python results
"""

from __future__ import annotations

import json

import pandas as pd
from openpyxl import Workbook
from openpyxl.chart import BarChart, LineChart, Reference
from openpyxl.formatting.rule import ColorScaleRule
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from analysis import SEGMENTS
from config import OUT

FONT = "Arial"
BODY, BOLD = Font(name=FONT), Font(name=FONT, bold=True)
HEAD_FONT = Font(name=FONT, bold=True, color="FFFFFF")
HEAD_FILL = PatternFill("solid", fgColor="1F3A5F")
LINK = Font(name=FONT, color="008000")
NOTE = Font(name=FONT, italic=True, color="555555")
PCT, GBP, INT = "0.0%", "£#,##0", "#,##0"


def head(ws, row, labels, widths=None, col=1):
    for i, label in enumerate(labels):
        c = ws.cell(row=row, column=col + i, value=label)
        c.font, c.fill = HEAD_FONT, HEAD_FILL
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    if widths:
        for i, w in enumerate(widths):
            ws.column_dimensions[get_column_letter(col + i)].width = w


def values(ws, df, row=1, formats=None, widths=None):
    head(ws, row, list(df.columns), widths)
    for r, rec in enumerate(df.itertuples(index=False), start=row + 1):
        for c, v in enumerate(rec, start=1):
            ws.cell(row=r, column=c, value=None if (isinstance(v, float) and pd.isna(v)) else v).font = BODY
    for col, fmt in (formats or {}).items():
        ci = list(df.columns).index(col) + 1
        for r in range(row + 1, row + 1 + len(df)):
            ws.cell(row=r, column=ci).number_format = fmt
    ws.freeze_panes = ws.cell(row=row + 1, column=1)


def main() -> None:
    kpi = json.loads((OUT / "kpi_summary.json").read_text())
    cm = pd.read_csv(OUT / "customer_months.csv")
    cust = pd.read_csv(OUT / "customers_rfm.csv")
    wb = Workbook()

    # ---------------------------------------------------------------- Cohort counts (values)
    counts = cm.pivot_table(index="cohort", columns="month_index", values="customer_id", aggfunc="nunique")
    cc = wb.active
    cc.title = "Cohort_Counts"
    head(cc, 1, ["Cohort", "New customers"] + [f"M{i}" for i in counts.columns], [10, 12] + [6] * len(counts.columns))
    for r, (cohort, row) in enumerate(counts.iterrows(), start=2):
        cc.cell(row=r, column=1, value=cohort).font = BODY
        cc.cell(row=r, column=2, value=int(row[0])).font = BODY
        for j, v in enumerate(row.values, start=3):
            if pd.notna(v):
                cc.cell(row=r, column=j, value=int(v)).font = BODY
    cc.freeze_panes = "C2"
    n_coh, n_mi = len(counts), len(counts.columns)

    # ---------------------------------------------------------------- Cohort retention (formulas + heatmap)
    cr = wb.create_sheet("Cohort_Retention", 0)
    cr["A1"] = "Monthly cohort retention: share of each month's new customers who bought again N months later"
    cr["A1"].font = BOLD
    cr["A2"] = ("Active = net revenue (purchases − cancellations) > 0 in that month. The Dec 2009 row includes every "
                "customer who existed before the data starts, so it is not a true new-customer cohort.")
    cr["A2"].font = NOTE
    head(cr, 4, ["Cohort", "New customers"] + [f"M{i}" for i in counts.columns], [10, 12] + [6.5] * n_mi)
    for r in range(5, 5 + n_coh):
        src = r - 3
        cr.cell(row=r, column=1, value=f"=Cohort_Counts!A{src}").font = LINK
        c = cr.cell(row=r, column=2, value=f"=Cohort_Counts!B{src}")
        c.font, c.number_format = LINK, INT
        for j in range(3, 3 + n_mi):
            L = get_column_letter(j)
            c = cr.cell(row=r, column=j, value=f'=IF(Cohort_Counts!{L}{src}="","",Cohort_Counts!{L}{src}/Cohort_Counts!$B{src})')
            c.number_format, c.font = "0%", BODY
    last = 4 + n_coh
    cr.conditional_formatting.add(
        f"D5:{get_column_letter(2 + n_mi)}{last}",
        ColorScaleRule(start_type="num", start_value=0, start_color="F8F9FB", mid_type="num", mid_value=0.2,
                       mid_color="9CC3E6", end_type="num", end_value=0.45, end_color="5B8FC7"),
    )
    cr.freeze_panes = "C5"

    # ---------------------------------------------------------------- Retention curve + chart
    rc = wb.create_sheet("Retention_Curve")
    curve = pd.read_csv(OUT / "retention_curve.csv")
    values(rc, curve, formats={"retention_pct": PCT, "customers_in_base": INT, "net_revenue": GBP, "revenue_per_active_customer": GBP}, widths=[13, 17, 18, 18, 14, 14, 26])
    ch = LineChart()
    ch.title = "Average retention by months since first purchase (Jan 2010 – Nov 2011 cohorts)"
    ch.y_axis.title, ch.x_axis.title = "Customers active", "Months since first purchase"
    ch.y_axis.number_format = "0%"
    ch.add_data(Reference(rc, min_col=6, min_row=3, max_row=len(curve) + 1), titles_from_data=False)
    ch.set_categories(Reference(rc, min_col=1, min_row=3, max_row=len(curve) + 1))
    ch.series[0].smooth = False
    ch.height, ch.width = 8, 18
    ch.roundedCorners = False
    ch.legend = None
    ch.title.overlay = False
    ch.x_axis.delete = ch.y_axis.delete = False
    rc.add_chart(ch, "I2")
    rc["A27"] = "Month 0 is 100% by definition and is left out of the chart."
    rc["A27"].font = NOTE

    # ---------------------------------------------------------------- Segment map (R x F grid)
    sm = wb.create_sheet("Segment_Map")
    sm["A1"] = "RFM segment by Recency score (rows) and Frequency score (columns). Used by RFM_Customers."
    sm["A1"].font = BOLD
    head(sm, 3, ["R \\ F", "1", "2", "3", "4", "5"], [12, 18, 18, 18, 18, 18])
    for r_score in range(1, 6):
        row = 3 + r_score
        sm.cell(row=row, column=1, value=r_score).font = BOLD
        for f_score in range(1, 6):
            name = next(n for n, rs, fs in SEGMENTS if r_score in rs and f_score in fs)
            sm.cell(row=row, column=1 + f_score, value=name).font = BODY
    for col in range(2, 7):
        sm.cell(row=3, column=col).value = col - 1  # numeric headers for MATCH

    # ---------------------------------------------------------------- RFM customers (INDEX/MATCH segment)
    rf = wb.create_sheet("RFM_Customers")
    cols = ["customer_id", "country", "first_month", "recency_days", "frequency_purchase_days", "monetary_net_gbp", "R", "F", "M"]
    head(rf, 1, cols + ["segment (Excel)", "segment (Python)"], [12, 16, 11, 12, 12, 15, 5, 5, 5, 20, 20])
    for r, rec in enumerate(cust[cols + ["segment"]].itertuples(index=False), start=2):
        for c, v in enumerate(rec[:-1], start=1):
            rf.cell(row=r, column=c, value=v).font = BODY
        rf.cell(row=r, column=6).number_format = GBP
        rf.cell(row=r, column=10, value=f"=INDEX(Segment_Map!$B$4:$F$8,MATCH(G{r},Segment_Map!$A$4:$A$8,0),MATCH(H{r},Segment_Map!$B$3:$F$3,0))").font = BODY
        rf.cell(row=r, column=11, value=rec[-1]).font = NOTE
    nr = len(cust) + 1
    rf.freeze_panes = "B2"
    rf.auto_filter.ref = f"A1:K{nr}"

    # ---------------------------------------------------------------- Segment summary (formulas) + chart
    ss = wb.create_sheet("Segment_Summary")
    seg_order = pd.read_csv(OUT / "rfm_segments.csv")["segment"].tolist()
    head(ss, 1, ["Segment", "Customers", "Customer share", "Net revenue (£)", "Revenue share", "Revenue per customer (£)"],
         [20, 11, 14, 16, 13, 20])
    segr, revr = f"RFM_Customers!$J$2:$J${nr}", f"RFM_Customers!$F$2:$F${nr}"
    for i, name in enumerate(seg_order, start=2):
        ss.cell(row=i, column=1, value=name).font = BODY
        ss.cell(row=i, column=2, value=f"=COUNTIF({segr},A{i})").number_format = INT
        ss.cell(row=i, column=3, value=f"=B{i}/SUM($B$2:$B${len(seg_order) + 1})").number_format = PCT
        ss.cell(row=i, column=4, value=f"=SUMIF({segr},A{i},{revr})").number_format = GBP
        ss.cell(row=i, column=5, value=f"=D{i}/SUM($D$2:$D${len(seg_order) + 1})").number_format = PCT
        ss.cell(row=i, column=6, value=f"=IFERROR(D{i}/B{i},0)").number_format = GBP
    t = len(seg_order) + 2
    ss.cell(row=t, column=1, value="Total").font = BOLD
    for col, fmt in [(2, INT), (3, PCT), (4, GBP), (5, PCT)]:
        L = get_column_letter(col)
        c = ss.cell(row=t, column=col, value=f"=SUM({L}2:{L}{t - 1})")
        c.number_format, c.font = fmt, BOLD
    bc = BarChart()
    bc.type = "bar"
    bc.title = "Share of customers vs share of revenue by RFM segment"
    bc.add_data(Reference(ss, min_col=3, min_row=1, max_row=t - 1), titles_from_data=True)
    bc.add_data(Reference(ss, min_col=5, min_row=1, max_row=t - 1), titles_from_data=True)
    bc.set_categories(Reference(ss, min_col=1, min_row=2, max_row=t - 1))
    bc.x_axis.scaling.orientation = "maxMin"
    bc.y_axis.number_format = "0%"
    bc.height, bc.width = 9, 18
    bc.roundedCorners = False
    bc.legend.overlay = False
    bc.title.overlay = False
    bc.x_axis.delete = bc.y_axis.delete = False
    ss.add_chart(bc, "H2")

    # ---------------------------------------------------------------- YoY / repeat / cleaning / codes (values)
    ws = wb.create_sheet("YoY_and_Repeat")
    yoy = pd.read_csv(OUT / "yoy_retention.csv")
    values(ws, yoy, widths=[52, 12])
    ws.cell(row=5, column=2).number_format = PCT
    rp = pd.read_csv(OUT / "repeat_purchase.csv")
    start = len(yoy) + 4
    head(ws, start, list(rp.columns))
    for r, rec in enumerate(rp.itertuples(index=False), start=start + 1):
        for c, v in enumerate(rec, start=1):
            cell = ws.cell(row=r, column=c, value=v)
            cell.font = BODY
            if rp.columns[c - 1].endswith("rate"):
                cell.number_format = PCT
    ws.freeze_panes = None
    ws = wb.create_sheet("Cleaning_Log")
    values(ws, pd.read_csv(OUT / "cleaning_log.csv"), formats={"rows_removed": INT, "rows_left": INT}, widths=[58, 14, 12])
    ws = wb.create_sheet("Excluded_Codes")
    values(ws, pd.read_csv(OUT / "excluded_stock_codes.csv"), widths=[15, 8, 45])

    # ---------------------------------------------------------------- Monthly activity + chart
    ma = wb.create_sheet("Monthly_Activity")
    act = pd.read_csv(OUT / "monthly_activity.csv")
    values(ma, act[["month", "new_customers", "returning_customers", "active_customers", "net_revenue_gbp"]],
           formats={"net_revenue_gbp": GBP, "active_customers": INT}, widths=[10, 14, 18, 15, 16])
    ma.cell(row=len(act) + 3, column=1, value="Dec 2009: every customer counts as new only because the data starts that month.").font = NOTE
    mc = BarChart()
    mc.type, mc.grouping, mc.overlap = "col", "stacked", 100
    mc.title = "Active customers per month: new vs returning"
    mc.add_data(Reference(ma, min_col=2, max_col=3, min_row=1, max_row=len(act) + 1), titles_from_data=True)
    mc.set_categories(Reference(ma, min_col=1, min_row=2, max_row=len(act) + 1))
    mc.height, mc.width = 9, 22
    mc.roundedCorners = False
    mc.legend.overlay = False
    mc.title.overlay = False
    mc.x_axis.delete = mc.y_axis.delete = False
    ma.add_chart(mc, "G2")

    # ---------------------------------------------------------------- Season test (values)
    st = wb.create_sheet("Season_Test")
    st["A1"] = ("Do customers first acquired in Sep–Dec 2010 come back less than those acquired in Jun–Aug 2010? "
                "Both groups compared over the same calendar months (two-proportion z-test).")
    st["A1"].font = BOLD
    season = pd.read_csv(OUT / "cohort_season_test.csv")
    values(st, season, row=3, formats={"q4_share": PCT, "summer_share": PCT, "p_value": "0.000"},
           widths=[16, 10, 13, 10, 13, 16, 13, 7, 9, 18])
    spend = pd.read_csv(OUT / "first_month_spend_test.csv")
    st.cell(row=9, column=1, value="First-month spend: customers who came back within 12 months vs those who did not (Jan–Nov 2010 cohorts, 95% bootstrap CI)").font = BOLD
    values(st, spend, row=10, formats={c: "£#,##0.00" for c in spend.columns if c.endswith("gbp") or "gbp_" in c})
    st.freeze_panes = None

    # ---------------------------------------------------------------- Checks
    ck = wb.create_sheet("Checks", 1)
    head(ck, 1, ["Check", "Excel", "Python", "Difference"], [52, 14, 14, 12])
    seg_py = pd.read_csv(OUT / "rfm_segments.csv").set_index("segment")
    checks = [
        ("Customers in RFM table", f"=COUNTA(RFM_Customers!A2:A{nr})", len(cust)),
        ("Rows where Excel segment ≠ Python segment", f"=SUMPRODUCT(--(RFM_Customers!J2:J{nr}<>RFM_Customers!K2:K{nr}))", 0),
        ("Champions customers", f'=COUNTIF(RFM_Customers!J2:J{nr},"Champions")', int(seg_py.loc["Champions", "customers"])),
        ("Net revenue of analysed customers (£)", f"=Segment_Summary!D{t}", kpi["net_revenue_analysed_customers_gbp"]),
        ("New customers, all cohorts", f"=SUM(Cohort_Counts!B2:B{n_coh + 1})", int(cm["customer_id"].nunique())),
        ("Jan 2010 cohort, month 1 retention", "=Cohort_Retention!D6",
         round(float(pd.read_csv(OUT / "cohort_retention_pct.csv", index_col=0).loc["2010-01", "1"]), 4)),
        ("Active customer-months (Monthly_Activity total)", f"=SUM(Monthly_Activity!D2:D{len(act) + 1})", len(cm)),
    ]
    for i, (label, f, py) in enumerate(checks, start=2):
        ck.cell(row=i, column=1, value=label).font = BODY
        ck.cell(row=i, column=2, value=f).number_format = "#,##0.00"
        ck.cell(row=i, column=3, value=py).number_format = "#,##0.00"
        ck.cell(row=i, column=4, value=f"=ROUND(B{i}-C{i},{4 if 'retention' in label else 2})")
    e = len(checks) + 3
    ck.cell(row=e, column=1, value="All checks pass").font = BOLD
    ck.cell(row=e, column=2, value=f'=IF(SUMPRODUCT(ABS(D2:D{e - 2}))=0,"YES","NO")').font = BOLD

    # ---------------------------------------------------------------- Summary
    s = wb.create_sheet("Summary", 0)
    s.column_dimensions["A"].width = 46
    s.column_dimensions["B"].width = 16
    s["A1"] = "Customer Retention & Cohort Analysis — Online Retail II (Dec 2009 – Nov 2011)"
    s["A1"].font = Font(name=FONT, bold=True, size=14)
    s["A2"] = "Source: UCI Machine Learning Repository, Online Retail II (Chen, 2012), CC BY 4.0. Amounts in GBP."
    s["A2"].font = NOTE
    ch_row = seg_order.index("Champions") + 2
    tiles = [
        ("Customers analysed", "=Checks!B2", INT),
        ("Net revenue of analysed customers (£)", f"=Segment_Summary!D{t}", GBP),
        ("Retention after 1 month (new customers)", "=Retention_Curve!F3", PCT),
        ("Retention after 3 months", "=Retention_Curve!F5", PCT),
        ("Retention after 12 months", "=Retention_Curve!F14", PCT),
        ("Year-over-year customer retention", "=YoY_and_Repeat!B5", PCT),
        ("Customers with 2+ purchase days", kpi["repeat_rate"], PCT),
        ("Median days from 1st to 2nd purchase", kpi["median_days_to_second_purchase"], "0"),
        ("No purchase in last 180 days", f'=COUNTIF(RFM_Customers!D2:D{nr},">180")/Checks!B2', PCT),
        ("Champions: share of customers", f"=Segment_Summary!C{ch_row}", PCT),
        ("Champions: share of revenue", f"=Segment_Summary!E{ch_row}", PCT),
    ]
    s["A4"] = "Headline KPIs"
    s["A4"].font = BOLD
    for i, (label, v, fmt) in enumerate(tiles, start=5):
        s.cell(row=i, column=1, value=label).font = BODY
        c = s.cell(row=i, column=2, value=v)
        c.number_format, c.font = fmt, BOLD
    f0 = 5 + len(tiles) + 1
    s.cell(row=f0, column=1, value="Key findings (numbers computed in src/analysis.py)").font = BOLD
    lines = [
        f"About 1 in 5 new customers is active again the next month ({kpi['month1_retention']:.1%}); retention dips to {kpi['retention_low_months_9_to_11']:.1%} at months 9–11.",
        f"Customers return in the Sep–Nov buying season: Sep–Nov 2010 cohorts went from {kpi['sep_nov_2010_cohorts_m11']:.1%} at month 11 to {kpi['sep_nov_2010_cohorts_m12']:.1%} at month 12.",
        f"Q4-acquired customers are NOT less loyal once the calendar is controlled: {kpi['season_test_q4_share']:.1%} vs {kpi['season_test_summer_share']:.1%} active in Jan–Mar 2011 (p = {kpi['season_test_p_value']:.2f}).",
        f"New customers in the Sep–Nov season fell from {kpi['new_customers_sep_nov_2010']:,} (2010) to {kpi['new_customers_sep_nov_2011']:,} (2011); returning customers rose from {kpi['returning_customers_sep_nov_2010']:,} to {kpi['returning_customers_sep_nov_2011']:,}.",
        f"Customers who came back spent more in their first month: median £{kpi['first_spend_returned_median']:,.0f} vs £{kpi['first_spend_not_returned_median']:,.0f}.",
        f"Champions are {kpi['champions_customer_share']:.1%} of customers and {kpi['champions_revenue_share']:.1%} of net revenue.",
        f"{kpi['at_risk_cannot_lose_customers']} At-risk / Cannot-lose customers (£{kpi['at_risk_cannot_lose_revenue_gbp'] / 1e6:.2f}M past revenue) have not bought for about a year.",
    ]
    for i, line in enumerate(lines, start=f0 + 1):
        s.cell(row=i, column=1, value=line).font = BODY
    s.cell(row=f0 + len(lines) + 2, column=1, value="Details, method and limitations: README.md and docs/METHOD.md").font = NOTE

    wb.save(OUT / "Customer_Retention_Analysis.xlsx")
    print("saved output/Customer_Retention_Analysis.xlsx")


if __name__ == "__main__":
    main()
