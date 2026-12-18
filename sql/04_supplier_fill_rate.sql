-- Supplier delivery performance on 2025 purchase order lines.
-- fill_rate = units delivered / units ordered
-- otif      = share of PO lines delivered in full AND on or before the expected date
SELECT po.supplier_id,
       COUNT(*)                                                         AS po_lines,
       SUM(po.qty_ordered)                                              AS units_ordered,
       SUM(po.qty_delivered)                                            AS units_delivered,
       ROUND(1.0 * SUM(po.qty_delivered) / SUM(po.qty_ordered), 4)      AS fill_rate,
       ROUND(AVG(CASE WHEN po.qty_delivered = po.qty_ordered
                       AND po.delivered_date <= po.expected_date THEN 1.0 ELSE 0.0 END), 4) AS otif,
       ROUND(AVG(CASE WHEN po.delivered_date > po.expected_date THEN 1.0 ELSE 0.0 END), 4) AS late_line_rate,
       ROUND(AVG(CASE WHEN po.delivered_date > po.expected_date
                      THEN julianday(po.delivered_date) - julianday(po.expected_date) END), 1) AS avg_days_late
FROM fact_purchase_orders po
WHERE substr(po.order_date, 1, 4) = '2025'
GROUP BY po.supplier_id;
