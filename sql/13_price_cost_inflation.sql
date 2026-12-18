-- Like-for-like inflation: average list price and unit cost per SKU in 2025 vs 2024,
-- weighted by 2025 units so the result is not distorted by mix changes.
WITH sku_year AS (
    SELECT sku_id,
           substr(date, 1, 4)                  AS year,
           SUM(gross_sales) / SUM(units)       AS list_price,
           SUM(cogs) / SUM(units)              AS unit_cost,
           SUM(units)                          AS units
    FROM fact_sales
    GROUP BY sku_id, year
), paired AS (
    SELECT a.sku_id,
           a.list_price AS price_2024, b.list_price AS price_2025,
           a.unit_cost  AS cost_2024,  b.unit_cost  AS cost_2025,
           b.units      AS units_2025
    FROM sku_year a
    JOIN sku_year b ON a.sku_id = b.sku_id AND a.year = '2024' AND b.year = '2025'
)
SELECT ROUND(SUM(price_2025 * units_2025) / SUM(price_2024 * units_2025) - 1, 4) AS lfl_price_inflation,
       ROUND(SUM(cost_2025 * units_2025)  / SUM(cost_2024 * units_2025)  - 1, 4) AS lfl_cost_inflation,
       COUNT(*)                                                                    AS skus_compared
FROM paired;
