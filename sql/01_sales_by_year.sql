-- Headline sales and margin by year.
-- Gross margin = net sales - cost of goods sold. Net sales are after promotional discounts.
SELECT
    substr(f.date, 1, 4)                                        AS year,
    ROUND(SUM(f.net_sales), 2)                                  AS net_sales,
    ROUND(SUM(f.net_sales - f.cogs), 2)                         AS gross_margin,
    ROUND(SUM(f.net_sales - f.cogs) / SUM(f.net_sales), 4)      AS gross_margin_pct,
    SUM(f.units)                                                AS units,
    ROUND(SUM(f.discount), 2)                                   AS promo_discount,
    ROUND(SUM(CASE WHEN f.promo_flag = 1 THEN f.net_sales ELSE 0 END) / SUM(f.net_sales), 4) AS promo_sales_share,
    COUNT(*)                                                    AS sales_lines
FROM fact_sales f
GROUP BY 1
ORDER BY 1;
