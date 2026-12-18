-- Slow movers: SKUs selling under 1 unit per store per week over the last 13 weeks
-- while holding more than 8 weeks of stock across the chain.
-- yoy_units_change compares the last 13 weeks with the same 13 weeks one year earlier.
WITH latest AS (SELECT MAX(week_start) AS wk FROM fact_inventory),
last13 AS (
    SELECT i.sku_id,
           1.0 * SUM(i.units_sold) / COUNT(*)  AS units_per_store_week,
           SUM(i.units_sold)                   AS units_13w
    FROM fact_inventory i, latest
    WHERE i.week_start > date(latest.wk, '-91 days')
    GROUP BY i.sku_id
),
prior13 AS (
    SELECT i.sku_id, SUM(i.units_sold) AS units_13w_ly
    FROM fact_inventory i, latest
    WHERE i.week_start >  date(latest.wk, '-455 days')
      AND i.week_start <= date(latest.wk, '-364 days')
    GROUP BY i.sku_id
),
stock AS (
    SELECT i.sku_id, SUM(i.closing_units) AS closing_units, SUM(i.closing_value_cost) AS closing_value_cost
    FROM fact_inventory i JOIN latest ON i.week_start = latest.wk
    GROUP BY i.sku_id
)
SELECT p.sku_id, p.sku_name, p.category, p.supplier_id,
       ROUND(l.units_per_store_week, 2)                           AS units_per_store_week_13w,
       l.units_13w, pr.units_13w_ly,
       ROUND(1.0 * l.units_13w / NULLIF(pr.units_13w_ly, 0) - 1, 3) AS yoy_units_change,
       st.closing_units,
       ROUND(st.closing_value_cost, 2)                            AS closing_value_cost,
       ROUND(st.closing_units / NULLIF(l.units_13w / 13.0, 0), 1) AS chain_weeks_cover
FROM last13 l
JOIN prior13 pr ON pr.sku_id = l.sku_id
JOIN stock st   ON st.sku_id = l.sku_id
JOIN dim_product p ON p.sku_id = l.sku_id
WHERE l.units_per_store_week < 1.0
  AND (l.units_13w = 0 OR st.closing_units / (l.units_13w / 13.0) > 8)
ORDER BY closing_value_cost DESC;
