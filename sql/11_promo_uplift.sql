-- Average weekly units per store-SKU in promoted vs non-promoted weeks, by category (2025).
WITH wk AS (
    SELECT i.week_start, i.store_id, i.sku_id, i.units_sold,
           CASE WHEN pr.sku_id IS NOT NULL THEN 1 ELSE 0 END AS on_promo
    FROM fact_inventory i
    LEFT JOIN fact_promotions pr ON pr.sku_id = i.sku_id AND pr.week_start = i.week_start
    WHERE substr(i.week_start, 1, 4) = '2025'
)
SELECT p.category,
       ROUND(AVG(CASE WHEN on_promo = 1 THEN units_sold END), 2) AS avg_units_promo,
       ROUND(AVG(CASE WHEN on_promo = 0 THEN units_sold END), 2) AS avg_units_base,
       ROUND(AVG(CASE WHEN on_promo = 1 THEN units_sold END)
             / AVG(CASE WHEN on_promo = 0 THEN units_sold END) - 1, 3) AS naive_promo_uplift
FROM wk
JOIN dim_product p ON p.sku_id = wk.sku_id
GROUP BY p.category
ORDER BY naive_promo_uplift DESC;
