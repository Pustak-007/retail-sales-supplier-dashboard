# Power BI build guide

This repository ships a Power BI-ready star schema (CSV files) and an interactive Plotly HTML dashboard
(`outputs/dashboard/retail_dashboard.html`) that shows the target design. This guide lists the exact steps,
relationships, DAX measures and report pages to rebuild the same report in Power BI Desktop (Windows).
Expect about an hour.

## 1. Generate the data

```bash
pip install -r requirements.txt
python scripts/run_all.py
```

This writes the full star schema to `powerbi/data/`:

| Table | Grain | Rows | Key columns |
|---|---|---|---|
| `fact_sales` | store x SKU x day (POS sales line) | about 1.32M | date, store_id, sku_id, units, gross_sales, discount, net_sales, cogs, promo_flag |
| `fact_inventory` | store x SKU x week | 312,000 | week_start, store_id, sku_id, opening_units, received_units, units_sold, waste_units, closing_units, closing_value_cost |
| `fact_purchase_orders` | PO line (store x SKU x week) | about 170k | order_date, expected_date, delivered_date, store_id, sku_id, supplier_id, qty_ordered, qty_delivered |
| `fact_promotions` | SKU x promo week | about 2k | week_start, sku_id, discount_pct |
| `dim_date` | day | 728 | date, week_start, year, quarter, month, month_name, year_month, iso_week, day_name, is_weekend |
| `dim_store` | store | 12 | store_id, store_name, district, region, format, sqft |
| `dim_product` | SKU | 250 | sku_id, sku_name, category, supplier_id, case_pack, list_price_2024, unit_cost_2024, perishable |
| `dim_supplier` | supplier | 30 | supplier_id, supplier_name, primary_category, contract_lead_days, payment_terms_days |

The three large fact files are not committed to Git (see `.gitignore`); the script recreates them identically
because the simulation is seeded. `fact_inventory.sim_lost_demand_units` is the simulation's true unmet demand.
It would not exist in real data, so use it only to sanity-check estimates.

## 2. Load and model

1. **Get Data > Text/CSV** for each of the eight files in `powerbi/data/`. In Power Query set types:
   dates as *Date*; ids as *Text*; units and quantities as *Whole number*; money columns as *Fixed decimal*.
2. **Model view relationships** (all single direction, one-to-many):
   - `dim_date[date]` to `fact_sales[date]`
   - `dim_date[date]` to `fact_inventory[week_start]` (inactive is fine if you prefer; weekly facts join on the Monday)
   - `dim_date[date]` to `fact_purchase_orders[order_date]`
   - `dim_store[store_id]` to `fact_sales`, `fact_inventory`, `fact_purchase_orders` (`store_id`)
   - `dim_product[sku_id]` to `fact_sales`, `fact_inventory`, `fact_purchase_orders`, `fact_promotions` (`sku_id`)
   - `dim_supplier[supplier_id]` to `dim_product[supplier_id]`
   - Do **not** also relate `dim_supplier` directly to `fact_purchase_orders`: that creates an ambiguous path.
     Supplier filters reach the PO table through `dim_product`.
3. **Mark `dim_date` as the date table** (Table tools > Mark as date table > `date`).
4. Sort `dim_date[month_name]` by `dim_date[month]`.
5. Create an empty table `_Measures` (Enter data) to hold the measures below.

## 3. DAX measures

### Sales and margin

```DAX
Net Sales = SUM ( fact_sales[net_sales] )
COGS = SUM ( fact_sales[cogs] )
Gross Margin = [Net Sales] - [COGS]
GM % = DIVIDE ( [Gross Margin], [Net Sales] )
Units Sold = SUM ( fact_sales[units] )
Promo Discount = SUM ( fact_sales[discount] )

Net Sales LY = CALCULATE ( [Net Sales], SAMEPERIODLASTYEAR ( dim_date[date] ) )
Sales Growth % = DIVIDE ( [Net Sales] - [Net Sales LY], [Net Sales LY] )
Gross Margin LY = CALCULATE ( [Gross Margin], SAMEPERIODLASTYEAR ( dim_date[date] ) )
GM % LY = DIVIDE ( [Gross Margin LY], [Net Sales LY] )
GM % Change pts = [GM %] - [GM % LY]

Margin Contribution % =
DIVIDE ( [Gross Margin], CALCULATE ( [Gross Margin], ALLSELECTED ( dim_product[category] ) ) )

Sales Share % =
DIVIDE ( [Net Sales], CALCULATE ( [Net Sales], ALLSELECTED ( dim_product[category] ) ) )

Promo Sales Share % =
DIVIDE ( CALCULATE ( [Net Sales], fact_sales[promo_flag] = 1 ), [Net Sales] )

Sales per Sq Ft = DIVIDE ( [Net Sales], SUM ( dim_store[sqft] ) )
```

### Supplier delivery

```DAX
Units Ordered = SUM ( fact_purchase_orders[qty_ordered] )
Units Delivered = SUM ( fact_purchase_orders[qty_delivered] )
Fill Rate % = DIVIDE ( [Units Delivered], [Units Ordered] )

PO Lines = COUNTROWS ( fact_purchase_orders )
OTIF % =
DIVIDE (
    COUNTROWS (
        FILTER (
            fact_purchase_orders,
            fact_purchase_orders[qty_delivered] = fact_purchase_orders[qty_ordered]
                && fact_purchase_orders[delivered_date] <= fact_purchase_orders[expected_date]
        )
    ),
    [PO Lines]
)

Late Line % =
DIVIDE (
    COUNTROWS ( FILTER ( fact_purchase_orders,
        fact_purchase_orders[delivered_date] > fact_purchase_orders[expected_date] ) ),
    [PO Lines]
)
```

### Stock and availability

```DAX
OOS Rate % =
DIVIDE (
    COUNTROWS ( FILTER ( fact_inventory, fact_inventory[closing_units] = 0 ) ),
    COUNTROWS ( fact_inventory )
)

Latest Week = CALCULATE ( MAX ( fact_inventory[week_start] ), REMOVEFILTERS ( dim_date ) )

Closing Units Latest =
VAR wk = [Latest Week]
RETURN CALCULATE ( SUM ( fact_inventory[closing_units] ), REMOVEFILTERS ( dim_date ), fact_inventory[week_start] = wk )

Closing Stock Value Latest =
VAR wk = [Latest Week]
RETURN CALCULATE ( SUM ( fact_inventory[closing_value_cost] ), REMOVEFILTERS ( dim_date ), fact_inventory[week_start] = wk )

Avg Weekly Units 8W =
VAR wk = [Latest Week]
RETURN
    CALCULATE (
        DIVIDE ( SUM ( fact_inventory[units_sold] ), 8 ),
        REMOVEFILTERS ( dim_date ),
        fact_inventory[week_start] > wk - 56,
        fact_inventory[week_start] <= wk
    )

Weeks of Cover = DIVIDE ( [Closing Units Latest], [Avg Weekly Units 8W] )

Stock Flag =
SWITCH (
    TRUE (),
    [Closing Units Latest] = 0, "OUT_OF_STOCK",
    [Avg Weekly Units 8W] = 0, "OVERSTOCK",
    [Weeks of Cover] > 8, "OVERSTOCK",
    [Weeks of Cover] < 1, "LOW_COVER",
    "OK"
)

Units per Store-Week 13W =
VAR wk = [Latest Week]
RETURN
    CALCULATE (
        DIVIDE ( SUM ( fact_inventory[units_sold] ), COUNTROWS ( fact_inventory ) ),
        REMOVEFILTERS ( dim_date ),
        fact_inventory[week_start] > wk - 91,
        fact_inventory[week_start] <= wk
    )

Is Slow Mover =
IF ( [Units per Store-Week 13W] < 1 && ( [Weeks of Cover] > 8 || [Avg Weekly Units 8W] = 0 ), 1, 0 )
```

`Stock Flag` and `Is Slow Mover` are evaluated per row of a table visual, so put them in a table with
`dim_store[store_name]` and `dim_product[sku_name]` (stock flag) or `dim_product[sku_name]` (slow mover).
The Python version computes slow-mover cover at chain level, so small differences are expected when
the visual is split by store.

### Supplier scorecard score

The score is a weighted average of percentile ranks across suppliers (fill rate 30%, OTIF 20%,
availability 20%, sales growth 15%, margin index vs category 15%).

```DAX
Availability % = 1 - [OOS Rate %]

Pct Rank Fill Rate =
DIVIDE ( RANKX ( ALL ( dim_supplier ), [Fill Rate %], , ASC ), COUNTROWS ( ALL ( dim_supplier ) ) )
-- repeat the pattern for OTIF %, Availability %, Sales Growth % and Margin Index

Category GM % = CALCULATE ( [GM %], ALLEXCEPT ( dim_product, dim_product[category] ) )
Margin Index = DIVIDE ( [GM %], [Category GM %] )

Supplier Score =
100 * ( 0.30 * [Pct Rank Fill Rate] + 0.20 * [Pct Rank OTIF] + 0.20 * [Pct Rank Availability]
      + 0.15 * [Pct Rank Sales Growth] + 0.15 * [Pct Rank Margin Index] )

Supplier Tier = SWITCH ( TRUE (), [Supplier Score] > 67, "A", [Supplier Score] > 40, "B", "C" )
```

RANKX handles ties slightly differently from pandas, so scores can differ by a point or two from
`outputs/supplier_scorecard.csv`. Set the page filter `dim_date[year] = 2025` so the inputs match.

## 4. Report pages

Add slicers in one row at the top of every page: **Year**, **Region**, **Store format**, **Category**.
Sync them across pages (View > Sync slicers).

1. **Executive Overview**
   - Cards: Net Sales, Sales Growth %, GM %, Fill Rate %, OTIF %, OOS Rate %
   - Line chart: Net Sales by `dim_date[month_name]`, legend `dim_date[year]`
   - Bar chart: Sales Growth % by `dim_store[store_name]`
2. **Category Review**
   - Scatter: x = Sales Growth %, y = GM %, size = Net Sales, details = `dim_product[category]`;
     add average lines (Analytics pane) to create the four quadrants
   - Clustered bar: Sales Share % and Margin Contribution % by category
   - Matrix: category rows, `dim_date[year_month]` columns, Net Sales values (the pivot view)
3. **Supplier Scorecard**
   - Scatter: x = Fill Rate %, y = OTIF %, size = Net Sales, legend = Supplier Tier (or colour by score)
   - Table: supplier_name, primary_category, Net Sales, Sales Growth %, GM %, Margin Index, Fill Rate %,
     OTIF %, OOS Rate %, Supplier Score, Supplier Tier. Conditional formatting: background colour scale on
     Supplier Score, red for Fill Rate % below 0.95
4. **Stock Health**
   - Matrix heatmap: `dim_store[store_name]` rows, category columns, OOS Rate % with a colour scale
   - Table of anomalies: store, SKU, Closing Units Latest, Avg Weekly Units 8W, Weeks of Cover, Stock Flag;
     visual filter Stock Flag is not "OK"
   - Table of slow movers: SKU, category, Units per Store-Week 13W, Closing Stock Value Latest; filter Is Slow Mover = 1

## 5. Check your numbers

With the year slicer on 2025 and no other filters, the cards should match `outputs/kpi_summary.csv`
(for example net sales, GM %, fill rate, OTIF and OOS rate). Save the file as
`powerbi/retail_dashboard.pbix` and add page screenshots to `docs/` for the README.
