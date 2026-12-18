-- Category sales growth (2025 vs 2024) and margin contribution.
-- margin_contribution = category gross margin / total gross margin (2025).
WITH cat_year AS (
    SELECT p.category,
           substr(f.date, 1, 4)        AS year,
           SUM(f.net_sales)            AS net_sales,
           SUM(f.net_sales - f.cogs)   AS gross_margin,
           SUM(f.units)                AS units
    FROM fact_sales f
    JOIN dim_product p ON p.sku_id = f.sku_id
    GROUP BY 1, 2
), pivoted AS (
    SELECT category,
           SUM(CASE WHEN year = '2024' THEN net_sales END)    AS net_sales_2024,
           SUM(CASE WHEN year = '2025' THEN net_sales END)    AS net_sales_2025,
           SUM(CASE WHEN year = '2024' THEN gross_margin END) AS gross_margin_2024,
           SUM(CASE WHEN year = '2025' THEN gross_margin END) AS gross_margin_2025,
           SUM(CASE WHEN year = '2025' THEN units END)        AS units_2025
    FROM cat_year
    GROUP BY category
)
SELECT category,
       ROUND(net_sales_2024, 2)                                        AS net_sales_2024,
       ROUND(net_sales_2025, 2)                                        AS net_sales_2025,
       ROUND(net_sales_2025 / net_sales_2024 - 1, 4)                   AS sales_growth,
       ROUND(gross_margin_2025, 2)                                     AS gross_margin_2025,
       ROUND(gross_margin_2025 / net_sales_2025, 4)                    AS gross_margin_pct_2025,
       ROUND(gross_margin_2025 / net_sales_2025
             - gross_margin_2024 / net_sales_2024, 4)                  AS gm_pct_change_pts,
       ROUND(net_sales_2025 / SUM(net_sales_2025) OVER (), 4)          AS sales_share_2025,
       ROUND(gross_margin_2025 / SUM(gross_margin_2025) OVER (), 4)    AS margin_contribution_2025,
       units_2025
FROM pivoted
ORDER BY net_sales_2025 DESC;
