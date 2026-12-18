-- 2025 out-of-stock rate (share of store-SKU-weeks ending with zero stock) by store and category.
SELECT s.store_name, p.category,
       ROUND(AVG(CASE WHEN i.closing_units = 0 THEN 1.0 ELSE 0.0 END), 4) AS oos_rate
FROM fact_inventory i
JOIN dim_store s   ON s.store_id = i.store_id
JOIN dim_product p ON p.sku_id = i.sku_id
WHERE substr(i.week_start, 1, 4) = '2025'
GROUP BY s.store_name, p.category;
