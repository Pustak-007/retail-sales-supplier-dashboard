import numpy as np
import pandas as pd

from retail_dashboard.generate_data import simulate


def test_reproducible_with_seed():
    a = simulate(seed=11, n_weeks=6)
    b = simulate(seed=11, n_weeks=6)
    pd.testing.assert_frame_equal(a.fact_sales, b.fact_sales)


def test_inventory_balance(small_sim):
    inv = small_sim.fact_inventory
    lhs = inv.opening_units + inv.received_units - inv.units_sold - inv.waste_units
    assert (lhs == inv.closing_units).all()
    assert (inv.closing_units >= 0).all()


def test_sales_lines_match_inventory_units(small_sim):
    fs = small_sim.fact_sales.copy()
    fs["week_start"] = fs.date - pd.to_timedelta(fs.date.dt.dayofweek, unit="D")
    weekly = fs.groupby(["week_start", "store_id", "sku_id"]).units.sum()
    inv = small_sim.fact_inventory.set_index(["week_start", "store_id", "sku_id"]).units_sold
    inv = inv[inv > 0]
    assert weekly.sort_index().equals(inv.sort_index())


def test_money_columns_consistent(small_sim):
    fs = small_sim.fact_sales
    assert np.allclose(fs.gross_sales - fs.discount, fs.net_sales, atol=0.02)
    assert (fs.cogs > 0).all() and (fs.net_sales > 0).all()
    assert set(fs.promo_flag.unique()) <= {0, 1}


def test_deliveries_never_exceed_orders(small_sim):
    po = small_sim.fact_purchase_orders
    assert (po.qty_delivered <= po.qty_ordered).all()
    assert (po.qty_delivered >= 0).all()
