# Retail Sales & Supplier Performance Dashboard

**Power BI-ready data model, SQL KPIs, Excel scorecards, an interactive dashboard and a category review deck
for a supermarket chain, built on 1.8M rows of simulated transaction, inventory and purchase order data.**

`Python` `SQL (SQLite)` `Excel (openpyxl)` `Plotly` `Power BI (star schema + DAX guide)` `PowerPoint (python-pptx)`

> **About the data:** all data in this project is **simulated** by a seeded Python script
> (`src/retail_dashboard/generate_data.py`). It is designed to behave like real supermarket data
> (seasonality, promotions, supplier short-shipments, stock-outs, overstock) but it does not describe any real
> retailer, store or supplier. Store names are Hong Kong districts used for realism only.

## Business problem

A category or supply chain analyst at a supermarket chain needs to answer, every month:

1. Which categories, stores and suppliers are driving **sales growth** and **margin**?
2. Which suppliers are letting us down on **fill rate** and **on-time-in-full (OTIF)** delivery?
3. Where are we **out of stock**, where is cash tied up in **overstock**, and which lines are **slow movers**?
4. What are the biggest **growth opportunities** to take into the category review?

## What is in the repo

| Output | File |
|---|---|
| Interactive dashboard (4 tabs: Overview, Category, Supplier, Stock) | [`outputs/dashboard/retail_dashboard.html`](outputs/dashboard/retail_dashboard.html) |
| Excel workbook (KPI summary, supplier scorecard, pivots, anomaly lists, definitions) | [`outputs/excel/retail_kpi_workbook.xlsx`](outputs/excel/retail_kpi_workbook.xlsx) |
| Category review deck (9 slides, 4 growth opportunities) | [`outputs/deck/category_review_2025.pptx`](outputs/deck/category_review_2025.pptx) |
| SQL KPI queries (13 files) | [`sql/`](sql/) |
| Power BI star schema (CSV) + DAX measures and page layout | [`powerbi/`](powerbi/), [`POWERBI_GUIDE.md`](POWERBI_GUIDE.md) |
| Charts used below | [`outputs/charts/`](outputs/charts/) |

To view the dashboard, download the HTML file and open it in a browser (it loads Plotly from its CDN),
or open it through [htmlpreview](https://htmlpreview.github.io/?https://github.com/Pustak-007/retail-sales-supplier-dashboard/blob/main/outputs/dashboard/retail_dashboard.html).

**Note on Power BI:** the HTML dashboard is a stand-in so the work can be viewed without Power BI. The
`powerbi/` folder holds the star schema and [`POWERBI_GUIDE.md`](POWERBI_GUIDE.md) gives every relationship,
DAX measure and report page needed to build the `.pbix` in Power BI Desktop.

## Approach

```
generate_data.py  ->  CSV star schema (powerbi/data)  ->  SQLite (data/retail.db)
                                                           |
                                    sql/*.sql KPI queries  ->  kpis.py (scorecard, lost-sales estimate)
                                                           |
                       Excel workbook  |  PNG charts  |  Plotly dashboard  |  PowerPoint deck
```

### 1. Simulated data (seed 2024)

A week-by-week simulation of 12 stores (3 formats) x 250 SKUs (10 categories) x 30 suppliers over 2024 to 2025:

- **Demand** = SKU base rate x store size x category, store and SKU growth trends x seasonality
  (Chinese New Year, Mid-Autumn, Christmas, summer) x promotion uplift (price elasticity), with gamma-Poisson noise.
- **Inventory**: units sold = min(demand, stock available); unmet demand is lost; perishables write off part of
  leftover stock as waste.
- **Replenishment**: an order-up-to policy on an exponentially smoothed sales forecast, rounded to case packs.
  About 12% of ambient SKUs are deliberately over-ordered (to create overstock) and 8% are fading lines
  (to create slow movers).
- **Suppliers**: each supplier has its own probability of delivering a PO line in full and of delivering late;
  four suppliers are structurally weak. Short or late deliveries feed through to stock-outs.
- **Pricing**: list prices rose about 3% in 2025 and unit costs about 3.5%, squeezing margin slightly.

| Table | Grain | Rows |
|---|---|---|
| fact_sales | POS sales line: store x SKU x day | 1,323,776 |
| fact_inventory | store x SKU x week snapshot | 312,000 |
| fact_purchase_orders | PO line | 169,654 |
| fact_promotions, dim_date, dim_store, dim_product, dim_supplier | | small |

Total: **1,805,430 fact rows**. Samples of every table are in [`data/sample/`](data/sample/).

### 2. KPI definitions (SQL)

| KPI | Formula | Query |
|---|---|---|
| Sales growth | net sales 2025 / net sales 2024 - 1 | `02`, `03`, `05` |
| Gross margin % | (net sales - COGS) / net sales | `01`, `02` |
| Margin contribution | category gross margin / total gross margin | `02` |
| Fill rate | units delivered / units ordered | `04` |
| OTIF | PO lines delivered in full and on or before the expected date / PO lines | `04` |
| Out-of-stock rate | store-SKU-weeks ending with zero stock / all store-SKU-weeks | `06`, `10` |
| Weeks of cover | closing units / average weekly units sold over the last 8 weeks | `07` |
| Overstock flag | cover > 8 weeks, or stock with no sales in 8 weeks | `07` |
| Slow mover | < 1 unit per store per week over 13 weeks and > 8 weeks of chain cover | `08` |
| Like-for-like inflation | 2025 vs 2024 average price (or cost) per SKU, weighted by 2025 units | `13` |

### 3. Supplier scorecard

Each supplier gets a **0 to 100 score** from percentile ranks across suppliers: fill rate 30%, OTIF 20%,
availability (1 - OOS rate) 20%, sales growth 15%, and margin index vs its category 15% (so a produce supplier is
not penalised for produce margins). Tiers: **A** above 67 (grow), **B** 40 to 67 (maintain), **C** 40 or below
(review). A separate flag marks fill rate below 95% (watch) and below 90% (recovery plan).

### 4. Lost sales estimate

For each store-SKU-week ending at zero stock: lost units = max(0, average units sold in the prior 4 weeks - units
sold that week), valued at the SKU's average 2025 net price. Because the data is simulated, the true unmet demand
is known, which shows that this observable method is **conservative (about 2.6x too low)**: the prior weeks are
often also censored by stock-outs, and a weekly snapshot misses stock-outs that recover within the week.

## Key results (2025 vs 2024)

| Metric | Value |
|---|---|
| Net sales 2025 | HKD 54.98m (**+6.8%**) |
| Gross margin % | 26.4% (**-0.19 pts**; LFL unit cost +3.5% vs list price +3.0%) |
| Supplier fill rate / OTIF | 93.9% / 84.5% (target 95%) |
| Out-of-stock rate | 4.2% of store-SKU-weeks |
| Estimated sales lost to stock-outs | HKD 495k (conservative) |
| Excess stock above 8 weeks cover | HKD 507k at cost across 511 store-SKUs |
| Slow movers | 10 SKUs holding HKD 58k |
| Supplier tiers | A: 4, B: 20, C: 6; 4 suppliers below 90% fill rate |

![Monthly sales](outputs/charts/monthly_sales_trend.png)

Sales were ahead of 2024 in 11 of 12 months. February is the exception because Chinese New Year fell in
January in 2025 (February in 2024).

![Category growth vs margin](outputs/charts/category_growth_vs_margin.png)

**Fresh Produce (+14.1%, 31.5% GM)** and **Snacks & Confectionery (+9.2%, 28.1% GM)** sit in the top-right
quadrant: growing faster than the chain at above-average margin. Meat & Seafood (+11.0%) is the largest category
and the biggest margin contributor (20%). Household is the only category in decline (-2.0%).

![Margin contribution](outputs/charts/margin_contribution.png)

![Supplier scorecard](outputs/charts/supplier_scorecard.png)

Four suppliers deliver under 90% of ordered units with OTIF around 50 to 57%: Golden Supply (Beverages, 75.4%),
Peak Brands (Health & Beauty, 77.6%), Golden Foods (Meat & Seafood, 80.9%) and Eastern Fresh Co. (Bakery, 81.7%).

![OOS heatmap](outputs/charts/oos_heatmap.png)

Out-of-stocks are concentrated in perishables (Bakery, Meat & Seafood, Fresh Produce), which carry tight cover
targets and depend on weak suppliers. Part of the fresh "out of stock" signal is planned end-of-day sell-through,
which a weekly snapshot cannot separate from a true stock-out.

![Stock health](outputs/charts/stock_health.png)

Excess stock is the mirror image: it sits in ambient categories (Beverages, Household, Health & Beauty) where
some lines are over-ordered.

### Growth opportunities (from the category review deck)

1. **Fix fresh availability.** Perishable stock-outs cost an estimated HKD 485k in 2025; daily ordering and
   higher cover targets for Meat & Seafood and Bakery could recover about half.
2. **Supplier recovery plans** for the four suppliers below 90% fill rate (targets, penalties, second source).
3. **Free up working capital** by clearing HKD 507k of excess stock and reviewing 10 slow movers, then resetting
   reorder parameters on over-ordered lines.
4. **Back the winning categories** (Fresh Produce, Snacks & Confectionery) with the space freed by slow movers,
   and protect margin through cost negotiations with the largest suppliers.

## How to run

```bash
git clone https://github.com/Pustak-007/retail-sales-supplier-dashboard.git
cd retail-sales-supplier-dashboard
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python scripts/run_all.py      # about 40 seconds: data, SQLite, KPIs, Excel, charts, dashboard, deck
pytest -q                      # 9 tests
```

Run a single query against the database:

```bash
sqlite3 data/retail.db < sql/04_supplier_fill_rate.sql
```

## Project structure

```
retail-sales-supplier-dashboard/
├── src/retail_dashboard/
│   ├── config.py            paths, simulation size, KPI thresholds
│   ├── generate_data.py     seeded simulation of sales, inventory, POs, promotions
│   ├── build_db.py          CSV export + SQLite load with indexes
│   ├── kpis.py              runs the SQL, builds the supplier scorecard and lost-sales estimate
│   ├── excel_report.py      formatted Excel workbook (openpyxl)
│   ├── charts.py            PNG charts (matplotlib)
│   ├── dashboard.py         interactive Plotly HTML dashboard
│   └── deck.py              category review deck (python-pptx)
├── sql/                     13 KPI queries
├── scripts/run_all.py       end-to-end pipeline
├── tests/                   pytest: simulation integrity, SQL vs pandas, flag rules, scorecard
├── data/sample/             2,000-row samples of every table
├── powerbi/data/            star schema CSVs (large fact files regenerated, not committed)
├── outputs/                 charts, Excel, dashboard, deck, KPI CSVs
├── POWERBI_GUIDE.md         relationships, DAX measures and report pages for Power BI Desktop
└── requirements.txt
```

## Limitations

- **Simulated data.** Patterns are realistic by design, but the specific numbers say nothing about a real retailer.
  The simulation was built so that the analysis has something real to find (weak suppliers, over-ordered lines,
  fading SKUs, cost inflation); the findings above were then measured with the SQL, not assumed.
- **Weekly inventory grain.** Out-of-stocks are measured from end-of-week stock, which overstates fresh
  stock-outs (planned sell-through) and misses short intra-week gaps.
- **Lost sales are estimated** from observable sales only and are conservative.
- **Promotion uplift in the dashboard is naive** (promo vs non-promo weeks, no control for seasonality or
  selection). The companion project
  [promotion-marketing-mix-model](https://github.com/Pustak-007/promotion-marketing-mix-model) models promotion
  effects properly.
- The Power BI `.pbix` file is built from `POWERBI_GUIDE.md`; the HTML dashboard shows the same design.

## License

MIT
