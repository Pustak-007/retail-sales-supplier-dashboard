-- On-shelf availability of each supplier's SKUs in 2025.
-- A store-SKU-week is counted as out of stock when closing stock is zero.
SELECT p.supplier_id,
       COUNT(*)                                                     AS store_sku_weeks,
       ROUND(AVG(CASE WHEN i.closing_units = 0 THEN 1.0 ELSE 0.0 END), 4) AS oos_rate,
       ROUND(SUM(i.closing_value_cost) / COUNT(DISTINCT i.week_start), 2) AS avg_stock_value_cost
FROM fact_inventory i
JOIN dim_product p ON p.sku_id = i.sku_id
WHERE substr(i.week_start, 1, 4) = '2025'
GROUP BY p.supplier_id;
