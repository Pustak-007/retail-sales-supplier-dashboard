-- Store sales growth (2025 vs 2024), gross margin % and sales density.
WITH s AS (
    SELECT f.store_id,
           SUM(CASE WHEN substr(f.date, 1, 4) = '2024' THEN f.net_sales END)          AS net_sales_2024,
           SUM(CASE WHEN substr(f.date, 1, 4) = '2025' THEN f.net_sales END)          AS net_sales_2025,
           SUM(CASE WHEN substr(f.date, 1, 4) = '2025' THEN f.net_sales - f.cogs END) AS gross_margin_2025
    FROM fact_sales f
    GROUP BY f.store_id
)
SELECT st.store_id, st.store_name, st.region, st.format, st.sqft,
       ROUND(s.net_sales_2024, 2)                          AS net_sales_2024,
       ROUND(s.net_sales_2025, 2)                          AS net_sales_2025,
       ROUND(s.net_sales_2025 / s.net_sales_2024 - 1, 4)   AS sales_growth,
       ROUND(s.gross_margin_2025 / s.net_sales_2025, 4)    AS gross_margin_pct_2025,
       ROUND(s.net_sales_2025 / st.sqft, 1)                AS sales_per_sqft_2025
FROM s
JOIN dim_store st ON st.store_id = s.store_id
ORDER BY sales_growth DESC;
