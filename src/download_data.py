"""Download the Online Retail II dataset and verify it before use.

The zip is checked against a SHA-256 checksum, and the CSV against the row count
of the original UCI file, so the analysis never runs on a partial or altered file.

Manual alternative: download "online_retail_II.xlsx" from
https://archive.ics.uci.edu/dataset/502/online+retail+ii , save both sheets
(Year 2009-2010 and Year 2010-2011) as one CSV with the same 8 columns, and place it at
data/raw/online_retail_II.csv
"""

import hashlib
import io
import urllib.request
import zipfile

import pandas as pd

from config import DATA_SHA256, DATA_URL, EXPECTED_ROWS, RAW_CSV, RAW_DIR


def verify_csv() -> None:
    n = sum(1 for _ in open(RAW_CSV, encoding="utf-8")) - 1
    if n != EXPECTED_ROWS:
        raise ValueError(f"{RAW_CSV.name} has {n:,} rows, expected {EXPECTED_ROWS:,}")
    cols = pd.read_csv(RAW_CSV, nrows=0).columns.tolist()
    expected = ["Invoice", "StockCode", "Description", "Quantity", "InvoiceDate", "Price", "Customer ID", "Country"]
    if cols != expected:
        raise ValueError(f"Unexpected columns: {cols}")


def main() -> None:
    if RAW_CSV.exists():
        verify_csv()
        print(f"Dataset already present and verified: {RAW_CSV.name} ({EXPECTED_ROWS:,} rows)")
        return
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    print("Downloading Online Retail II (about 15 MB)...")
    with urllib.request.urlopen(DATA_URL, timeout=300) as r:
        blob = r.read()
    digest = hashlib.sha256(blob).hexdigest()
    if digest != DATA_SHA256:
        raise ValueError(f"Checksum mismatch: got {digest}")
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        z.extract("online_retail_II.csv", RAW_DIR)
    verify_csv()
    print(f"Saved and verified {RAW_CSV.relative_to(RAW_DIR.parents[1])}")


if __name__ == "__main__":
    main()
