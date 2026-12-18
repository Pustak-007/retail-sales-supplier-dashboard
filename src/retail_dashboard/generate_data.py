"""Seeded simulation of a supermarket chain: sales, inventory, purchase orders and promotions.

The simulation runs week by week for every store x SKU pair:

1. Customer demand = base rate x store size x growth trends x seasonality x promotion uplift,
   drawn from an over-dispersed Poisson (gamma-Poisson) distribution.
2. Units sold = min(demand, stock available). Unmet demand is lost (a stock-out).
3. Perishable categories write off part of their leftover stock as waste.
4. At week end the store orders up to a target stock position (forecast x cover target),
   rounded up to the supplier case pack. Some SKUs are deliberately over-ordered.
5. Each supplier delivers in full with a supplier-specific probability, otherwise short,
   and sometimes a week late. Deliveries are received at the start of the following week.
6. Weekly units sold are split into days to produce POS sales lines (store x SKU x day).

Everything is driven by a single seed so the output is fully reproducible.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from . import config

CATEGORIES = [
    # name, gross margin at list price, price range (HKD), median weekly units per store,
    # annual demand growth, cover target (weeks), case pack, weekly waste rate of leftover stock,
    # promo price elasticity, example product names
    dict(name="Fresh Produce", margin=0.34, price=(8, 45), rate=14, growth=0.07, cover=1.0, case=6, waste=0.30,
         elast=1.8, items=["Bananas", "Apples", "Broccoli", "Tomatoes", "Choi Sum", "Carrots", "Oranges", "Grapes"]),
    dict(name="Meat & Seafood", margin=0.27, price=(30, 160), rate=7, growth=0.04, cover=1.0, case=6, waste=0.25,
         elast=2.0, items=["Pork Belly", "Chicken Wings", "Beef Mince", "Salmon Fillet", "Prawns", "Chicken Thigh"]),
    dict(name="Dairy & Chilled", margin=0.25, price=(12, 60), rate=12, growth=0.03, cover=1.2, case=12, waste=0.12,
         elast=2.2, items=["Fresh Milk", "Yoghurt", "Cheese Slices", "Butter", "Tofu", "Eggs", "Soy Milk"]),
    dict(name="Bakery", margin=0.38, price=(10, 40), rate=9, growth=0.02, cover=0.9, case=6, waste=0.40,
         elast=1.6, items=["White Bread", "Wholemeal Bread", "Croissants", "Egg Tarts", "Buns", "Cake Slice"]),
    dict(name="Frozen", margin=0.26, price=(18, 70), rate=6, growth=0.01, cover=2.5, case=12, waste=0.0,
         elast=2.4, items=["Dumplings", "Ice Cream", "Frozen Pizza", "Fish Balls", "Frozen Veg", "Spring Rolls"]),
    dict(name="Grocery (Ambient)", margin=0.21, price=(8, 80), rate=10, growth=0.00, cover=3.0, case=24, waste=0.0,
         elast=2.0, items=["Jasmine Rice", "Instant Noodles", "Soy Sauce", "Cooking Oil", "Pasta", "Canned Tuna", "Cereal"]),
    dict(name="Snacks & Confectionery", margin=0.30, price=(8, 50), rate=9, growth=0.05, cover=3.0, case=24, waste=0.0,
         elast=2.6, items=["Potato Chips", "Chocolate Bar", "Biscuits", "Seaweed Snack", "Gummies", "Crackers"]),
    dict(name="Beverages", margin=0.24, price=(6, 60), rate=16, growth=0.04, cover=2.5, case=24, waste=0.0,
         elast=2.5, items=["Bottled Water", "Lemon Tea", "Cola", "Orange Juice", "Coffee Can", "Sports Drink"]),
    dict(name="Household", margin=0.28, price=(15, 90), rate=5, growth=-0.02, cover=4.0, case=12, waste=0.0,
         elast=1.9, items=["Dish Soap", "Laundry Liquid", "Toilet Roll", "Kitchen Towel", "Bin Bags", "Cleaner Spray"]),
    dict(name="Health & Beauty", margin=0.36, price=(20, 120), rate=4, growth=0.11, cover=5.0, case=6, waste=0.0,
         elast=2.8, items=["Shampoo", "Toothpaste", "Body Wash", "Face Mask", "Hand Cream", "Vitamins"]),
]

STORES = [
    # name, district, region, format
    ("Kowloon Bay", "Kwun Tong", "Kowloon", "Superstore"),
    ("Mong Kok", "Yau Tsim Mong", "Kowloon", "Supermarket"),
    ("Tsuen Wan", "Tsuen Wan", "New Territories", "Superstore"),
    ("Sha Tin", "Sha Tin", "New Territories", "Supermarket"),
    ("Causeway Bay", "Wan Chai", "Hong Kong Island", "Supermarket"),
    ("Tseung Kwan O", "Sai Kung", "New Territories", "Supermarket"),
    ("Yuen Long", "Yuen Long", "New Territories", "Superstore"),
    ("Tuen Mun", "Tuen Mun", "New Territories", "Supermarket"),
    ("Aberdeen", "Southern", "Hong Kong Island", "Supermarket"),
    ("Tai Po", "Tai Po", "New Territories", "Express"),
    ("Sheung Wan", "Central & Western", "Hong Kong Island", "Express"),
    ("Hung Hom", "Kowloon City", "Kowloon", "Express"),
]
FORMAT_SIZE = {"Superstore": 1.6, "Supermarket": 1.0, "Express": 0.55}
FORMAT_SQFT = {"Superstore": 32000, "Supermarket": 15000, "Express": 5000}
# Day-of-week sales shares (Mon..Sun)
DOW_WEIGHTS = {
    "Superstore": [0.125, 0.125, 0.130, 0.135, 0.150, 0.180, 0.155],
    "Supermarket": [0.135, 0.135, 0.135, 0.140, 0.150, 0.160, 0.145],
    "Express": [0.155, 0.155, 0.155, 0.155, 0.150, 0.120, 0.110],
}
SUPPLIER_WORDS_A = ["Harbour", "Pearl River", "Golden", "Lion Rock", "Jade", "Pacific", "Victoria", "Eastern",
                    "Lantau", "Silvermine", "Orient", "Kowloon", "Sunrise", "Bauhinia", "Peak"]
SUPPLIER_WORDS_B = ["Foods", "Trading", "Distribution", "Fresh Co.", "Brands", "Supply", "Imports", "Group"]
PACK_SIZES = ["Small", "Regular", "Large", "Family Pack", "Twin Pack", "Value Pack"]

# CNY, Mid-Autumn and Christmas week starts drive seasonal peaks
CNY = [pd.Timestamp("2024-02-10"), pd.Timestamp("2025-01-29")]
MID_AUTUMN = [pd.Timestamp("2024-09-17"), pd.Timestamp("2025-10-06")]


@dataclass
class SimulationResult:
    dim_date: pd.DataFrame
    dim_store: pd.DataFrame
    dim_supplier: pd.DataFrame
    dim_product: pd.DataFrame
    fact_sales: pd.DataFrame
    fact_inventory: pd.DataFrame
    fact_purchase_orders: pd.DataFrame
    fact_promotions: pd.DataFrame


def _seasonality(week_starts: pd.DatetimeIndex) -> np.ndarray:
    """Return a (weeks x categories) multiplier matrix."""
    n_w, n_c = len(week_starts), len(CATEGORIES)
    s = np.ones((n_w, n_c))
    woy = week_starts.isocalendar().week.to_numpy().astype(float)
    names = [c["name"] for c in CATEGORIES]
    idx = {n: i for i, n in enumerate(names)}

    def bump(dates, weeks_before, lift, cats):
        for d in dates:
            for j, ws in enumerate(week_starts):
                gap = (d - ws).days
                if 0 <= gap < 7 * weeks_before:
                    for c in cats:
                        s[j, idx[c]] *= 1 + lift

    bump(CNY, 2, 0.35, ["Fresh Produce", "Meat & Seafood", "Grocery (Ambient)", "Snacks & Confectionery", "Beverages"])
    bump(MID_AUTUMN, 2, 0.60, ["Bakery"])
    bump(MID_AUTUMN, 2, 0.15, ["Fresh Produce", "Beverages"])
    xmas = (woy >= 50)
    for c in ["Snacks & Confectionery", "Beverages", "Bakery", "Meat & Seafood"]:
        s[xmas, idx[c]] *= 1.25
    summer = 1 + 0.18 * np.cos(2 * np.pi * (woy - 30) / 52)
    for c in ["Beverages", "Frozen"]:
        s[:, idx[c]] *= summer
    return s


def simulate(seed: int = config.SEED, n_weeks: int = config.N_WEEKS) -> SimulationResult:
    rng = np.random.default_rng(seed)
    start = pd.Timestamp(config.START_DATE)
    week_starts = pd.date_range(start, periods=n_weeks, freq="7D")
    dates = pd.date_range(start, periods=n_weeks * 7, freq="D")

    # ---------------- stores ----------------
    n_s = len(STORES)
    dim_store = pd.DataFrame(STORES, columns=["store_name", "district", "region", "format"])
    dim_store.insert(0, "store_id", [f"S{i + 1:02d}" for i in range(n_s)])
    dim_store["sqft"] = dim_store["format"].map(FORMAT_SQFT)
    store_size = dim_store["format"].map(FORMAT_SIZE).to_numpy() * rng.uniform(0.85, 1.15, n_s)
    store_growth = rng.normal(0.03, 0.025, n_s)
    store_growth[dim_store.index[dim_store.store_name == "Tseung Kwan O"][0]] = 0.12   # new housing estates nearby
    store_growth[dim_store.index[dim_store.store_name == "Causeway Bay"][0]] = -0.07   # new competitor opened
    dim_store["sim_annual_growth"] = store_growth.round(3)

    # ---------------- suppliers ----------------
    n_c = len(CATEGORIES)
    n_sup = n_c * config.SUPPLIERS_PER_CATEGORY
    names = set()
    sup_names = []
    while len(sup_names) < n_sup:
        nm = f"{rng.choice(SUPPLIER_WORDS_A)} {rng.choice(SUPPLIER_WORDS_B)}"
        if nm not in names:
            names.add(nm)
            sup_names.append(nm)
    sup_cat = np.repeat(np.arange(n_c), config.SUPPLIERS_PER_CATEGORY)
    p_full = rng.uniform(0.90, 0.985, n_sup)          # probability a PO line is delivered in full
    p_late = rng.uniform(0.02, 0.08, n_sup)          # probability a PO line arrives a week late
    poor = rng.choice(n_sup, 4, replace=False)       # a few structurally weak suppliers
    p_full[poor] = rng.uniform(0.60, 0.75, len(poor))
    p_late[poor] = rng.uniform(0.15, 0.25, len(poor))
    lead_days = rng.integers(1, 4, n_sup)
    dim_supplier = pd.DataFrame({
        "supplier_id": [f"SUP{i + 1:03d}" for i in range(n_sup)],
        "supplier_name": sup_names,
        "primary_category": [CATEGORIES[c]["name"] for c in sup_cat],
        "contract_lead_days": lead_days,
        "payment_terms_days": rng.choice([30, 45, 60], n_sup),
    })

    # ---------------- products ----------------
    rows = []
    for ci, c in enumerate(CATEGORIES):
        sups = np.where(sup_cat == ci)[0]
        shares = rng.dirichlet([4, 2.5, 1.5])
        for j in range(config.SKUS_PER_CATEGORY):
            sup = sups[j] if j < len(sups) else rng.choice(sups, p=shares)  # every supplier gets SKUs
            item = c["items"][j % len(c["items"])]
            pack = PACK_SIZES[(j // len(c["items"])) % len(PACK_SIZES)]
            lo, hi = c["price"]
            price = float(np.exp(rng.uniform(np.log(lo), np.log(hi))))
            rows.append(dict(category=c["name"], cat_idx=ci, sup_idx=sup,
                             sku_name=f"{item} {pack}", list_price=round(price, 1),
                             margin=float(np.clip(c["margin"] + rng.normal(0, 0.03), 0.08, 0.6))))
    prod = pd.DataFrame(rows)
    n_k = len(prod)
    prod.insert(0, "sku_id", [f"P{i + 1:04d}" for i in range(n_k)])
    cat_idx = prod.cat_idx.to_numpy()
    rate_med = np.array([CATEGORIES[c]["rate"] for c in cat_idx], dtype=float)
    price_rel = prod.list_price / prod.groupby("category").list_price.transform("median")
    base_rate = rate_med * rng.lognormal(0, 0.7, n_k) * price_rel.to_numpy() ** -0.5
    sku_trend = rng.normal(0.0, 0.08, n_k)
    declining = rng.random(n_k) < 0.08                      # fading lines that become slow movers
    sku_trend[declining] = rng.uniform(-0.65, -0.45, declining.sum())
    base_rate[declining] *= 0.6
    perishable = np.array([CATEGORIES[c]["waste"] > 0 for c in cat_idx])
    over_order = np.ones(n_k)
    oo = (~perishable) & (rng.random(n_k) < 0.12)          # buyer over-orders these lines
    over_order[oo] = rng.uniform(2.5, 4.0, oo.sum())
    cover = np.array([CATEGORIES[c]["cover"] for c in cat_idx])
    case = np.array([CATEGORIES[c]["case"] for c in cat_idx])
    waste_rate = np.array([CATEGORIES[c]["waste"] for c in cat_idx])
    elast = np.array([CATEGORIES[c]["elast"] for c in cat_idx]) * rng.uniform(0.8, 1.2, n_k)
    cat_growth = np.array([CATEGORIES[c]["growth"] for c in cat_idx])
    unit_cost = prod.list_price.to_numpy() * (1 - prod.margin.to_numpy())

    dim_product = pd.DataFrame({
        "sku_id": prod.sku_id,
        "sku_name": prod.sku_name,
        "category": prod.category,
        "supplier_id": dim_supplier.supplier_id.to_numpy()[prod.sup_idx.to_numpy()],
        "case_pack": case,
        "list_price_2024": prod.list_price.round(2),
        "unit_cost_2024": unit_cost.round(2),
        "perishable": perishable,
        "sim_declining_line": declining,
        "sim_over_ordered": oo,
    })

    # ---------------- promotions (chain-wide, by SKU-week) ----------------
    promo_prop = rng.uniform(0.02, 0.14, n_k)
    promo_on = rng.random((n_weeks, n_k)) < promo_prop
    promo_depth = np.where(promo_on, rng.choice([0.10, 0.15, 0.20, 0.25, 0.30], (n_weeks, n_k)), 0.0)
    uplift = (1 - promo_depth) ** (-elast)

    season = _seasonality(week_starts)[:, cat_idx]           # (weeks, skus)
    years = (np.arange(n_weeks) / 52.0)
    year2 = (week_starts.year == 2025)
    price_index = np.where(year2, 1.03, 1.0)                 # list price increase in 2025
    cost_index = np.where(year2, 1.035, 1.0)                 # supplier cost increase in 2025
    dow = np.array([DOW_WEIGHTS[f] for f in dim_store.format])

    # ---------------- weekly simulation ----------------
    on_hand = np.ceil(base_rate[None, :] * store_size[:, None] * (cover + 1)).astype(np.int64)
    forecast = base_rate[None, :] * store_size[:, None]
    arrivals = np.zeros((n_weeks + 3, n_s, n_k), dtype=np.int64)
    sales_parts, inv_parts, po_parts = [], [], []
    sup_of_sku = prod.sup_idx.to_numpy()
    po_counter = 0

    for t in range(n_weeks):
        growth = (1 + cat_growth) ** years[t] * (1 + sku_trend) ** years[t]
        mu = (base_rate * growth * season[t] * uplift[t])[None, :] * store_size[:, None] \
            * ((1 + store_growth) ** years[t])[:, None]
        demand = rng.poisson(mu * rng.gamma(6.0, 1 / 6.0, mu.shape))
        opening = on_hand
        received = arrivals[t]
        available = opening + received
        sold = np.minimum(demand, available)
        lost = demand - sold
        leftover = available - sold
        waste = rng.binomial(leftover, waste_rate[None, :].repeat(n_s, 0))
        closing = leftover - waste
        oos = (closing == 0) & (lost > 0)

        # forecast update (sales are censored when out of stock, so inflate those weeks)
        signal = np.where(oos, sold * 1.25 + 1, sold)
        forecast = 0.7 * forecast + 0.3 * signal
        # order-up-to for next week, buyer anticipates 70% of next week's promo uplift
        nxt = min(t + 1, n_weeks - 1)
        promo_adj = 1 + 0.7 * (uplift[nxt] - 1)
        target = forecast * promo_adj[None, :] * (cover + 1)[None, :] * over_order[None, :]
        on_order = arrivals[t + 1]
        need = target - closing - on_order
        order = np.where(need > 0, np.ceil(need / case[None, :]) * case[None, :], 0).astype(np.int64)

        if t < n_weeks - 1:
            sidx, kidx = np.nonzero(order)
            q = order[sidx, kidx]
            sup = sup_of_sku[kidx]
            full = rng.random(len(q)) < p_full[sup]
            frac = np.where(full, 1.0, rng.uniform(0.25, 0.95, len(q)))
            cs = case[kidx]
            delivered = np.where(full, q, np.floor(q * frac / cs) * cs).astype(np.int64)
            late = rng.random(len(q)) < p_late[sup]
            arr_week = t + 1 + late
            np.add.at(arrivals, (arr_week, sidx, kidx), delivered)
            order_date = week_starts[t] + pd.Timedelta(days=6)
            exp_date = order_date + pd.to_timedelta(lead_days[sup], unit="D")
            del_date = exp_date + pd.to_timedelta(np.where(late, 7 + rng.integers(0, 3, len(q)), 0), unit="D")
            n_po = len(q)
            po_parts.append(pd.DataFrame({
                "po_line_id": np.arange(po_counter, po_counter + n_po) + 1,
                "order_date": order_date,
                "expected_date": exp_date,
                "delivered_date": del_date.where(delivered > 0, pd.NaT),
                "store_id": dim_store.store_id.to_numpy()[sidx],
                "sku_id": prod.sku_id.to_numpy()[kidx],
                "supplier_id": dim_supplier.supplier_id.to_numpy()[sup],
                "qty_ordered": q,
                "qty_delivered": delivered,
            }))
            po_counter += n_po

        # inventory snapshot
        price_t = prod.list_price.to_numpy() * price_index[t]
        cost_t = unit_cost * cost_index[t]
        ss, kk = np.meshgrid(np.arange(n_s), np.arange(n_k), indexing="ij")
        inv_parts.append(pd.DataFrame({
            "week_start": week_starts[t],
            "store_id": dim_store.store_id.to_numpy()[ss.ravel()],
            "sku_id": prod.sku_id.to_numpy()[kk.ravel()],
            "opening_units": opening.ravel(),
            "received_units": received.ravel(),
            "units_sold": sold.ravel(),
            "waste_units": waste.ravel(),
            "closing_units": closing.ravel(),
            "closing_value_cost": (closing * cost_t[None, :]).ravel().round(2),
            "sim_lost_demand_units": lost.ravel(),
        }))

        # split weekly sales into days -> POS sales lines
        daily = np.stack([rng.multinomial(sold[s], dow[s]) for s in range(n_s)])  # (stores, skus, 7)
        s_i, k_i, d_i = np.nonzero(daily)
        units = daily[s_i, k_i, d_i]
        depth = promo_depth[t, k_i]
        gross = units * price_t[k_i]
        disc = gross * depth
        sales_parts.append(pd.DataFrame({
            "date": week_starts[t] + pd.to_timedelta(d_i, unit="D"),
            "store_id": dim_store.store_id.to_numpy()[s_i],
            "sku_id": prod.sku_id.to_numpy()[k_i],
            "units": units,
            "gross_sales": gross.round(2),
            "discount": disc.round(2),
            "net_sales": (gross - disc).round(2),
            "cogs": (units * cost_t[k_i]).round(2),
            "promo_flag": (depth > 0).astype(np.int8),
        }))
        on_hand = closing

    fact_sales = pd.concat(sales_parts, ignore_index=True).sort_values(["date", "store_id", "sku_id"])
    fact_sales.insert(0, "sales_line_id", np.arange(1, len(fact_sales) + 1))
    fact_inventory = pd.concat(inv_parts, ignore_index=True)
    fact_po = pd.concat(po_parts, ignore_index=True)

    pw, pk = np.nonzero(promo_on)
    fact_promotions = pd.DataFrame({
        "week_start": week_starts[pw],
        "sku_id": prod.sku_id.to_numpy()[pk],
        "discount_pct": promo_depth[pw, pk],
    })

    dim_date = pd.DataFrame({"date": dates})
    dim_date["week_start"] = dim_date.date - pd.to_timedelta(dim_date.date.dt.dayofweek, unit="D")
    dim_date["year"] = dim_date.date.dt.year
    dim_date["quarter"] = dim_date.date.dt.quarter
    dim_date["month"] = dim_date.date.dt.month
    dim_date["month_name"] = dim_date.date.dt.strftime("%b")
    dim_date["year_month"] = dim_date.date.dt.strftime("%Y-%m")
    dim_date["iso_week"] = dim_date.date.dt.isocalendar().week.astype(int)
    dim_date["day_name"] = dim_date.date.dt.day_name()
    dim_date["is_weekend"] = dim_date.date.dt.dayofweek >= 5

    return SimulationResult(dim_date, dim_store, dim_supplier, dim_product,
                            fact_sales, fact_inventory, fact_po, fact_promotions)
