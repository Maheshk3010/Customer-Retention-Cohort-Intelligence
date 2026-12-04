"""Run the whole project: download → clean → analyse → SQL cross-check → Excel → charts."""

import analysis
import build_excel
import clean
import download_data
import make_charts
import sql_crosscheck

if __name__ == "__main__":
    download_data.main()
    clean.main()
    analysis.main()
    sql_crosscheck.main()
    build_excel.main()
    make_charts.main()
    print("Done. Open output/Customer_Retention_Analysis.xlsx")
