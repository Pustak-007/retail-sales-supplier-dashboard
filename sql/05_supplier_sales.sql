-- Supplier sales growth and gross margin, with margin indexed to the supplier's category average.
WITH sup AS (
    SELECT p.supplier_id, p.category,
           SUM(CASE WHEN substr(f.date, 1, 4) = '2024' THEN f.net_sales END)          AS net_sales_2024,
           SUM(CASE WHEN substr(f.date, 1, 4) = '2025' THEN f.net_sales END)          AS net_sales_2025,
           SUM(CASE WHEN substr(f.date, 1, 4) = '2025' THEN f.net_sales - f.cogs END) AS gross_margin_2025
    FROM fact_sales f
    JOIN dim_product p ON p.sku_id = f.sku_id
    GROUP BY p.supplier_id, p.category
), sup_tot AS (
    SELECT supplier_id,
           SUM(net_sales_2024) AS net_sales_2024,
           SUM(net_sales_2025) AS net_sales_2025,
           SUM(gross_margin_2025) AS gross_margin_2025
    FROM sup GROUP BY supplier_id
), cat AS (
    SELECT category, SUM(gross_margin_2025) / SUM(net_sales_2025) AS cat_gm_pct
    FROM sup GROUP BY category
)
SELECT s.supplier_id, d.supplier_name, d.primary_category,
       (SELECT COUNT(*) FROM dim_product p WHERE p.supplier_id = s.supplier_id) AS sku_count,
       ROUND(s.net_sales_2024, 2)                                   AS net_sales_2024,
       ROUND(s.net_sales_2025, 2)                                   AS net_sales_2025,
       ROUND(s.net_sales_2025 / s.net_sales_2024 - 1, 4)            AS sales_growth,
       ROUND(s.gross_margin_2025 / s.net_sales_2025, 4)             AS gross_margin_pct_2025,
       ROUND((s.gross_margin_2025 / s.net_sales_2025) / c.cat_gm_pct, 3) AS margin_index_vs_category
FROM sup_tot s
JOIN dim_supplier d ON d.supplier_id = s.supplier_id
JOIN cat c ON c.category = d.primary_category;
