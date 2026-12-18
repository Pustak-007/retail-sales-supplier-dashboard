-- Stock cover and stock anomaly flags for every store-SKU in the latest week.
-- weeks_cover = closing units / average weekly units sold over the last 8 weeks.
-- Flags: OUT_OF_STOCK (closing = 0), LOW_COVER (< 1 week), OVERSTOCK (> 8 weeks or stock with no sales).
WITH latest AS (SELECT MAX(week_start) AS wk FROM fact_inventory),
recent AS (
    SELECT i.store_id, i.sku_id, AVG(i.units_sold) AS avg_weekly_units
    FROM fact_inventory i, latest
    WHERE i.week_start > date(latest.wk, '-56 days')
    GROUP BY i.store_id, i.sku_id
)
SELECT i.store_id, s.store_name, i.sku_id, p.sku_name, p.category, p.supplier_id,
       i.closing_units,
       ROUND(i.closing_value_cost, 2)                               AS closing_value_cost,
       ROUND(r.avg_weekly_units, 2)                                 AS avg_weekly_units_8w,
       CASE WHEN r.avg_weekly_units > 0
            THEN ROUND(i.closing_units / r.avg_weekly_units, 1) END AS weeks_cover,
       CASE
           WHEN i.closing_units = 0 THEN 'OUT_OF_STOCK'
           WHEN r.avg_weekly_units = 0 THEN 'OVERSTOCK'
           WHEN i.closing_units / r.avg_weekly_units > 8 THEN 'OVERSTOCK'
           WHEN i.closing_units / r.avg_weekly_units < 1 THEN 'LOW_COVER'
           ELSE 'OK'
       END                                                          AS stock_flag
FROM fact_inventory i
JOIN latest ON i.week_start = latest.wk
JOIN recent r ON r.store_id = i.store_id AND r.sku_id = i.sku_id
JOIN dim_store s ON s.store_id = i.store_id
JOIN dim_product p ON p.sku_id = i.sku_id;
