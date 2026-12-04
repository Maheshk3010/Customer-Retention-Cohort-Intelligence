"""Run with  python -m pytest -q  after src/run_all.py."""

import json
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output"


@pytest.fixture(scope="module")
def kpi():
    return json.loads((OUT / "kpi_summary.json").read_text())


def test_cleaning_log_balances():
    log = pd.read_csv(OUT / "cleaning_log.csv")
    raw = log.loc[log["rule"] == "Raw rows", "rows_left"].iat[0]
    assert raw == 1_067_371
    assert raw - log["rows_removed"].sum() == log["rows_left"].iat[-1]


def test_cohort_matrix_is_valid(kpi):
    ret = pd.read_csv(OUT / "cohort_retention_pct.csv", index_col=0)
    assert (ret["0"] == 1).all()
    assert ret.drop(columns="0").max().max() <= 1
    assert pd.read_csv(OUT / "cohort_sizes.csv")["new_customers"].sum() == kpi["customers"]


def test_active_months_are_positive_and_unique():
    cm = pd.read_csv(OUT / "customer_months.csv")
    assert (cm["net_revenue"] > 0).all()
    assert not cm.duplicated(["customer_id", "month"]).any()


def test_revenue_reconciles(kpi):
    excluded = pd.read_csv(OUT / "customers_without_active_month.csv")
    assert len(excluded) == kpi["customers_without_active_month"]
    total = kpi["net_revenue_analysed_customers_gbp"] + excluded["net_revenue_gbp"].sum()
    assert abs(total - kpi["net_revenue_all_lines_gbp"]) < 0.05


def test_monthly_activity_matches_customer_months():
    act = pd.read_csv(OUT / "monthly_activity.csv")
    cm = pd.read_csv(OUT / "customer_months.csv")
    assert act["active_customers"].sum() == len(cm)
    assert (act["new_customers"] + act["returning_customers"] == act["active_customers"]).all()


def test_rfm_scores_respect_ties():
    c = pd.read_csv(OUT / "customers_rfm.csv")
    for value, score in [("recency_days", "R"), ("frequency_purchase_days", "F"), ("monetary_net_gbp", "M")]:
        assert c.groupby(value)[score].nunique().max() == 1, f"{score} differs for equal {value}"
        assert set(c[score]) == {1, 2, 3, 4, 5}
    assert c["segment"].notna().all()


def test_segments_add_up(kpi):
    seg = pd.read_csv(OUT / "rfm_segments.csv")
    assert seg["customers"].sum() == kpi["customers"]
    assert abs(seg["revenue_share"].sum() - 1) < 1e-9
    assert abs(seg["revenue_gbp"].sum() - kpi["net_revenue_analysed_customers_gbp"]) < 0.05


def test_season_test_is_consistent():
    s = pd.read_csv(OUT / "cohort_season_test.csv")
    assert ((s["p_value"] >= 0) & (s["p_value"] <= 1)).all()
    assert (s["significant_at_5pct"] == (s["p_value"] < 0.05)).all()


def test_readme_numbers_match_outputs(kpi):
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    pct = lambda x: f"{x * 100:.1f}%"  # noqa: E731
    log = pd.read_csv(OUT / "cleaning_log.csv").set_index("rule")
    lo, hi = kpi["first_spend_ci95"]
    expected = [
        f"{kpi['clean_rows']:,}", f"{log.loc['Exact duplicate rows', 'rows_removed']:,}",
        f"{log.loc['Missing Customer ID', 'rows_removed']:,}",
        pct(kpi["month1_retention"]), pct(kpi["month3_retention"]), pct(kpi["month6_retention"]),
        pct(kpi["retention_low_months_9_to_11"]),
        f"{kpi['peak_active_customers'][1]:,} in Nov 2010", f"{kpi['peak_active_customers'][0]:,} in Nov 2011",
        pct(kpi["sep_nov_2010_cohorts_m11"]), pct(kpi["sep_nov_2010_cohorts_m12"]),
        pct(kpi["season_test_q4_share"]), pct(kpi["season_test_summer_share"]), f"p = {kpi['season_test_p_value']:.2f}",
        f"from {kpi['new_customers_sep_nov_2010']:,} in Sep–Nov 2010 to {kpi['new_customers_sep_nov_2011']:,}",
        f"{kpi['returning_customers_sep_nov_2010']:,} to {kpi['returning_customers_sep_nov_2011']:,}",
        f"{kpi['new_customers_sep_nov_2011'] / kpi['new_customers_sep_nov_2010'] - 1:.0%}".replace("-", "−"),
        pct(kpi["yoy_retention"]), f"{kpi['yoy_retained']:,} of {kpi['yoy_year1']:,}",
        f"£{kpi['first_spend_returned_median']:.0f}", f"£{kpi['first_spend_not_returned_median']:.0f}",
        f"95% CI £{lo:.0f}–£{hi:.0f}",
        pct(kpi["repeat_rate"]), pct(kpi["repeat_rate_if_counting_invoices"]),
        pct(kpi["champions_customer_share"]), pct(kpi["champions_revenue_share"]),
        pct(kpi["champions_loyal_customer_share"]), pct(kpi["champions_loyal_revenue_share"]),
        f"{kpi['at_risk_cannot_lose_customers']} valuable customers",
        f"£{kpi['at_risk_cannot_lose_revenue_gbp'] / 1e6:.2f} million",
        f"{kpi['at_risk_cannot_lose_median_recency'][0]:.0f}–{kpi['at_risk_cannot_lose_median_recency'][1]:.0f} days",
        pct(kpi["lapsed_180d_share"]), f"{kpi['champions_customers']} Champions",
        f"{kpi['customers_without_active_month']} customers have no active month",
    ]
    missing = [e for e in expected if e not in readme]
    assert not missing, f"README out of date: {missing}"
