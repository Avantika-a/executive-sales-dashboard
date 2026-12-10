"""Executive sales dashboard (Streamlit). Run `python prepare.py` once, then `streamlit run app.py`."""
from pathlib import Path

import duckdb
import plotly.express as px
import streamlit as st

ROOT = Path(__file__).parent
CLEAN = ROOT / "data" / "clean" / "financials.csv"
BLUE, RED = "#257de0", "#dc3c3d"
FONT = dict(family="Segoe UI, system-ui, sans-serif", color="#191919", size=13)

st.set_page_config(page_title="Executive Sales Dashboard", layout="wide")
if not CLEAN.exists():
    st.error("Run `python prepare.py` first.")
    st.stop()


@st.cache_resource
def connection():
    con = duckdb.connect()
    con.execute(f"CREATE TABLE fin AS SELECT * FROM read_csv_auto('{CLEAN.as_posix()}')")
    return con


con = connection()


def style(fig, height=330):
    fig.update_layout(height=height, margin=dict(l=10, r=10, t=50, b=10), font=FONT, showlegend=False,
                      plot_bgcolor="white", paper_bgcolor="white")
    fig.update_xaxes(showgrid=False, linecolor="#c2c2c2")
    fig.update_yaxes(gridcolor="#e7e7e7", zeroline=True, zerolinecolor="#c2c2c2")
    return fig


def money(x):
    return f"${x / 1e6:,.1f}M" if abs(x) >= 1e6 else f"${x / 1e3:,.0f}K"


# ---- Filters ----
st.title("Executive Sales Dashboard")
opts = {c: [r[0] for r in con.execute(f"SELECT DISTINCT {c} FROM fin ORDER BY 1").fetchall()]
        for c in ["segment", "country", "product"]}
f = st.columns(4)
period = f[0].selectbox("Period", ["All (Sep 2013 - Dec 2014)", "Q4 2014 vs Q4 2013", "2014"])
seg = f[1].multiselect("Segment", opts["segment"], opts["segment"])
cty = f[2].multiselect("Country", opts["country"], opts["country"])
prd = f[3].multiselect("Product", opts["product"], opts["product"])
if not (seg and cty and prd):
    st.info("Pick at least one segment, country and product.")
    st.stop()

base = "segment IN (SELECT unnest(?)) AND country IN (SELECT unnest(?)) AND product IN (SELECT unnest(?))"
period_sql = {"All (Sep 2013 - Dec 2014)": "TRUE", "Q4 2014 vs Q4 2013": "year = 2014 AND quarter = 4",
              "2014": "year = 2014"}[period]
where = f"{base} AND {period_sql}"
P = [seg, cty, prd]


def q(sql, where_clause=where):
    return con.execute(sql.replace("{where}", where_clause), P).df()


KPI_SQL = """SELECT coalesce(sum(net_sales), 0) AS sales, coalesce(sum(profit), 0) AS profit,
             coalesce(sum(units_sold), 0) AS units, coalesce(sum(discounts), 0) AS disc,
             coalesce(sum(gross_sales), 0) AS gross FROM fin WHERE {where}"""
k = q(KPI_SQL).iloc[0]
if k.sales == 0:
    st.warning("No sales for these filters.")
    st.stop()

# Comparison: only Q4 has a like-for-like prior year in this data
prev = q(KPI_SQL, f"{base} AND year = 2013 AND quarter = 4").iloc[0] if period.startswith("Q4") else None


def delta(cur, old, pct=False):
    if prev is None or old == 0:
        return None
    return f"{cur - old:+.1f} pts vs Q4 2013" if pct else f"{100 * (cur / old - 1):+.1f}% vs Q4 2013"


margin = 100 * k.profit / k.sales
c = st.columns(5)
c[0].metric("Net sales", money(k.sales), delta(k.sales, prev.sales) if prev is not None else None)
c[1].metric("Profit", money(k.profit), delta(k.profit, prev.profit) if prev is not None else None)
c[2].metric("Profit margin", f"{margin:.1f}%",
            delta(margin, 100 * prev.profit / prev.sales, pct=True) if prev is not None and prev.sales else None)
c[3].metric("Units sold", f"{k.units / 1e3:,.0f}K", delta(k.units, prev.units) if prev is not None else None)
c[4].metric("Discount rate", f"{100 * k.disc / k.gross:.1f}%",
            delta(100 * k.disc / k.gross, 100 * prev.disc / prev.gross, pct=True) if prev is not None and prev.gross else None,
            delta_color="inverse")

# ---- Trend + segment ----
l, r = st.columns([3, 2])
m = q("SELECT date_trunc('month', date) AS month, sum(net_sales) AS sales, sum(profit) AS profit "
      "FROM fin WHERE {where} GROUP BY 1 ORDER BY 1")
fig = px.line(m, x="month", y=["sales", "profit"], markers=True, title="Monthly net sales and profit",
              color_discrete_sequence=[BLUE, "#f47230"], labels={"value": "$", "month": "", "variable": ""})
fig.update_traces(hovertemplate="%{y:$,.0f}")
fig = style(fig)
fig.update_layout(showlegend=True, hovermode="x unified", legend=dict(orientation="h", yanchor="bottom", y=1.0, x=0))
l.plotly_chart(fig, width="stretch")

s = q("SELECT segment, sum(profit) AS profit, 100 * sum(profit) / sum(net_sales) AS margin "
      "FROM fin WHERE {where} GROUP BY 1 ORDER BY profit")
s["color"] = s["profit"].apply(lambda p: "Loss" if p < 0 else "Profit")
fig = px.bar(s, x="profit", y="segment", orientation="h", title="Profit by segment", color="color",
             color_discrete_map={"Profit": BLUE, "Loss": RED}, custom_data=["margin"],
             labels={"profit": "Profit ($)", "segment": ""})
fig.update_traces(hovertemplate="%{y}: %{x:$,.0f} (%{customdata[0]:.1f}% margin)<extra></extra>")
r.plotly_chart(style(fig), width="stretch")

# ---- Country / discount ----
l, r = st.columns(2)
cc = q("SELECT country, sum(net_sales) AS sales, 100 * sum(profit) / sum(net_sales) AS margin "
       "FROM fin WHERE {where} GROUP BY 1 ORDER BY sales DESC")
fig = px.bar(cc, x="country", y="sales", title="Net sales by country", color_discrete_sequence=[BLUE],
             custom_data=["margin"], labels={"sales": "Net sales ($)", "country": ""})
fig.update_traces(hovertemplate="%{x}: %{y:$,.0f} (%{customdata[0]:.1f}% margin)<extra></extra>")
l.plotly_chart(style(fig), width="stretch")

d = q("""SELECT discount_band, 100 * sum(profit) / sum(net_sales) AS margin FROM fin WHERE {where}
         GROUP BY 1 ORDER BY CASE discount_band WHEN 'None' THEN 0 WHEN 'Low' THEN 1 WHEN 'Medium' THEN 2 ELSE 3 END""")
fig = px.bar(d, x="discount_band", y="margin", title="Profit margin by discount band", color_discrete_sequence=[BLUE],
             labels={"margin": "Margin (%)", "discount_band": "Discount band"}, text_auto=".1f")
fig.update_traces(hovertemplate="%{x}: %{y:.1f}%<extra></extra>")
r.plotly_chart(style(fig), width="stretch")

# ---- Product table ----
st.subheader("Products")
p = q("""SELECT product AS "Product", round(sum(units_sold)) AS "Units", round(sum(net_sales)) AS "Net sales",
         round(sum(profit)) AS "Profit", round(100 * sum(profit) / sum(net_sales), 1) AS "Margin %"
         FROM fin WHERE {where} GROUP BY 1 ORDER BY 4 DESC""")
st.dataframe(p, hide_index=True, width="stretch",
             column_config={"Net sales": st.column_config.NumberColumn(format="$%,d"),
                            "Profit": st.column_config.NumberColumn(format="$%,d"),
                            "Units": st.column_config.NumberColumn(format="%,d")})
st.caption("Source: Microsoft Power BI Financial Sample workbook (fictional data). "
           "Year-over-year comparison is only shown for Q4, the one quarter present in both years.")


# ---- What-if simulator ----
import pandas as pd

st.divider()
st.subheader("What-if: discount policy and Enterprise pricing (all 700 rows, 2013–2014)")
base = pd.read_csv(CLEAN)
base["rate"] = (base.discounts / base.gross_sales).fillna(0)
c = st.columns(3)
cap = c[0].slider("Cap discounts at (%)", 0, 15, 15, 1,
                  help="The sample's discount bands run up to 15%. 15 means no change.") / 100
uplift = c[1].slider("Enterprise price change (%)", -10, 30, 0, 1) / 100
elasticity = c[2].slider("Price elasticity of Enterprise volume", 0.0, 3.0, 1.0, 0.1,
                         help="Units fall by elasticity x price change. 0 = customers don't react; 1 = proportional.")
sim = base.astype({"sale_price": float, "units_sold": float}).copy()
ent = sim.segment == "Enterprise"
sim.loc[ent, "sale_price"] = sim.loc[ent, "sale_price"] * (1 + uplift)
sim.loc[ent, "units_sold"] = sim.loc[ent, "units_sold"] * max(0.0, 1 - elasticity * uplift)
sim.loc[ent, "cogs"] = base.loc[ent, "cogs"] * sim.loc[ent, "units_sold"] / base.loc[ent, "units_sold"]
sim["gross_sales"] = sim.units_sold * sim.sale_price
sim["net_sales"] = sim.gross_sales * (1 - sim.rate.clip(upper=cap))
sim["profit"] = sim.net_sales - sim.cogs
k = st.columns(4)
k[0].metric("Net sales", money(sim.net_sales.sum()), money(sim.net_sales.sum() - base.net_sales.sum()))
k[1].metric("Profit", money(sim.profit.sum()), money(sim.profit.sum() - base.profit.sum()))
k[2].metric("Margin", f"{sim.profit.sum() / sim.net_sales.sum():.1%}",
            f"{(sim.profit.sum() / sim.net_sales.sum() - base.profit.sum() / base.net_sales.sum()) * 100:+.1f} pts")
k[3].metric("Enterprise profit", money(sim[ent].profit.sum()), money(sim[ent].profit.sum() - base[ent].profit.sum()))
by = pd.DataFrame({"Current": base.groupby("segment").profit.sum(), "Scenario": sim.groupby("segment").profit.sum()}).reset_index()
fig = px.bar(by.melt("segment", var_name="case", value_name="profit"), x="segment", y="profit", color="case",
             barmode="group", color_discrete_sequence=[BLUE, "#f47230"], title="Profit by segment: current vs scenario")
fig = style(fig, 340)
fig.update_layout(showlegend=True, legend=dict(orientation="h", y=1.0, yanchor="bottom", x=0, title=None),
                  margin=dict(t=80), title_y=0.97)
st.plotly_chart(fig, width="stretch")
st.caption("Assumes volumes in other segments do not react to the discount cap, and costs scale with units. "
           "A regression (models.py) shows segment explains most margin variation (10-fold CV R² 0.87); a High "
           "discount band is associated with about 9 points lower margin.")
