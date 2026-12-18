-- 2025 net sales by store and category (feeds the store x category pivot).
SELECT s.store_name, p.category, ROUND(SUM(f.net_sales), 2) AS net_sales_2025
FROM fact_sales f
JOIN dim_store s   ON s.store_id = f.store_id
JOIN dim_product p ON p.sku_id = f.sku_id
WHERE substr(f.date, 1, 4) = '2025'
GROUP BY s.store_name, p.category;
