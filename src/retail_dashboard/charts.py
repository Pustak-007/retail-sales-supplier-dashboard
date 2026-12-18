"""Static PNG charts for the README and the category review deck."""
from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from . import config  # noqa: E402
from .kpis import KPIResults  # noqa: E402

C1, C2, C3 = config.PALETTE[0], config.PALETTE[1], config.PALETTE[2]
TIER_COLORS = {"A": config.PALETTE[2], "B": config.PALETTE[0], "C": config.PALETTE[1]}

plt.rcParams.update({
    "figure.dpi": 110, "savefig.dpi": 150, "font.size": 10,
    "axes.edgecolor": "#cccccc", "axes.labelcolor": config.TEXT_2, "axes.titleweight": "bold",
    "axes.titlesize": 12, "axes.titlelocation": "left", "axes.titlecolor": config.TEXT,
    "xtick.color": config.TEXT_2, "ytick.color": config.TEXT_2,
    "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.color": "#ececec", "grid.linewidth": 0.8, "axes.axisbelow": True,
    "legend.frameon": False,
})


def _save(fig, name: str) -> str:
    config.CHART_DIR.mkdir(parents=True, exist_ok=True)
    path = config.CHART_DIR / name
    fig.tight_layout()
    fig.savefig(path, facecolor="white")
    plt.close(fig)
    return str(path)


def monthly_trend(k: KPIResults) -> str:
    m = k.monthly_category.groupby("year_month", as_index=False).net_sales.sum()
    m["year"], m["month"] = m.year_month.str[:4], m.year_month.str[5:].astype(int)
    fig, ax = plt.subplots(figsize=(8, 4))
    for yr, col in [("2024", config.GREY), ("2025", C1)]:
        d = m[m.year == yr]
        ax.plot(d.month, d.net_sales / 1e6, color=col, lw=2, marker="o", ms=4)
        ax.annotate(yr, (d.month.iloc[-1], d.net_sales.iloc[-1] / 1e6), xytext=(6, 0),
                    textcoords="offset points", va="center", color=config.TEXT, fontweight="bold")
    ax.set_xticks(range(1, 13), ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"])
    ax.set_ylabel("Net sales (HKD m)")
    growth = k.headline.set_index("kpi").loc["Net sales growth vs 2024", "value"]
    ax.set_title(f"Monthly net sales, 2025 vs 2024 (+{growth:.1%} for the year)")
    ax.set_xlim(0.6, 12.9)
    return _save(fig, "monthly_sales_trend.png")


def category_growth_margin(k: KPIResults) -> str:
    c = k.category
    fig, ax = plt.subplots(figsize=(8, 5))
    ax.scatter(c.sales_growth * 100, c.gross_margin_pct_2025 * 100, s=c.net_sales_2025 / 2.5e4,
               color=C1, alpha=0.75, edgecolor="white", linewidth=2)
    placed = []
    for _, r in c.sort_values("sales_growth").iterrows():
        x, y = r.sales_growth * 100, r.gross_margin_pct_2025 * 100
        clash = any(abs(x - px) < 2.5 and abs(y - py) < 1.5 for px, py in placed)
        ax.annotate(r.category, (x, y), xytext=(0, -16 if clash else 12), textcoords="offset points",
                    ha="center", fontsize=8.5, color=config.TEXT)
        placed.append((x, y))
    tot_g = k.headline.set_index("kpi").loc["Net sales growth vs 2024", "value"] * 100
    tot_m = k.headline.set_index("kpi").loc["Gross margin % 2025", "value"] * 100
    ax.axvline(tot_g, color=config.GREY, lw=1, ls="--")
    ax.axhline(tot_m, color=config.GREY, lw=1, ls="--")
    ax.text(tot_g, ax.get_ylim()[1], f" chain growth {tot_g:.1f}%", color=config.TEXT_2, fontsize=8, va="top")
    ax.text(ax.get_xlim()[1], tot_m, f"chain GM {tot_m:.1f}% ", color=config.TEXT_2, fontsize=8, va="bottom", ha="right")
    ax.set_xlabel("Net sales growth 2025 vs 2024 (%)")
    ax.set_ylabel("Gross margin % 2025")
    ax.set_title("Category growth vs margin (bubble size = 2025 net sales)")
    return _save(fig, "category_growth_vs_margin.png")


def margin_contribution(k: KPIResults) -> str:
    c = k.category.sort_values("margin_contribution_2025")
    y = np.arange(len(c))
    fig, ax = plt.subplots(figsize=(8, 4.8))
    ax.barh(y - 0.2, c.sales_share_2025 * 100, height=0.38, color=config.GREY, label="Share of net sales")
    ax.barh(y + 0.2, c.margin_contribution_2025 * 100, height=0.38, color=C1, label="Share of gross margin")
    ax.set_yticks(y, c.category)
    ax.set_xlabel("% of chain total, 2025")
    ax.legend(loc="lower right")
    ax.set_title("Margin contribution vs sales share by category")
    ax.grid(axis="y", visible=False)
    return _save(fig, "margin_contribution.png")


def supplier_scorecard(k: KPIResults) -> str:
    s = k.scorecard
    fig, ax = plt.subplots(figsize=(8, 5))
    for tier in ["A", "B", "C"]:
        d = s[s.tier == tier]
        ax.scatter(d.fill_rate * 100, d.otif * 100, s=d.net_sales_2025 / 1.5e4, color=TIER_COLORS[tier],
                   alpha=0.8, edgecolor="white", linewidth=2, label=f"Tier {tier}")
    for _, r in s[s.fill_rate < 0.90].iterrows():
        ax.annotate(r.supplier_name, (r.fill_rate * 100, r.otif * 100), xytext=(8, -3),
                    textcoords="offset points", fontsize=8, color=config.TEXT)
    ax.axvline(95, color=config.GREY, ls="--", lw=1)
    ax.text(95.2, ax.get_ylim()[0] + 1, "95% fill-rate target", fontsize=8, color=config.TEXT_2)
    ax.set_xlabel("Fill rate 2025 (% of units ordered that were delivered)")
    ax.set_ylabel("OTIF 2025 (% of PO lines in full, on time)")
    ax.set_title("Supplier delivery performance (bubble size = 2025 net sales)")
    from matplotlib.lines import Line2D
    handles = [Line2D([], [], marker="o", ls="", ms=8, color=TIER_COLORS[t], label=f"Tier {t}") for t in "ABC"]
    ax.legend(handles=handles, loc="upper left")
    return _save(fig, "supplier_scorecard.png")


def oos_heatmap(k: KPIResults) -> str:
    p = k.oos_store_category.pivot_table(index="store_name", columns="category", values="oos_rate") * 100
    p = p[p.mean().sort_values(ascending=False).index]
    fig, ax = plt.subplots(figsize=(10, 5))
    im = ax.imshow(p.values, cmap="Blues", aspect="auto")
    ax.set_xticks(range(p.shape[1]), p.columns, rotation=35, ha="right")
    ax.set_yticks(range(p.shape[0]), p.index)
    for i in range(p.shape[0]):
        for j in range(p.shape[1]):
            v = p.values[i, j]
            ax.text(j, i, f"{v:.1f}", ha="center", va="center", fontsize=7.5,
                    color="white" if v > np.nanmax(p.values) * 0.55 else config.TEXT)
    ax.grid(False)
    fig.colorbar(im, ax=ax, label="Out-of-stock rate (%)", shrink=0.8)
    ax.set_title("Out-of-stock rate 2025 by store and category (% of store-SKU-weeks ending at zero stock)")
    return _save(fig, "oos_heatmap.png")


def stock_health(k: KPIResults) -> str:
    st = k.stock_latest
    by = (st.groupby("category")
            .agg(excess=("excess_value_cost", "sum"),
                 oos=("stock_flag", lambda f: (f == "OUT_OF_STOCK").sum()))
            .sort_values("excess"))
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.5), sharey=True)
    axes[0].barh(by.index, by.excess / 1e3, color=C2)
    axes[0].set_xlabel("HKD thousand at cost")
    axes[0].set_title("Excess stock above 8 weeks cover")
    axes[1].barh(by.index, by.oos, color=C1)
    axes[1].set_xlabel("Store-SKUs at zero stock")
    axes[1].set_title("Out-of-stock store-SKUs")
    for ax in axes:
        ax.grid(axis="y", visible=False)
    fig.suptitle("Stock health in the latest week", x=0.01, ha="left", fontweight="bold")
    return _save(fig, "stock_health.png")


def store_growth(k: KPIResults) -> str:
    s = k.store.sort_values("sales_growth")
    fig, ax = plt.subplots(figsize=(8, 4.5))
    colors = [C2 if g < 0 else C1 for g in s.sales_growth]
    ax.barh(s.store_name + " (" + s.format + ")", s.sales_growth * 100, color=colors)
    for i, g in enumerate(s.sales_growth * 100):
        ax.text(g + (0.3 if g >= 0 else -0.3), i, f"{g:+.1f}%", va="center",
                ha="left" if g >= 0 else "right", fontsize=8, color=config.TEXT)
    ax.axvline(0, color=config.TEXT_2, lw=0.8)
    ax.set_xlabel("Net sales growth 2025 vs 2024 (%)")
    ax.set_title("Store sales growth")
    ax.grid(axis="y", visible=False)
    ax.set_xlim(min(-5, s.sales_growth.min() * 100 - 3), s.sales_growth.max() * 100 + 3)
    return _save(fig, "store_growth.png")


def make_all(k: KPIResults) -> list[str]:
    return [monthly_trend(k), category_growth_margin(k), margin_contribution(k), supplier_scorecard(k),
            oos_heatmap(k), stock_health(k), store_growth(k)]
