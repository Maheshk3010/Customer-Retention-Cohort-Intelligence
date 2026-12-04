"""Charts for the README, generated from the analysis outputs."""

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from config import IMG, OUT

SOURCE = "Data: UCI Online Retail II (Chen, 2012). Active = net revenue > 0 in the month."
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "axes.spines.top": False, "axes.spines.right": False})


def save(fig, name):
    fig.text(0.01, 0.005, SOURCE, fontsize=7, color="#666")
    fig.tight_layout(rect=(0, 0.02, 1, 1))
    fig.savefig(IMG / name, dpi=150)
    plt.close(fig)


def main():
    IMG.mkdir(parents=True, exist_ok=True)

    # 1. Cohort heatmap (first 13 months)
    ret = pd.read_csv(OUT / "cohort_retention_pct.csv", index_col=0)
    show = ret.iloc[:, 1:13] * 100
    fig, ax = plt.subplots(figsize=(10, 7))
    im = ax.imshow(show.values, cmap="Blues", vmin=0, vmax=45, aspect="auto")
    ax.set_xticks(range(show.shape[1]), [f"M{c}" for c in show.columns])
    ax.set_yticks(range(len(show)), show.index)
    for i in range(show.shape[0]):
        for j in range(show.shape[1]):
            v = show.values[i, j]
            if not np.isnan(v):
                ax.text(j, i, f"{v:.0f}", ha="center", va="center", fontsize=7, color="white" if v > 30 else "#222")
    ax.set_title("Monthly cohort retention (%): months since first purchase\n"
                 "Top row (Dec 2009, above the red line) = customers who existed before the data starts", fontsize=9)
    ax.set_xlabel("Months since first purchase")
    ax.set_ylabel("Cohort (month of first purchase)")
    ax.axhline(0.5, color="#c0504d", lw=1.2)
    fig.colorbar(im, ax=ax, shrink=0.6, label="% of cohort active")
    save(fig, "cohort_heatmap.png")

    # 2. Retention curve
    curve = pd.read_csv(OUT / "retention_curve.csv")
    c = curve[(curve["month_index"] >= 1) & (curve["cohorts_observed"] >= 5)]
    fig, ax = plt.subplots(figsize=(9, 4))
    ax.plot(c["month_index"], c["retention_pct"] * 100, marker="o", color="#1f4e79")
    for m in (1, 12):
        v = c.loc[c["month_index"] == m, "retention_pct"].iloc[0] * 100
        ax.annotate(f"{v:.1f}%", (m, v), textcoords="offset points", xytext=(0, 8), ha="center", fontsize=8)
    ax.set_xticks(c["month_index"])
    ax.set_ylim(0, 30)
    ax.set_xlabel("Months since first purchase")
    ax.set_ylabel("% of new customers active")
    ax.set_title("Average retention of new customers (Jan 2010 – Nov 2011 cohorts, customer-weighted)")
    save(fig, "retention_curve.png")

    # 3. Active customers per calendar month: new vs returning
    act = pd.read_csv(OUT / "monthly_activity.csv")
    act = act[act["month"] != "2009-12"]
    fig, ax = plt.subplots(figsize=(10, 4.2))
    x = np.arange(len(act))
    ax.bar(x, act["returning_customers"], color="#1f4e79", label="Returning customers")
    ax.bar(x, act["new_customers"], bottom=act["returning_customers"], color="#9cc3e6", label="New customers")
    for i, (m, tot) in enumerate(zip(act["month"], act["active_customers"])):
        if m[-2:] in ("09", "10", "11"):
            ax.text(i, tot + 20, f"{tot:,}", ha="center", fontsize=7)
    ax.set_xticks(x, [pd.Period(m, "M").strftime("%b %y") for m in act["month"]], rotation=90)
    ax.set_ylabel("Active customers")
    ax.set_title("Active customers per month: the Sep–Nov season is the peak in both years (Dec 2009 left out)")
    ax.legend(loc="upper left")
    save(fig, "monthly_active_customers.png")

    # 4. RFM: customer share vs revenue share
    seg = pd.read_csv(OUT / "rfm_segments.csv")
    fig, ax = plt.subplots(figsize=(9, 4.5))
    y = np.arange(len(seg))
    ax.barh(y - 0.2, seg["customer_share"] * 100, 0.4, label="% of customers", color="#9cc3e6")
    ax.barh(y + 0.2, seg["revenue_share"] * 100, 0.4, label="% of net revenue", color="#1f4e79")
    ax.set_yticks(y, seg["segment"])
    ax.invert_yaxis()
    for i, (cs, rs) in enumerate(zip(seg["customer_share"], seg["revenue_share"])):
        ax.text(cs * 100 + 0.5, i - 0.2, f"{cs:.0%}", va="center", fontsize=7)
        ax.text(rs * 100 + 0.5, i + 0.2, f"{rs:.0%}", va="center", fontsize=7)
    ax.set_xlabel("%")
    ax.set_title("RFM segments: share of customers vs share of revenue")
    ax.legend(loc="lower right")
    save(fig, "rfm_segments.png")
    print("charts saved to docs/images/")


if __name__ == "__main__":
    main()
