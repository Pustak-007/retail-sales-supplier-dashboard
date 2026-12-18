"""Run the SQL KPI queries and derive the supplier scorecard and headline KPIs."""
from __future__ import annotations

import sqlite3
from dataclasses import dataclass

import numpy as np
import pandas as pd

from . import config

# Supplier scorecard weights (sum to 1). Delivery reliability is weighted highest because
# it is what the retailer can act on with the supplier directly.
SCORE_WEIGHTS = {
    "fill_rate": 0.30,
    "otif": 0.20,
    "availability": 0.20,
    "sales_growth": 0.15,
    "margin_index_vs_category": 0.15,
}
FILL_RATE_TARGET = 0.95
FILL_RATE_FLOOR = 0.90


def run_sql(name: str, conn: sqlite3.Connection) -> pd.DataFrame:
    sql = (config.SQL_DIR / name).read_text()
    return pd.read_sql_query(sql, conn)


@dataclass
class KPIResults:
    sales_by_year: pd.DataFrame
    category: pd.DataFrame
    store: pd.DataFrame
    scorecard: pd.DataFrame
    stock_latest: pd.DataFrame
    slow_movers: pd.DataFrame
    monthly_category: pd.DataFrame
    oos_store_category: pd.DataFrame
    promo_uplift: pd.DataFrame
    store_category: pd.DataFrame
    lost_sales: pd.DataFrame
    headline: pd.DataFrame


def build_scorecard(fill: pd.DataFrame, sales: pd.DataFrame, avail: pd.DataFrame) -> pd.DataFrame:
    sc = sales.merge(fill, on="supplier_id").merge(avail, on="supplier_id")
    sc["availability"] = 1 - sc["oos_rate"]
    # percentile rank of each metric across suppliers (higher is better), then weighted sum
    score = np.zeros(len(sc))
    for col, w in SCORE_WEIGHTS.items():
        score += w * sc[col].rank(pct=True)
    sc["score"] = (100 * score).round(1)
    sc["tier"] = pd.cut(sc["score"], [-1, 40, 67, 101], labels=["C", "B", "A"]).astype(str)
    action = np.where(sc["tier"] == "A", "Grow: joint business plan",
                      np.where(sc["tier"] == "B", "Maintain: monitor monthly", "Review: improvement plan"))
    sc["action"] = action
    sc["fill_rate_flag"] = np.where(sc["fill_rate"] < FILL_RATE_FLOOR, "Below 90%: recovery plan",
                                    np.where(sc["fill_rate"] < FILL_RATE_TARGET, "90-95%: watch", "On target"))
    cols = ["supplier_id", "supplier_name", "primary_category", "sku_count", "net_sales_2025", "sales_growth",
            "gross_margin_pct_2025", "margin_index_vs_category", "fill_rate", "otif", "late_line_rate",
            "avg_days_late", "oos_rate", "avg_stock_value_cost", "score", "tier", "action", "fill_rate_flag"]
    return sc[cols].sort_values("score", ascending=False).reset_index(drop=True)


def estimate_lost_sales(conn: sqlite3.Connection) -> pd.DataFrame:
    """Estimate sales lost to stock-outs in 2025 from observable data only.

    For each store-SKU-week that ends with zero stock, lost units = max(0, average units sold in the
    previous 4 weeks - units sold this week). Valued at the SKU's average 2025 net price.
    The simulation also records the true unmet demand, so the estimate can be checked against it.
    """
    inv = pd.read_sql_query(
        "SELECT i.week_start, i.store_id, i.sku_id, i.units_sold, i.closing_units, i.sim_lost_demand_units, "
        "p.category FROM fact_inventory i JOIN dim_product p ON p.sku_id = i.sku_id", conn)
    price = pd.read_sql_query(
        "SELECT sku_id, SUM(net_sales) / SUM(units) AS avg_price FROM fact_sales "
        "WHERE substr(date,1,4) = '2025' GROUP BY sku_id", conn)
    inv = inv.sort_values(["store_id", "sku_id", "week_start"])
    inv["baseline"] = (inv.groupby(["store_id", "sku_id"])["units_sold"]
                       .transform(lambda s: s.shift(1).rolling(4, min_periods=2).mean()))
    inv = inv[inv.week_start.str.startswith("2025")]
    oos = inv[inv.closing_units == 0].copy()
    oos["est_lost_units"] = (oos["baseline"] - oos["units_sold"]).clip(lower=0).fillna(0)
    oos = oos.merge(price, on="sku_id")
    oos["est_lost_sales"] = oos["est_lost_units"] * oos["avg_price"]
    inv = inv.merge(price, on="sku_id")
    inv["true_lost_sales"] = inv["sim_lost_demand_units"] * inv["avg_price"]
    out = (oos.groupby("category")
              .agg(oos_store_sku_weeks=("sku_id", "size"), est_lost_units=("est_lost_units", "sum"),
                   est_lost_sales=("est_lost_sales", "sum"))
              .join(inv.groupby("category")["true_lost_sales"].sum().rename("simulated_true_lost_sales"))
              .reset_index()
              .sort_values("est_lost_sales", ascending=False))
    return out.round(1)


def compute_all(db_path=config.DB_PATH) -> KPIResults:
    with sqlite3.connect(db_path) as conn:
        by_year = run_sql("01_sales_by_year.sql", conn)
        category = run_sql("02_category_growth_margin.sql", conn)
        store = run_sql("03_store_growth.sql", conn)
        fill = run_sql("04_supplier_fill_rate.sql", conn)
        sup_sales = run_sql("05_supplier_sales.sql", conn)
        avail = run_sql("06_supplier_availability.sql", conn)
        stock = run_sql("07_stock_cover_latest.sql", conn)
        slow = run_sql("08_slow_movers.sql", conn)
        monthly = run_sql("09_monthly_category_sales.sql", conn)
        oos_sc = run_sql("10_oos_store_category.sql", conn)
        promo = run_sql("11_promo_uplift.sql", conn)
        store_cat = run_sql("12_store_category_sales.sql", conn)
        infl = run_sql("13_price_cost_inflation.sql", conn).iloc[0]
        lost = estimate_lost_sales(conn)
        po_tot = pd.read_sql_query(
            "SELECT 1.0*SUM(qty_delivered)/SUM(qty_ordered) AS fill_rate, "
            "AVG(CASE WHEN qty_delivered=qty_ordered AND delivered_date<=expected_date THEN 1.0 ELSE 0 END) AS otif "
            "FROM fact_purchase_orders WHERE substr(order_date,1,4)='2025'", conn).iloc[0]
        oos_tot = pd.read_sql_query(
            "SELECT AVG(CASE WHEN closing_units=0 THEN 1.0 ELSE 0 END) AS oos FROM fact_inventory "
            "WHERE substr(week_start,1,4)='2025'", conn).iloc[0, 0]
        n_rows = sum(pd.read_sql_query(f"SELECT COUNT(*) FROM {t}", conn).iloc[0, 0]
                     for t in ["fact_sales", "fact_inventory", "fact_purchase_orders"])

    scorecard = build_scorecard(fill, sup_sales, avail)
    y24, y25 = by_year.set_index("year").loc["2024"], by_year.set_index("year").loc["2025"]
    flags = stock["stock_flag"].value_counts()
    unit_cost = stock.closing_value_cost / stock.closing_units.where(stock.closing_units > 0)
    excess_units = (stock.closing_units - config.OVERSTOCK_COVER_WEEKS * stock.avg_weekly_units_8w).clip(lower=0)
    stock["excess_value_cost"] = (excess_units * unit_cost).where(stock.stock_flag == "OVERSTOCK", 0).fillna(0).round(2)
    headline = pd.DataFrame([
        ("Net sales 2025 (HKD)", y25.net_sales, "SUM(net_sales) for 2025"),
        ("Net sales growth vs 2024", y25.net_sales / y24.net_sales - 1, "2025 / 2024 - 1"),
        ("Gross margin 2025 (HKD)", y25.gross_margin, "SUM(net_sales - cogs)"),
        ("Gross margin % 2025", y25.gross_margin_pct, "gross margin / net sales"),
        ("Gross margin % change (pts)", y25.gross_margin_pct - y24.gross_margin_pct, "2025 GM% - 2024 GM%"),
        ("Like-for-like list price inflation", infl.lfl_price_inflation, "2025 vs 2024 avg list price, 2025 unit weights"),
        ("Like-for-like unit cost inflation", infl.lfl_cost_inflation, "2025 vs 2024 avg unit cost, 2025 unit weights"),
        ("Promo share of sales 2025", y25.promo_sales_share, "promoted net sales / net sales"),
        ("Supplier fill rate 2025", po_tot.fill_rate, "units delivered / units ordered"),
        ("Supplier OTIF 2025", po_tot.otif, "PO lines in full and on time / PO lines"),
        ("Out-of-stock rate 2025", oos_tot, "store-SKU-weeks closing at zero / all store-SKU-weeks"),
        ("Estimated lost sales to OOS 2025 (HKD)", lost.est_lost_sales.sum(), "see estimate_lost_sales()"),
        ("Overstocked store-SKUs (latest week)", flags.get("OVERSTOCK", 0), "weeks cover > 8"),
        ("Excess stock above 8 weeks cover (HKD at cost)", stock.excess_value_cost.sum(),
         "overstocked units above 8 weeks of sales x unit cost"),
        ("Out-of-stock store-SKUs (latest week)", flags.get("OUT_OF_STOCK", 0), "closing stock = 0"),
        ("Slow-moving SKUs", len(slow), "< 1 unit/store/week (13w) and > 8 weeks cover"),
        ("Slow-mover stock at cost (HKD)", slow.closing_value_cost.sum(), "closing stock value of slow movers"),
        ("Rows in fact tables", n_rows, "sales lines + inventory snapshots + PO lines"),
    ], columns=["kpi", "value", "definition"])
    return KPIResults(by_year, category, store, scorecard, stock, slow, monthly, oos_sc, promo, store_cat, lost, headline)
