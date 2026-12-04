"""Rebuild the cohort, year-over-year and RFM numbers in SQL (SQLite) and check
that they match the pandas results.

Run after clean.py and analysis.py:  python src/sql_crosscheck.py
Writes output/sql_results/*.csv (the SQLite database itself is not kept).
"""

import sqlite3

import numpy as np
import pandas as pd

from config import OUT, ROOT

SQL = ROOT / "sql"


def main() -> None:
    db = OUT / "retention.sqlite"
    db.unlink(missing_ok=True)
    con = sqlite3.connect(db)
    con.executescript((SQL / "01_schema.sql").read_text())
    tx = pd.read_csv(ROOT / "data/processed/transactions.csv", dtype={"Invoice": str, "StockCode": str})
    tx = tx.rename(columns={"Invoice": "invoice", "StockCode": "stock_code", "Description": "description",
                            "Quantity": "quantity", "InvoiceDate": "invoice_date", "Price": "price", "Country": "country"})
    tx["is_cancellation"] = tx["is_cancellation"].astype(int)
    tx.to_sql("transactions", con, if_exists="append", index=False)
    con.executescript((SQL / "02_customer_months.sql").read_text())

    res_dir = OUT / "sql_results"
    res_dir.mkdir(exist_ok=True)
    res = {}
    for f in sorted(SQL.glob("0[3-7]_*.sql")):
        res[f.stem] = pd.read_sql(f.read_text(), con)
        res[f.stem].to_csv(res_dir / f"{f.stem}.csv", index=False)
    con.close()
    db.unlink()

    # 1. Cohort retention matrix: identical
    py = pd.read_csv(OUT / "cohort_retention_pct.csv", index_col=0)
    py_long = py.stack().dropna().rename("py").reset_index()
    py_long.columns = ["cohort", "month_index", "py"]
    py_long["month_index"] = py_long["month_index"].astype(int)
    m = py_long.merge(res["03_cohort_retention"], on=["cohort", "month_index"], how="outer")
    assert m["py"].notna().all() and m["retention_pct"].notna().all(), "cohort cells differ"
    assert np.allclose(m["py"], m["retention_pct"], atol=1e-4), "cohort retention differs"

    # 2. Year-over-year retention: identical
    yoy = pd.read_csv(OUT / "yoy_retention.csv").set_index("metric")["value"]
    s = res["04_yoy_retention"].iloc[0]
    assert int(yoy["Year-1 customers who bought again in year 2"]) == s["retained_customers"]
    assert abs(yoy["Year-over-year customer retention"] - s["yoy_retention"]) < 1e-4

    # 3. RFM raw values: identical; scores may differ by tie-breaking at quintile edges
    rfm = pd.read_csv(OUT / "customers_rfm.csv").merge(res["05_rfm_scores"], on="customer_id", suffixes=("", "_sql"))
    assert len(rfm) == len(res["05_rfm_scores"])
    assert (rfm["recency_days"] == rfm["recency_days_sql"]).all()
    assert (rfm["frequency_purchase_days"] == rfm["frequency_purchase_days_sql"]).all()
    assert np.allclose(rfm["monetary_net_gbp"], rfm["monetary_net_gbp_sql"], atol=0.01)
    for py_col, sql_col in [("R", "r_score"), ("F", "f_score"), ("M", "m_score")]:
        assert (rfm[py_col] == rfm[sql_col]).all(), f"{py_col} score differs"
    # 4. Monthly active customers (new vs returning): identical
    act = pd.read_csv(OUT / "monthly_activity.csv").merge(res["07_monthly_active_customers"], on="month", suffixes=("", "_sql"))
    for col in ["new_customers", "returning_customers", "active_customers"]:
        assert (act[col] == act[f"{col}_sql"]).all(), col
    assert np.allclose(act["net_revenue_gbp"], act["net_revenue_gbp_sql"], atol=0.01)

    print(f"SQL cross-check passed: cohort matrix ({len(m)} cells), YoY retention, monthly activity, and RFM "
          f"values and scores for {len(rfm):,} customers match pandas exactly.")


if __name__ == "__main__":
    main()
