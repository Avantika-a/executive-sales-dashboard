-- Executive KPIs on the cleaned Financial Sample (view `fin`, created in prepare.py).

-- name: headline
SELECT round(sum(gross_sales))                         AS gross_sales,
       round(sum(discounts))                           AS discounts,
       round(100 * sum(discounts) / sum(gross_sales), 1) AS discount_rate_pct,
       round(sum(net_sales))                           AS net_sales,
       round(sum(cogs))                                AS cogs,
       round(sum(profit))                              AS profit,
       round(100 * sum(profit) / sum(net_sales), 1)    AS margin_pct,
       round(sum(units_sold))                          AS units_sold
FROM fin;

-- name: q4_yoy
-- The data covers Sep 2013 - Dec 2014, so Q4 is the only like-for-like year-over-year comparison.
SELECT year, round(sum(net_sales)) AS net_sales, round(sum(profit)) AS profit,
       round(100 * sum(profit) / sum(net_sales), 1) AS margin_pct,
       round(100 * (sum(net_sales) / lag(sum(net_sales)) OVER (ORDER BY year) - 1), 1) AS net_sales_yoy_pct,
       round(100 * (sum(profit) / lag(sum(profit)) OVER (ORDER BY year) - 1), 1) AS profit_yoy_pct
FROM fin WHERE quarter = 4 GROUP BY year ORDER BY year;

-- name: monthly_trend
SELECT date_trunc('month', date) AS month, round(sum(net_sales)) AS net_sales, round(sum(profit)) AS profit,
       round(100 * sum(profit) / sum(net_sales), 1) AS margin_pct
FROM fin GROUP BY 1 ORDER BY 1;

-- name: segment_performance
SELECT segment, round(sum(net_sales)) AS net_sales, round(sum(profit)) AS profit,
       round(100 * sum(profit) / sum(net_sales), 1) AS margin_pct,
       round(100 * sum(net_sales) / sum(sum(net_sales)) OVER (), 1) AS share_of_sales_pct,
       round(100 * sum(profit) / sum(sum(profit)) OVER (), 1) AS share_of_profit_pct
FROM fin GROUP BY segment ORDER BY profit DESC;

-- name: country_performance
SELECT country, round(sum(net_sales)) AS net_sales, round(sum(profit)) AS profit,
       round(100 * sum(profit) / sum(net_sales), 1) AS margin_pct
FROM fin GROUP BY country ORDER BY net_sales DESC;

-- name: product_performance
SELECT product, round(sum(units_sold)) AS units, round(sum(net_sales)) AS net_sales, round(sum(profit)) AS profit,
       round(100 * sum(profit) / sum(net_sales), 1) AS margin_pct
FROM fin GROUP BY product ORDER BY profit DESC;

-- name: discount_impact
SELECT discount_band, count(*) AS rows, round(sum(net_sales)) AS net_sales,
       round(100 * sum(discounts) / sum(gross_sales), 1) AS avg_discount_pct,
       round(100 * sum(profit) / sum(net_sales), 1) AS margin_pct
FROM fin GROUP BY discount_band
ORDER BY CASE discount_band WHEN 'None' THEN 0 WHEN 'Low' THEN 1 WHEN 'Medium' THEN 2 ELSE 3 END;

-- name: segment_country_profit
-- Where exactly is money lost? Profit for every segment x country cell.
SELECT segment, country, round(sum(profit)) AS profit, round(100 * sum(profit) / sum(net_sales), 1) AS margin_pct
FROM fin GROUP BY segment, country ORDER BY profit;
