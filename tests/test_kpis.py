import sqlite3

import numpy as np
import pandas as pd

from retail_dashboard.kpis import SCORE_WEIGHTS, build_scorecard, run_sql


def test_fill_rate_sql_matches_pandas(small_sim, small_db):
    with sqlite3.connect(small_db) as conn:
        sql = run_sql("04_supplier_fill_rate.sql", conn).set_index("supplier_id")
    po = small_sim.fact_purchase_orders
    po = po[po.order_date.dt.year == 2025]
    expected = po.groupby("supplier_id").apply(lambda d: d.qty_delivered.sum() / d.qty_ordered.sum())
    assert np.allclose(sql.loc[expected.index, "fill_rate"], expected.round(4), atol=1e-4)


def test_category_shares_sum_to_one(small_db):
    with sqlite3.connect(small_db) as conn:
        cat = run_sql("02_category_growth_margin.sql", conn)
    assert abs(cat.sales_share_2025.sum() - 1) < 0.01
    assert abs(cat.margin_contribution_2025.sum() - 1) < 0.01


def test_stock_flags_follow_cover_rules(small_db):
    with sqlite3.connect(small_db) as conn:
        st = run_sql("07_stock_cover_latest.sql", conn)
    assert (st.loc[st.stock_flag == "OUT_OF_STOCK", "closing_units"] == 0).all()
    over = st[(st.stock_flag == "OVERSTOCK") & st.weeks_cover.notna()]
    assert (over.weeks_cover > 7.95).all()
    ok = st[st.stock_flag == "OK"]
    assert ok.weeks_cover.between(0.95, 8.05).all()


def test_scorecard_weights_and_tiers():
    assert abs(sum(SCORE_WEIGHTS.values()) - 1) < 1e-9
    n = 9
    sales = pd.DataFrame({"supplier_id": range(n), "supplier_name": list("abcdefghi"), "primary_category": "X",
                          "sku_count": 1, "net_sales_2025": 1.0, "sales_growth": np.linspace(0, .1, n),
                          "gross_margin_pct_2025": .3, "margin_index_vs_category": np.linspace(.9, 1.1, n)})
    fill = pd.DataFrame({"supplier_id": range(n), "fill_rate": np.linspace(.8, .99, n), "otif": np.linspace(.6, .95, n),
                         "late_line_rate": .05, "avg_days_late": 7.0})
    avail = pd.DataFrame({"supplier_id": range(n), "oos_rate": np.linspace(.1, 0, n), "avg_stock_value_cost": 1.0})
    sc = build_scorecard(fill, sales, avail)
    # a supplier best on every metric must rank first and be tier A; worst must be tier C
    assert sc.iloc[0].supplier_id == n - 1 and sc.iloc[0].tier == "A"
    assert sc.iloc[-1].supplier_id == 0 and sc.iloc[-1].tier == "C"
    assert sc.loc[sc.fill_rate < .9, "fill_rate_flag"].eq("Below 90%: recovery plan").all()
