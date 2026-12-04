"""Cohort retention, repeat-purchase, seasonality and RFM analysis.

Definitions (details in docs/METHOD.md):
- A customer is ACTIVE in a month when net revenue that month (purchases minus
  cancellations, rounded to 2 dp) is above zero.
- A PURCHASE DAY is a calendar day with at least one purchase invoice. Repeat
  purchase and RFM frequency count purchase days, not invoices, because
  wholesale customers often split one order into several invoices on the same day.
- Net revenue per customer includes every month, also months where cancellations
  of earlier orders made the month negative.

Outputs (output/):
  customer_months.csv, customers_without_active_month.csv, cohort_sizes.csv, cohort_retention_pct.csv, cohort_revenue.csv,
  retention_curve.csv, monthly_activity.csv, cohort_season_test.csv, first_month_spend_test.csv,
  yoy_retention.csv, repeat_purchase.csv, customers_rfm.csv, rfm_segments.csv, kpi_summary.json
"""

from __future__ import annotations

import json
import math

import numpy as np
import pandas as pd

from config import FIRST_MONTH, OUT, ROOT, RFM_SNAPSHOT

PROCESSED = ROOT / "data" / "processed"
LAPSED_AFTER_DAYS = 180


# --------------------------------------------------------------------------- helpers
def month_index(later: pd.Series, earlier: pd.Series) -> pd.Series:
    a, b = pd.PeriodIndex(later, freq="M"), pd.PeriodIndex(earlier, freq="M")
    return pd.Series((a.year - b.year) * 12 + (a.month - b.month), index=later.index)


def two_proportion_z(a1: int, n1: int, a2: int, n2: int) -> tuple[float, float]:
    """Two-sided z-test for the difference between two proportions."""
    p = (a1 + a2) / (n1 + n2)
    z = (a1 / n1 - a2 / n2) / math.sqrt(p * (1 - p) * (1 / n1 + 1 / n2))
    return z, math.erfc(abs(z) / math.sqrt(2))


def purchase_days(tx: pd.DataFrame) -> pd.DataFrame:
    buys = tx[~tx["is_cancellation"]]
    return (
        buys.assign(day=buys["InvoiceDate"].dt.normalize())[["customer_id", "day"]]
        .drop_duplicates()
        .sort_values(["customer_id", "day"])
    )


# --------------------------------------------------------------------------- cohorts
def customer_months(tx: pd.DataFrame) -> pd.DataFrame:
    cm = tx.groupby(["customer_id", "month"])["line_revenue"].sum().round(2).rename("net_revenue").reset_index()
    cm = cm[cm["net_revenue"] > 0].copy()
    cm = cm.join(cm.groupby("customer_id")["month"].min().rename("cohort"), on="customer_id")
    cm["month_index"] = month_index(cm["month"], cm["cohort"])
    country = tx.groupby("customer_id")["Country"].agg(lambda s: s.mode().iat[0]).rename("country")
    return cm.join(country, on="customer_id")


def cohort_tables(cm: pd.DataFrame) -> dict[str, pd.DataFrame]:
    sizes = cm[cm["month_index"] == 0].groupby("cohort").size().rename("new_customers")
    active = cm.pivot_table(index="cohort", columns="month_index", values="customer_id", aggfunc="nunique")
    retention = active.div(sizes, axis=0)
    revenue = cm.pivot_table(index="cohort", columns="month_index", values="net_revenue", aggfunc="sum").round(2)

    # Average curve, weighted by cohort size, without the Dec 2009 group (customers who
    # already existed before the data starts, not only new customers).
    new = cm[cm["cohort"] != FIRST_MONTH]
    true_active = active.drop(index=FIRST_MONTH)
    true_sizes = sizes.drop(index=FIRST_MONTH)
    by_k = new.groupby("month_index").agg(customers_active=("customer_id", "nunique"), net_revenue=("net_revenue", "sum"))
    curve = pd.DataFrame(
        {
            "month_index": true_active.columns,
            "cohorts_observed": true_active.notna().sum().values,
            "customers_in_base": [true_sizes[true_active[k].notna()].sum() for k in true_active.columns],
        }
    ).set_index("month_index")
    curve = curve.join(by_k)
    curve["retention_pct"] = curve["customers_active"] / curve["customers_in_base"]
    curve["revenue_per_active_customer"] = (curve["net_revenue"] / curve["customers_active"]).round(2)
    return {"sizes": sizes.reset_index(), "retention": retention, "revenue": revenue, "curve": curve.reset_index()}


def monthly_activity(cm: pd.DataFrame) -> pd.DataFrame:
    m = cm.assign(kind=np.where(cm["month_index"] == 0, "new", "returning"))
    out = m.pivot_table(index="month", columns="kind", values="customer_id", aggfunc="nunique", fill_value=0)
    out = out.rename(columns={"new": "new_customers", "returning": "returning_customers"})
    out["active_customers"] = out["new_customers"] + out["returning_customers"]
    out["net_revenue_gbp"] = cm.groupby("month")["net_revenue"].sum().round(2)
    # Dec 2009: every customer is "new" only because the data starts that month
    return out.reset_index()


def cohort_season_test(cm: pd.DataFrame) -> pd.DataFrame:
    """Do customers first acquired in Sep-Dec 2010 come back less than those acquired in
    Jun-Aug 2010? Comparing month-3 retention mixes in the calendar (Q4 cohorts reach
    month 3 in the quiet Jan-Mar period), so both groups are compared over the SAME
    calendar windows instead."""
    groups = {"Sep-Dec 2010 cohorts": ["2010-09", "2010-10", "2010-11", "2010-12"],
              "Jun-Aug 2010 cohorts": ["2010-06", "2010-07", "2010-08"]}
    windows = {"Jan-Mar 2011": ["2011-01", "2011-02", "2011-03"],
               "Apr-Jun 2011": ["2011-04", "2011-05", "2011-06"],
               "Sep-Nov 2011": ["2011-09", "2011-10", "2011-11"]}
    rows = []
    for wname, months in windows.items():
        stats = {}
        for gname, cohorts in groups.items():
            ids = cm.loc[cm["cohort"].isin(cohorts), "customer_id"].unique()
            act = cm.loc[cm["customer_id"].isin(ids) & cm["month"].isin(months), "customer_id"].nunique()
            stats[gname] = (act, len(ids))
        (a1, n1), (a2, n2) = stats.values()
        z, p = two_proportion_z(a1, n1, a2, n2)
        rows.append({"calendar_window": wname, "q4_active": a1, "q4_customers": n1, "q4_share": round(a1 / n1, 4),
                     "summer_active": a2, "summer_customers": n2, "summer_share": round(a2 / n2, 4),
                     "z": round(z, 2), "p_value": round(p, 3), "significant_at_5pct": p < 0.05})
    return pd.DataFrame(rows)


def first_month_spend_test(cm: pd.DataFrame, seed: int = 42, n_boot: int = 2000) -> pd.DataFrame:
    """First-month spend of new customers who came back within 12 months vs those who did not.
    Only cohorts Jan-Nov 2010 are used, so every customer can be followed for a full 12 months.
    95% CI of the difference in medians by bootstrap (numpy only)."""
    new = cm[cm["cohort"].between("2010-01", "2010-11")]
    first = new[new["month_index"] == 0].set_index("customer_id")["net_revenue"]
    came_back = set(new.loc[new["month_index"].between(1, 12), "customer_id"])
    a = first[first.index.isin(came_back)].to_numpy()
    b = first[~first.index.isin(came_back)].to_numpy()
    rng = np.random.default_rng(seed)
    diffs = np.array([np.median(rng.choice(a, a.size)) - np.median(rng.choice(b, b.size)) for _ in range(n_boot)])
    lo, hi = np.percentile(diffs, [2.5, 97.5])
    return pd.DataFrame([{
        "customers_returned_within_12m": a.size, "median_first_month_gbp_returned": round(float(np.median(a)), 2),
        "customers_not_returned": b.size, "median_first_month_gbp_not_returned": round(float(np.median(b)), 2),
        "difference_gbp": round(float(np.median(a) - np.median(b)), 2),
        "ci95_low_gbp": round(float(lo), 2), "ci95_high_gbp": round(float(hi), 2),
    }])


# --------------------------------------------------------------------------- retention KPIs
def yoy_retention(cm: pd.DataFrame) -> pd.DataFrame:
    y1 = set(cm.loc[cm["month"].between("2009-12", "2010-11"), "customer_id"])
    y2 = set(cm.loc[cm["month"].between("2010-12", "2011-11"), "customer_id"])
    return pd.DataFrame([
        {"metric": "Customers active in year 1 (Dec 2009 - Nov 2010)", "value": len(y1)},
        {"metric": "Customers active in year 2 (Dec 2010 - Nov 2011)", "value": len(y2)},
        {"metric": "Year-1 customers who bought again in year 2", "value": len(y1 & y2)},
        {"metric": "Year-over-year customer retention", "value": round(len(y1 & y2) / len(y1), 4)},
        {"metric": "New customers in year 2", "value": len(y2 - y1)},
    ])


def repeat_purchase(pdays: pd.DataFrame, cm: pd.DataFrame, tx: pd.DataFrame) -> pd.DataFrame:
    pdays = pdays[pdays["customer_id"].isin(cm["customer_id"])].copy()
    pdays["k"] = pdays.groupby("customer_id").cumcount()
    first = pdays[pdays["k"] == 0].set_index("customer_id")["day"]
    second = pdays[pdays["k"] == 1].set_index("customer_id")["day"]
    per = pd.DataFrame({"purchase_days": pdays.groupby("customer_id").size(),
                        "days_to_second": (second - first.reindex(second.index)).dt.days})
    inv = tx[~tx["is_cancellation"]].groupby("customer_id")["Invoice"].nunique()
    per["invoices"] = inv.reindex(per.index)
    country = cm.groupby("customer_id")["country"].first()
    per["market"] = np.where(country.reindex(per.index) == "United Kingdom", "United Kingdom", "International")

    def kpis(d: pd.DataFrame, label: str) -> dict:
        return {"group": label, "customers": len(d),
                "repeat_customers": int((d["purchase_days"] >= 2).sum()),
                "repeat_rate": round((d["purchase_days"] >= 2).mean(), 4),
                "repeat_rate_if_counting_invoices": round((d["invoices"] >= 2).mean(), 4),
                "median_days_to_second_purchase": float(d["days_to_second"].median()),
                "median_purchase_days": float(d["purchase_days"].median())}

    return pd.DataFrame([kpis(per, "All customers")] + [kpis(g, m) for m, g in per.groupby("market")])


# --------------------------------------------------------------------------- RFM
SEGMENTS = [  # (segment, R scores, F scores) - standard R x F grid
    ("Champions", {5}, {4, 5}),
    ("Loyal customers", {3, 4}, {4, 5}),
    ("Cannot lose them", {1, 2}, {5}),
    ("At risk", {1, 2}, {3, 4}),
    ("Potential loyalists", {4, 5}, {2, 3}),
    ("Need attention", {3}, {3}),
    ("About to sleep", {3}, {1, 2}),
    ("New customers", {5}, {1}),
    ("Promising", {4}, {1}),
    ("Hibernating", {1, 2}, {1, 2}),
]


def rfm(tx: pd.DataFrame, cm: pd.DataFrame, pdays: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    snap = pd.Timestamp(RFM_SNAPSHOT)
    ids = cm["customer_id"].unique()
    pdays = pdays[pdays["customer_id"].isin(ids)]
    c = pd.DataFrame({
        "recency_days": (snap - pdays.groupby("customer_id")["day"].max()).dt.days,
        "frequency_purchase_days": pdays.groupby("customer_id").size(),
        "monetary_net_gbp": tx[tx["customer_id"].isin(ids)].groupby("customer_id")["line_revenue"].sum().round(2),
        "first_month": cm.groupby("customer_id")["cohort"].first(),
        "country": cm.groupby("customer_id")["country"].first(),
    })
    # Scores 1-5 (5 = best): 1 + floor(5 * customers_with_a_worse_value / n).
    # Equal values always get equal scores, and the lowest value scores 1.
    n = len(c)

    def score(values: pd.Series) -> pd.Series:
        return (1 + (5 * (values.rank(method="min") - 1)) // n).astype(int)

    c["R"] = score(-c["recency_days"])
    c["F"] = score(c["frequency_purchase_days"])
    c["M"] = score(c["monetary_net_gbp"])
    c["segment"] = None
    for name, rs, fs in SEGMENTS:
        c.loc[c["segment"].isna() & c["R"].isin(rs) & c["F"].isin(fs), "segment"] = name
    assert c["segment"].notna().all(), "RFM grid does not cover every R x F combination"
    c["lapsed_180d"] = c["recency_days"] > LAPSED_AFTER_DAYS
    seg = (
        c.groupby("segment")
        .agg(customers=("segment", "size"), revenue_gbp=("monetary_net_gbp", "sum"),
             median_recency_days=("recency_days", "median"), median_purchase_days=("frequency_purchase_days", "median"))
        .reset_index()
    )
    seg["customer_share"] = seg["customers"] / n
    seg["revenue_share"] = seg["revenue_gbp"] / c["monetary_net_gbp"].sum()
    return c.reset_index(), seg.sort_values("revenue_gbp", ascending=False)


# --------------------------------------------------------------------------- summary
def kpi_summary(tx, cm, ct, act, season, spend, yoy, rp, cust, seg) -> dict:
    curve = ct["curve"].set_index("month_index")
    s = seg.set_index("segment")
    sizes = ct["sizes"].set_index("cohort")["new_customers"]
    ret = ct["retention"]
    new_2010 = [c for c in ret.index if "2010-01" <= c <= "2010-11"]
    all_rp = rp.set_index("group").loc["All customers"]
    y = yoy.set_index("metric")["value"]
    peak = act[act["month"] != FIRST_MONTH].nlargest(2, "active_customers")
    jm = season.set_index("calendar_window").loc["Jan-Mar 2011"]
    m12 = ret.loc[["2010-09", "2010-10", "2010-11"], ["11", "12"] if "11" in ret.columns else [11, 12]]
    return {
        "clean_rows": len(tx),
        "customers": int(cm["customer_id"].nunique()),
        "net_revenue_all_lines_gbp": round(float(tx["line_revenue"].sum()), 2),
        "net_revenue_analysed_customers_gbp": round(float(cust["monetary_net_gbp"].sum()), 2),
        "customers_without_active_month": int(tx.loc[~tx["customer_id"].isin(cm["customer_id"]), "customer_id"].nunique()),
        "month1_retention": round(float(curve.loc[1, "retention_pct"]), 4),
        "month3_retention": round(float(curve.loc[3, "retention_pct"]), 4),
        "month6_retention": round(float(curve.loc[6, "retention_pct"]), 4),
        "retention_low_months_9_to_11": round(float(curve.loc[9:11, "customers_active"].sum() / curve.loc[9:11, "customers_in_base"].sum()), 4),
        "month12_retention": round(float(curve.loc[12, "retention_pct"]), 4),
        "sep_nov_2010_cohorts_m11": round(float((m12.iloc[:, 0] * sizes.loc[m12.index]).sum() / sizes.loc[m12.index].sum()), 4),
        "sep_nov_2010_cohorts_m12": round(float((m12.iloc[:, 1] * sizes.loc[m12.index]).sum() / sizes.loc[m12.index].sum()), 4),
        "new_customers_jan_nov_2010": int(act.loc[act["month"].between("2010-01", "2010-11"), "new_customers"].sum()),
        "new_customers_jan_nov_2011": int(act.loc[act["month"].between("2011-01", "2011-11"), "new_customers"].sum()),
        "new_customers_sep_nov_2010": int(act.loc[act["month"].between("2010-09", "2010-11"), "new_customers"].sum()),
        "new_customers_sep_nov_2011": int(act.loc[act["month"].between("2011-09", "2011-11"), "new_customers"].sum()),
        "returning_customers_sep_nov_2010": int(act.loc[act["month"].between("2010-09", "2010-11"), "returning_customers"].sum()),
        "returning_customers_sep_nov_2011": int(act.loc[act["month"].between("2011-09", "2011-11"), "returning_customers"].sum()),
        "returning_customer_months_jan_nov_2010": int(act.loc[act["month"].between("2010-01", "2010-11"), "returning_customers"].sum()),
        "returning_customer_months_jan_nov_2011": int(act.loc[act["month"].between("2011-01", "2011-11"), "returning_customers"].sum()),
        "peak_months": peak["month"].tolist(),
        "peak_active_customers": peak["active_customers"].astype(int).tolist(),
        "rev_per_active_m0": float(curve.loc[0, "revenue_per_active_customer"]),
        "rev_per_active_m12": float(curve.loc[12, "revenue_per_active_customer"]),
        "season_test_q4_share": float(jm["q4_share"]),
        "season_test_summer_share": float(jm["summer_share"]),
        "season_test_p_value": float(jm["p_value"]),
        "existing_customers_month3_retention": round(float(ret.loc[FIRST_MONTH].iloc[3]), 4),
        "new_2010_cohorts_month3_retention": round(float((ret.loc[new_2010].iloc[:, 3] * sizes.loc[new_2010]).sum() / sizes.loc[new_2010].sum()), 4),
        "first_spend_returned_median": float(spend["median_first_month_gbp_returned"].iat[0]),
        "first_spend_not_returned_median": float(spend["median_first_month_gbp_not_returned"].iat[0]),
        "first_spend_ci95": [float(spend["ci95_low_gbp"].iat[0]), float(spend["ci95_high_gbp"].iat[0])],
        "yoy_retention": float(y["Year-over-year customer retention"]),
        "yoy_retained": int(y["Year-1 customers who bought again in year 2"]),
        "yoy_year1": int(y["Customers active in year 1 (Dec 2009 - Nov 2010)"]),
        "yoy_new_year2": int(y["New customers in year 2"]),
        "repeat_rate": float(all_rp["repeat_rate"]),
        "repeat_rate_if_counting_invoices": float(all_rp["repeat_rate_if_counting_invoices"]),
        "median_days_to_second_purchase": float(all_rp["median_days_to_second_purchase"]),
        "lapsed_180d_share": round(float(cust["lapsed_180d"].mean()), 4),
        "champions_customers": int(s.loc["Champions", "customers"]),
        "champions_customer_share": round(float(s.loc["Champions", "customer_share"]), 4),
        "champions_revenue_share": round(float(s.loc["Champions", "revenue_share"]), 4),
        "champions_loyal_customer_share": round(float(s.loc[["Champions", "Loyal customers"], "customer_share"].sum()), 4),
        "champions_loyal_revenue_share": round(float(s.loc[["Champions", "Loyal customers"], "revenue_share"].sum()), 4),
        "at_risk_cannot_lose_customers": int(s.loc[["At risk", "Cannot lose them"], "customers"].sum()),
        "at_risk_cannot_lose_revenue_gbp": round(float(s.loc[["At risk", "Cannot lose them"], "revenue_gbp"].sum()), 2),
        "at_risk_cannot_lose_median_recency": [float(s.loc["Cannot lose them", "median_recency_days"]), float(s.loc["At risk", "median_recency_days"])],
    }


def main() -> dict:
    tx = pd.read_csv(PROCESSED / "transactions.csv", dtype={"Invoice": str, "StockCode": str}, parse_dates=["InvoiceDate"])
    cm = customer_months(tx)
    pdays = purchase_days(tx)
    ct = cohort_tables(cm)
    act = monthly_activity(cm)
    season = cohort_season_test(cm)
    spend = first_month_spend_test(cm)
    yoy = yoy_retention(cm)
    rp = repeat_purchase(pdays, cm, tx)
    cust, seg = rfm(tx, cm, pdays)

    no_active = (
        tx[~tx["customer_id"].isin(cm["customer_id"])]
        .groupby("customer_id")
        .agg(lines=("line_revenue", "size"), cancellation_lines=("is_cancellation", "sum"), net_revenue_gbp=("line_revenue", "sum"))
        .round(2)
        .reset_index()
    )
    no_active["reason"] = "No month with net revenue > 0 (only cancellations, or orders fully cancelled)"
    no_active.to_csv(OUT / "customers_without_active_month.csv", index=False)
    cm.to_csv(OUT / "customer_months.csv", index=False)
    ct["sizes"].to_csv(OUT / "cohort_sizes.csv", index=False)
    ct["retention"].round(4).to_csv(OUT / "cohort_retention_pct.csv")
    ct["revenue"].to_csv(OUT / "cohort_revenue.csv")
    ct["curve"].to_csv(OUT / "retention_curve.csv", index=False)
    act.to_csv(OUT / "monthly_activity.csv", index=False)
    season.to_csv(OUT / "cohort_season_test.csv", index=False)
    spend.to_csv(OUT / "first_month_spend_test.csv", index=False)
    yoy.to_csv(OUT / "yoy_retention.csv", index=False)
    rp.to_csv(OUT / "repeat_purchase.csv", index=False)
    cust.to_csv(OUT / "customers_rfm.csv", index=False)
    seg.to_csv(OUT / "rfm_segments.csv", index=False)
    summary = kpi_summary(tx, cm, ct, act, season, spend, yoy, rp, cust, seg)
    (OUT / "kpi_summary.json").write_text(json.dumps(summary, indent=2))
    return summary


if __name__ == "__main__":
    print(json.dumps(main(), indent=2))
