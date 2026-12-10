# Rebuilding the dashboard in Power BI Desktop

The Streamlit app is the reference build. These steps recreate the same page in Power BI.

1. **Get data → Text/CSV →** `data/clean/financials.csv` (run `python prepare.py` first). Name the table `financials`. Check types: `date` = Date, money columns = Fixed decimal.
2. **Date table:** Modeling → New table:
   ```DAX
   Date = ADDCOLUMNS ( CALENDAR ( DATE ( 2013, 9, 1 ), DATE ( 2014, 12, 31 ) ),
       "Year", YEAR ( [Date] ), "Quarter", "Q" & QUARTER ( [Date] ),
       "Month", FORMAT ( [Date], "MMM yyyy" ), "MonthNum", YEAR ( [Date] ) * 100 + MONTH ( [Date] ) )
   ```
   Mark it as a date table, sort `Month` by `MonthNum`, and relate `Date[Date]` 1→* `financials[date]`.
3. **Measures:** paste each line of `measures.dax` as a new measure (Home → New measure). Format Profit Margin %, Discount Rate % and the YoY measures as percentages.
4. **Page layout (16:9):**
   - Top row: slicers for Year/Quarter, segment, country, product.
   - KPI cards: Net Sales, Profit, Profit Margin %, Units Sold, Discount Rate % (add Net Sales YoY % as a card subtitle when Q4 is selected).
   - Line chart: Net Sales and Profit by `Date[Month]`.
   - Bar chart: Profit by segment, data colours → fx → field value → `Profit Bar Colour`.
   - Column charts: Net Sales by country; Profit Margin % by discount band (sort None, Low, Medium, High).
   - Table: product, Units Sold, Net Sales, Profit, Profit Margin %.
5. Export a screenshot to `images/powerbi_dashboard.png` and add it to the README.

Numbers to check your build against (all filters cleared): Net Sales $118.73M, Profit $16.89M, margin 14.2%, Q4 2014 Net Sales YoY +35.7%.
