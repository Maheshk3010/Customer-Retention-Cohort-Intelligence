"""Settings shared by every step of the project."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
OUT = ROOT / "output"
IMG = ROOT / "docs" / "images"

# Dataset: UCI Online Retail II (Chen, 2012), CC BY 4.0, https://doi.org/10.24432/C5CG6D
# Download mirror: CSV export of the UCI file, hosted in the dsfsi/dsfsi-datasets repository.
DATA_URL = "https://media.githubusercontent.com/media/dsfsi/dsfsi-datasets/master/data/cos781/online_retail_II.csv.zip"
DATA_SHA256 = "cd8933885509825c8e78db04d697c58e62909ded854c4084e094bd31f7e417cc"
RAW_CSV = RAW_DIR / "online_retail_II.csv"
EXPECTED_ROWS = 1_067_371  # row count of the original UCI file (both sheets)

# Analysis window: full months only. The data ends on 9 Dec 2011, so December 2011 is excluded.
FIRST_MONTH = "2009-12"
LAST_FULL_MONTH = "2011-11"

# Stock codes that are not merchandise (postage, fees, adjustments, tests, vouchers).
# Rule used: keep codes that start with 5 digits, or the DCGS / SP product ranges; drop everything else.
KEEP_CODE_PATTERN = r"^(\d{5}|DCGS|SP\d)"

# RFM snapshot: the day after the analysis window ends
RFM_SNAPSHOT = "2011-12-01"
