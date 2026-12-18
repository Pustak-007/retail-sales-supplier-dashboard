-- Monthly net sales and gross margin by category (feeds trend charts and the pivot sheet).
SELECT substr(f.date, 1, 7)               AS year_month,
       p.category,
       ROUND(SUM(f.net_sales), 2)         AS net_sales,
       ROUND(SUM(f.net_sales - f.cogs), 2) AS gross_margin,
       SUM(f.units)                       AS units
FROM fact_sales f
JOIN dim_product p ON p.sku_id = f.sku_id
GROUP BY 1, 2
ORDER BY 1, 2;
