# Executive Sales Dashboard

A one-page executive dashboard on Microsoft's **Financial Sample** sales data (700 rows: 5 segments × 5 countries × 6 products, Sep 2013 – Dec 2014). The goal was to pick the handful of KPIs a leadership team actually needs, validate the numbers behind them, and present them so the main problem is obvious in seconds.

Built in Python (DuckDB + Streamlit + Plotly). The same KPIs are written as **DAX measures** with a step-by-step guide for rebuilding the page in Power BI (`powerbi/`).

![Dashboard](images/dashboard_all.jpg)

## KPIs chosen, and why

| KPI | Why an executive cares |
|---|---|
| Net sales | Top line after discounts |
| Profit and profit margin | Is the growth worth having? |
| Units sold | Volume vs price: is growth real demand? |
| Discount rate | Margin leaking through discounting |
| Q4 year-over-year change | The only like-for-like comparison: the data starts in Sep 2013 |

## Key findings

- **Totals:** $118.7M net sales, **$16.9M profit (14.2% margin)**, 1.13M units, after $9.2M of discounts (7.2% of gross sales).
- **Strong growth:** comparing Q4 2014 with Q4 2013, net sales **+35.7%**, profit **+41.7%**, margin up 0.6 pts, discount rate down 1.6 pts.
- **Enterprise loses money everywhere.** It is 16.5% of sales but makes a **−$0.61M loss (−3.1% margin)**, negative in **all five countries**. This is the headline problem for the business.
- **Government carries the company:** 44% of sales and **67% of profit** at a 21.7% margin. Channel Partners is tiny (1.5% of sales) but earns a 73% margin.
- **Discounting is expensive:** margin falls from **21.9% with no discount to 9.1% in the High band**, and High-discount deals are 35% of all rows.
- **Countries are similar** ($21–25M sales each); Germany and France have the best margins (15.7%, 15.5%), the USA the lowest (12.0%).

![Q4 comparison](images/dashboard_q4.jpg)
![Profit by segment](images/profit_by_segment.png)
![Margin by discount](images/margin_by_discount.png)

### Recommendations

1. **Review Enterprise pricing and costs**: renegotiate or reprice; at a −3% margin every extra Enterprise sale loses money.
2. **Cap High-band discounts** or require approval: moving High-band deals to the Medium band's margin would add roughly $2M of profit (High band: $37.4M of sales at 9.1% instead of 14.4%).
3. **Protect Government and grow Channel Partners**, the two highest-margin segments.

## Data validation

`prepare.py` checks the workbook's arithmetic row by row (results in `results/validation.csv`):

| Check | Failing rows |
|---|---|
| gross sales = units × sale price | 0 |
| net sales = gross sales − discounts | 0 |
| profit = net sales − COGS | 0 |
| **COGS = units × manufacturing price** | **536 of 700** |
| duplicates / missing values | 0 |

COGS cannot be rebuilt from the "Manufacturing Price" column for most rows, so the dashboard treats COGS as given and does not use manufacturing price. In a real project this would go back to the data owner as a question.

## What drives margin? (`models.py`)

The model is an OLS regression of row-level profit margin on discount band, segment, product and country, with HC3 robust standard errors.

| | Value |
|---|---|
| R² (in sample) | 0.888 |
| **10-fold cross-validated R²** | **0.874** |
| CV R², segment only | 0.860 |
| CV R², discount band only | ≈ 0 |

- **Segment explains almost everything.** Prices are set per segment. Compared with Government:
  - Channel Partners earn **+43 margin points**.
  - Enterprise earns **−33 points**: it is priced below cost.
- **Discounts.** Holding segment, product and country fixed, a *High* discount band costs **9.2 points** of margin (95% CI 6.9–11.5). *Medium* costs 4.6 points.
- **Product and country** make no significant difference once segment is known.
- **Not a prediction benchmark.** The sample has only 700 synthetic rows. The regression is there to explain effect sizes with confidence intervals, and the cross-validated R² shows it is not memorising rows.

![Margin drivers](images/margin_drivers.png)

## What-if simulator

The bottom of the dashboard has three sliders: a discount cap, an Enterprise price change, and a price elasticity for Enterprise volume. They recompute net sales, profit and margin by segment. Two results from it:

- **Enterprise breaks even at a +4% price increase.** Because Enterprise loses money on every unit, the break-even point is the same whatever the elasticity. Lost volume only shrinks the loss.
- **Capping discounts at 5%** would lift total profit from **$16.9M to $21.0M**, if volumes did not react. That is an upper bound; in reality some discounted deals would be lost.

![What-if](images/dashboard_whatif.jpg)

## Run it

```bash
pip install -r requirements.txt
python prepare.py        # downloads the workbook, cleans, validates, runs sql/kpis.sql
python models.py         # margin regression
streamlit run app.py
```

Dashboard features: period selector (all / 2014 / Q4 vs prior year with deltas), segment, country and product filters, KPI cards, monthly trend, profit by segment (losses in red), sales by country, margin by discount band, product table, what-if simulator. Hover any chart for exact values.

## Rebuild in Power BI

See [`powerbi/BUILD_GUIDE.md`](powerbi/BUILD_GUIDE.md) and [`powerbi/measures.dax`](powerbi/measures.dax) (Net Sales, Profit, Margin %, Discount Rate %, YoY with `SAMEPERIODLASTYEAR`, YTD, share of total, conditional colour).

## Data

[Financial sample workbook for Power BI](https://learn.microsoft.com/en-us/power-bi/create-reports/sample-financial-download), Microsoft. Fictional data. Not committed; `prepare.py` downloads it.

**Tools:** statsmodels (OLS), scikit-learn (CV), Python, DuckDB SQL, Streamlit, Plotly, pandas, DAX
