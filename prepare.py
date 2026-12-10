"""Download (if needed), clean and validate Microsoft's Financial Sample workbook, then run the KPI SQL.

    python prepare.py
"""
import urllib.request
from pathlib import Path

import duckdb
import pandas as pd

from src.sql_runner import run_all
from src.viz_style import plt, SERIES, INK_2, finish

ROOT = Path(__file__).parent
RAW = ROOT / "data" / "raw" / "financial_sample.xlsx"
CLEAN = ROOT / "data" / "clean" / "financials.csv"
URL = "https://go.microsoft.com/fwlink/?LinkID=521962"


def download():
    if not RAW.exists():
        RAW.parent.mkdir(parents=True, exist_ok=True)
        print(f"downloading {URL}")
        urllib.request.urlretrieve(URL, RAW)


def clean() -> pd.DataFrame:
    df = pd.read_excel(RAW)
    df.columns = df.columns.str.strip().str.lower().str.replace(" ", "_")
    df = df.rename(columns={"sales": "net_sales"})
    df["discount_band"] = df["discount_band"].fillna("None").str.strip()
    for c in ["segment", "country", "product"]:
        df[c] = df[c].str.strip()
    df["date"] = pd.to_datetime(df["date"])
    df["quarter"] = df["date"].dt.quarter

    # Validate the arithmetic the workbook claims, to the cent
    checks = {
        "gross_sales = units_sold x sale_price": (df.gross_sales - df.units_sold * df.sale_price).abs() > 0.01,
        "net_sales = gross_sales - discounts": (df.net_sales - (df.gross_sales - df.discounts)).abs() > 0.01,
        "cogs = units_sold x manufacturing_price": (df.cogs - df.units_sold * df.manufacturing_price).abs() > 0.01,
        "profit = net_sales - cogs": (df.profit - (df.net_sales - df.cogs)).abs() > 0.01,
        "duplicate rows": df.duplicated(),
        "missing values": df.drop(columns="discount_band").isna().any(axis=1),
    }
    report = pd.DataFrame({"check": list(checks), "failing_rows": [int(v.sum()) for v in checks.values()]})
    print(report.to_string(index=False))
    (ROOT / "results").mkdir(exist_ok=True)
    report.to_csv(ROOT / "results" / "validation.csv", index=False)

    CLEAN.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(CLEAN, index=False)
    return df


def charts(r):
    img = ROOT / "images"
    img.mkdir(exist_ok=True)
    m = r["monthly_trend"]
    m["month"] = pd.to_datetime(m["month"])
    fig, axes = plt.subplots(2, 1, figsize=(9, 5), sharex=True)
    for ax, col, title, color in [(axes[0], "net_sales", "Net sales ($M)", SERIES[0]),
                                  (axes[1], "profit", "Profit ($M)", SERIES[0])]:
        ax.plot(m["month"], m[col] / 1e6, color=color, marker="o", markersize=4)
        ax.set_ylim(0, m[col].max() / 1e6 * 1.2)
        ax.set_title(title, fontsize=11)
    fig.suptitle("Monthly net sales and profit, Sep 2013 - Dec 2014", x=0.01, ha="left", fontweight="bold", fontsize=12)
    finish(fig, img / "monthly_trend.png")

    s = r["segment_performance"].sort_values("profit")
    fig, ax = plt.subplots(figsize=(9, 3.4))
    colors = [SERIES[7] if p < 0 else SERIES[0] for p in s["profit"]]
    ax.barh(s["segment"], s["profit"] / 1e6, color=colors, height=0.6)
    for y, (p, mg) in enumerate(zip(s["profit"], s["margin_pct"])):
        sign = "-" if p < 0 else ""
        ax.text(max(p, 0) / 1e6, y, f"  {sign}${abs(p)/1e6:,.2f}M ({mg:.0f}% margin)", va="center",
                ha="left", fontsize=9, color=INK_2)
    ax.axvline(0, color="#c2c2c2", linewidth=1)
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", visible=True)
    ax.set_xlim(min(0, s["profit"].min() / 1e6) * 1.3, s["profit"].max() / 1e6 * 1.35)
    ax.set_xlabel("Profit ($M)")
    ax.set_title("Profit by customer segment")
    finish(fig, img / "profit_by_segment.png")

    d = r["discount_impact"]
    fig, ax = plt.subplots(figsize=(8, 3.2))
    ax.bar(d["discount_band"], d["margin_pct"], color=SERIES[0], width=0.55)
    for x, v in enumerate(d["margin_pct"]):
        ax.text(x, v, f"{v:.1f}%", ha="center", va="bottom", fontsize=9)
    ax.set_ylabel("Profit margin (%)")
    ax.set_title("Profit margin by discount band")
    finish(fig, img / "margin_by_discount.png")


if __name__ == "__main__":
    download()
    clean()
    con = duckdb.connect()
    con.execute(f"CREATE VIEW fin AS SELECT * FROM read_csv_auto('{CLEAN.as_posix()}')")
    res = run_all(con, ROOT / "sql" / "kpis.sql", ROOT / "results")
    charts(res)
    for k in res:
        print(f"\n== {k}\n{res[k].to_string(index=False)}")
