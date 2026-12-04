"""Clean the raw transactions and record every step in a log.

Output:
  output/cleaning_log.csv          - each rule and how many rows it affected
  output/excluded_stock_codes.csv  - non-merchandise codes that were removed
  data/processed/transactions.parquet (or .csv) - clean lines used for analysis

Rules (in order):
  1. Drop exact duplicate rows.
  2. Drop rows without a Customer ID (retention needs a customer).
  3. Drop non-merchandise stock codes (postage, fees, adjustments, tests, vouchers).
  4. Drop rows with price <= 0 (free samples, bad-debt adjustments).
  5. Drop non-cancellation rows with quantity <= 0 (stock adjustments).
  6. Keep cancellations (invoice starts with "C") as negative revenue, so that
     orders cancelled straight away do not count as customer activity.
  7. Keep full months only (Dec 2009 - Nov 2011).
"""

from __future__ import annotations

import pandas as pd

from config import KEEP_CODE_PATTERN, LAST_FULL_MONTH, OUT, RAW_CSV, ROOT

PROCESSED = ROOT / "data" / "processed"


def load_raw() -> pd.DataFrame:
    df = pd.read_csv(RAW_CSV, dtype={"Invoice": str, "StockCode": str, "Description": str, "Country": str})
    df["InvoiceDate"] = pd.to_datetime(df["InvoiceDate"], format="%Y-%m-%d %H:%M:%S")
    return df


def clean(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    log = []

    def step(rule: str, mask_drop: pd.Series, data: pd.DataFrame) -> pd.DataFrame:
        log.append({"rule": rule, "rows_removed": int(mask_drop.sum()), "rows_left": int((~mask_drop).sum())})
        return data[~mask_drop]

    log.append({"rule": "Raw rows", "rows_removed": 0, "rows_left": len(df)})
    df = step("Exact duplicate rows", df.duplicated(), df)
    df = step("Missing Customer ID", df["Customer ID"].isna(), df)

    code_ok = df["StockCode"].str.match(KEEP_CODE_PATTERN)
    excluded_codes = (
        df.loc[~code_ok]
        .groupby("StockCode")
        .agg(rows=("StockCode", "size"), example_description=("Description", "first"))
        .sort_values("rows", ascending=False)
        .reset_index()
    )
    df = step("Non-merchandise stock code", ~code_ok, df)
    df = step("Price <= 0", df["Price"] <= 0, df)
    is_cancel = df["Invoice"].str.startswith("C")
    df = step("Quantity <= 0 on a non-cancellation invoice", (df["Quantity"] <= 0) & ~is_cancel, df)

    df = df.copy()
    df["is_cancellation"] = df["Invoice"].str.startswith("C")
    df["month"] = df["InvoiceDate"].dt.to_period("M").astype(str)
    df = step("Outside full-month window (December 2011 has only 9 days)", df["month"] > LAST_FULL_MONTH, df)

    df = df.copy()
    df["customer_id"] = df["Customer ID"].astype(int)
    df["line_revenue"] = (df["Quantity"] * df["Price"]).round(2)
    df = df.drop(columns=["Customer ID"])
    log.append({"rule": "Clean rows (purchases + cancellations)", "rows_removed": 0, "rows_left": len(df)})
    return df.reset_index(drop=True), pd.DataFrame(log), excluded_codes


def main() -> pd.DataFrame:
    OUT.mkdir(exist_ok=True)
    PROCESSED.mkdir(parents=True, exist_ok=True)
    tx, log, codes = clean(load_raw())
    log.to_csv(OUT / "cleaning_log.csv", index=False)
    codes.to_csv(OUT / "excluded_stock_codes.csv", index=False)
    tx.to_csv(PROCESSED / "transactions.csv", index=False)
    print(log.to_string(index=False))
    return tx


if __name__ == "__main__":
    main()
