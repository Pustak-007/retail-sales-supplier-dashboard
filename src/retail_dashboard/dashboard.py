"""Interactive HTML dashboard built with Plotly (a stand-in for the Power BI report).

The page has four tabs that mirror the Power BI report pages described in POWERBI_GUIDE.md:
Overview, Category, Supplier and Stock. Plotly is loaded from its CDN so the file stays small.
"""
from __future__ import annotations

import html

import pandas as pd
import plotly.graph_objects as go
from plotly.offline import get_plotlyjs_version

from . import config
from .kpis import KPIResults

P = config.PALETTE
TIER_COLORS = {"A": P[2], "B": P[0], "C": P[1]}
LAYOUT = dict(template="plotly_white", font=dict(family="Inter, Segoe UI, Arial", size=12, color=config.TEXT),
              margin=dict(l=60, r=20, t=50, b=50), hoverlabel=dict(bgcolor="white"))


def _div(fig: go.Figure, height: int = 420) -> str:
    fig.update_layout(height=height, **LAYOUT)
    return fig.to_html(full_html=False, include_plotlyjs=False, config={"displaylogo": False, "responsive": True})


def _table(df: pd.DataFrame, pct_cols=(), money_cols=(), table_id="t") -> str:
    head = "".join(f"<th onclick=\"sortTable('{table_id}',{i})\">{html.escape(str(c))}</th>"
                   for i, c in enumerate(df.columns))
    rows = []
    for _, r in df.iterrows():
        cells = []
        for c in df.columns:
            v = r[c]
            if c in pct_cols and pd.notna(v):
                txt, key = f"{v:.1%}", v
            elif c in money_cols and pd.notna(v):
                txt, key = f"{v:,.0f}", v
            else:
                txt, key = ("" if pd.isna(v) else str(v)), ("" if pd.isna(v) else v)
            cells.append(f"<td data-v=\"{html.escape(str(key))}\">{html.escape(txt)}</td>")
        rows.append("<tr>" + "".join(cells) + "</tr>")
    return f"<table id='{table_id}' class='tbl'><thead><tr>{head}</tr></thead><tbody>{''.join(rows)}</tbody></table>"


def build_dashboard(k: KPIResults, path=None) -> str:
    path = path or config.DASH_DIR / "retail_dashboard.html"
    path.parent.mkdir(parents=True, exist_ok=True)
    h = k.headline.set_index("kpi")["value"]

    # ---------- Overview ----------
    m = k.monthly_category.copy()
    tot = m.groupby("year_month", as_index=False)[["net_sales", "gross_margin"]].sum()
    f_trend = go.Figure()
    cats = sorted(m.category.unique())
    f_trend.add_trace(go.Scatter(x=tot.year_month, y=tot.net_sales, name="All categories", mode="lines+markers",
                                 line=dict(color=P[0], width=2), hovertemplate="%{x}<br>HKD %{y:,.0f}<extra></extra>"))
    for c in cats:
        d = m[m.category == c]
        f_trend.add_trace(go.Scatter(x=d.year_month, y=d.net_sales, name=c, mode="lines+markers", visible=False,
                                     line=dict(color=P[0], width=2),
                                     hovertemplate="%{x}<br>HKD %{y:,.0f}<extra>" + c + "</extra>"))
    buttons = [dict(label="All categories", method="update",
                    args=[{"visible": [True] + [False] * len(cats)}, {"title": "Monthly net sales: all categories"}])]
    for i, c in enumerate(cats):
        vis = [False] * (len(cats) + 1)
        vis[i + 1] = True
        buttons.append(dict(label=c, method="update", args=[{"visible": vis}, {"title": f"Monthly net sales: {c}"}]))
    f_trend.update_layout(title="Monthly net sales: all categories", yaxis_title="Net sales (HKD)",
                          updatemenus=[dict(buttons=buttons, x=1.0, xanchor="right", y=1.18, yanchor="top")])

    s = k.store.sort_values("sales_growth")
    f_store = go.Figure(go.Bar(x=s.sales_growth, y=s.store_name, orientation="h",
                               marker_color=[P[1] if g < 0 else P[0] for g in s.sales_growth],
                               customdata=s[["format", "net_sales_2025"]],
                               hovertemplate="%{y} (%{customdata[0]})<br>Growth %{x:.1%}"
                                             "<br>2025 sales HKD %{customdata[1]:,.0f}<extra></extra>"))
    f_store.update_layout(title="Store net sales growth, 2025 vs 2024", xaxis_tickformat=".0%")

    # ---------- Category ----------
    c = k.category
    f_quad = go.Figure(go.Scatter(
        x=c.sales_growth, y=c.gross_margin_pct_2025, mode="markers+text", text=c.category,
        textposition="top center", marker=dict(size=c.net_sales_2025 / c.net_sales_2025.max() * 60 + 8, color=P[0],
                                               opacity=0.75, line=dict(color="white", width=2)),
        customdata=c[["net_sales_2025", "margin_contribution_2025"]],
        hovertemplate="%{text}<br>Growth %{x:.1%}<br>GM %{y:.1%}<br>Sales HKD %{customdata[0]:,.0f}"
                      "<br>Margin contribution %{customdata[1]:.1%}<extra></extra>"))
    f_quad.add_vline(x=h["Net sales growth vs 2024"], line_dash="dash", line_color=config.GREY)
    f_quad.add_hline(y=h["Gross margin % 2025"], line_dash="dash", line_color=config.GREY)
    f_quad.update_layout(title="Category growth vs gross margin % (bubble = 2025 sales; dashed = chain average)",
                         xaxis_title="Sales growth", yaxis_title="Gross margin %",
                         xaxis_tickformat=".0%", yaxis_tickformat=".0%")

    cs = c.sort_values("margin_contribution_2025")
    f_contrib = go.Figure([
        go.Bar(y=cs.category, x=cs.sales_share_2025, orientation="h", name="Share of net sales", marker_color=config.GREY,
               hovertemplate="%{y}<br>Sales share %{x:.1%}<extra></extra>"),
        go.Bar(y=cs.category, x=cs.margin_contribution_2025, orientation="h", name="Share of gross margin",
               marker_color=P[0], hovertemplate="%{y}<br>Margin contribution %{x:.1%}<extra></extra>")])
    f_contrib.update_layout(title="Margin contribution vs sales share (2025)", barmode="group", xaxis_tickformat=".0%",
                            legend=dict(orientation="h", y=-0.15))

    pu = k.promo_uplift.sort_values("naive_promo_uplift")
    f_promo = go.Figure(go.Bar(y=pu.category, x=pu.naive_promo_uplift, orientation="h", marker_color=P[0],
                               hovertemplate="%{y}<br>Promo weeks sell %{x:.0%} more units<extra></extra>"))
    f_promo.update_layout(title="Naive promotion uplift: units per store-SKU-week, promo vs non-promo (2025)",
                          xaxis_tickformat=".0%")

    # ---------- Supplier ----------
    sc = k.scorecard
    f_sup = go.Figure()
    for tier in ["A", "B", "C"]:
        d = sc[sc.tier == tier]
        f_sup.add_trace(go.Scatter(
            x=d.fill_rate, y=d.otif, mode="markers", name=f"Tier {tier}",
            marker=dict(size=d.net_sales_2025 / sc.net_sales_2025.max() * 45 + 8, color=TIER_COLORS[tier], opacity=0.8,
                        line=dict(color="white", width=2)),
            text=d.supplier_name, customdata=d[["primary_category", "score", "oos_rate", "sales_growth"]],
            hovertemplate="%{text} (%{customdata[0]})<br>Fill rate %{x:.1%}<br>OTIF %{y:.1%}<br>Score %{customdata[1]}"
                          "<br>OOS rate %{customdata[2]:.1%}<br>Growth %{customdata[3]:.1%}<extra></extra>"))
    f_sup.add_vline(x=0.95, line_dash="dash", line_color=config.GREY, annotation_text="95% target")
    f_sup.update_layout(title="Supplier delivery performance (bubble = 2025 sales)", xaxis_title="Fill rate",
                        yaxis_title="OTIF", xaxis_tickformat=".0%", yaxis_tickformat=".0%")
    sc_tbl = sc[["supplier_name", "primary_category", "net_sales_2025", "sales_growth", "gross_margin_pct_2025",
                 "fill_rate", "otif", "oos_rate", "score", "tier", "action", "fill_rate_flag"]]

    # ---------- Stock ----------
    oos = k.oos_store_category.pivot_table(index="store_name", columns="category", values="oos_rate")
    f_heat = go.Figure(go.Heatmap(z=oos.values, x=oos.columns, y=oos.index, colorscale="Blues",
                                  hovertemplate="%{y} / %{x}<br>OOS rate %{z:.1%}<extra></extra>",
                                  colorbar=dict(tickformat=".0%")))
    f_heat.update_layout(title="2025 out-of-stock rate by store and category")
    flags = k.stock_latest.stock_flag.value_counts().reindex(["OUT_OF_STOCK", "LOW_COVER", "OK", "OVERSTOCK"]).fillna(0)
    f_flags = go.Figure(go.Bar(x=flags.index, y=flags.values, marker_color=[P[7], P[3], config.GREY, P[1]],
                               hovertemplate="%{x}: %{y} store-SKUs<extra></extra>"))
    f_flags.update_layout(title="Stock status of all store-SKUs in the latest week")
    anomalies = (k.stock_latest[k.stock_latest.stock_flag.isin(["OVERSTOCK", "OUT_OF_STOCK"])]
                 .sort_values("excess_value_cost", ascending=False)
                 [["store_name", "sku_name", "category", "supplier_id", "closing_units", "avg_weekly_units_8w",
                   "weeks_cover", "excess_value_cost", "stock_flag"]].head(60))
    slow = k.slow_movers[["sku_name", "category", "supplier_id", "units_per_store_week_13w", "yoy_units_change",
                          "closing_units", "closing_value_cost", "chain_weeks_cover"]]

    def tile(label, value):
        return f"<div class='tile'><div class='tv'>{value}</div><div class='tl'>{label}</div></div>"

    tiles = "".join([
        tile("Net sales 2025", f"HKD {h['Net sales 2025 (HKD)'] / 1e6:,.1f}m"),
        tile("Sales growth vs 2024", f"{h['Net sales growth vs 2024']:+.1%}"),
        tile("Gross margin % 2025", f"{h['Gross margin % 2025']:.1%}"),
        tile("Supplier fill rate", f"{h['Supplier fill rate 2025']:.1%}"),
        tile("Supplier OTIF", f"{h['Supplier OTIF 2025']:.1%}"),
        tile("Out-of-stock rate", f"{h['Out-of-stock rate 2025']:.1%}"),
        tile("Excess stock at cost", f"HKD {h['Excess stock above 8 weeks cover (HKD at cost)'] / 1e3:,.0f}k"),
        tile("Slow-moving SKUs", f"{int(h['Slow-moving SKUs'])}"),
    ])

    page = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Retail Sales and Supplier Performance Dashboard</title>
<script src="https://cdn.plot.ly/plotly-{get_plotlyjs_version()}.min.js"></script>
<style>
body {{ font-family: Inter, 'Segoe UI', Arial, sans-serif; margin: 0; background: #f6f7f9; color: {config.TEXT}; }}
header {{ background: #1f3a5f; color: white; padding: 18px 28px; }}
header h1 {{ margin: 0; font-size: 22px; }} header p {{ margin: 4px 0 0; opacity: .8; font-size: 13px; }}
nav {{ display: flex; gap: 4px; padding: 0 28px; background: #1f3a5f; }}
nav button {{ background: transparent; color: #cfd8e3; border: 0; padding: 10px 16px; font-size: 14px; cursor: pointer;
  border-bottom: 3px solid transparent; }}
nav button.active {{ color: white; border-bottom-color: {P[3]}; }}
main {{ padding: 20px 28px; }}
.tiles {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); gap: 12px; margin-bottom: 16px; }}
.tile {{ background: white; border-radius: 8px; padding: 14px 16px; box-shadow: 0 1px 2px rgba(0,0,0,.06); }}
.tv {{ font-size: 22px; font-weight: 700; }} .tl {{ font-size: 12px; color: {config.TEXT_2}; margin-top: 2px; }}
.card {{ background: white; border-radius: 8px; padding: 8px; margin-bottom: 16px; box-shadow: 0 1px 2px rgba(0,0,0,.06); }}
.grid2 {{ display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }}
@media (max-width: 1000px) {{ .grid2 {{ grid-template-columns: 1fr; }} }}
.tab {{ display: none; }} .tab.active {{ display: block; }}
.tbl {{ border-collapse: collapse; width: 100%; font-size: 12px; }}
.tbl th {{ background: #1f3a5f; color: white; padding: 6px 8px; text-align: left; cursor: pointer; position: sticky; top: 0; }}
.tbl td {{ padding: 5px 8px; border-bottom: 1px solid #eee; }}
.tbl tr:hover td {{ background: #f0f5fb; }}
.scroll {{ max-height: 480px; overflow: auto; }}
h3 {{ margin: 8px 8px 10px; font-size: 15px; }}
.note {{ font-size: 12px; color: {config.TEXT_2}; margin: 4px 8px 10px; }}
</style></head><body>
<header><h1>Retail Sales and Supplier Performance Dashboard</h1>
<p>Simulated supermarket chain: {len(k.store)} stores, {k.category.shape[0]} categories, 250 SKUs, 30 suppliers,
2024 to 2025. {int(h['Rows in fact tables']):,} fact rows. All data is simulated.</p></header>
<nav>
<button class="active" onclick="show('overview', this)">Overview</button>
<button onclick="show('category', this)">Category</button>
<button onclick="show('supplier', this)">Supplier</button>
<button onclick="show('stock', this)">Stock</button>
</nav>
<main>
<section id="overview" class="tab active">
<div class="tiles">{tiles}</div>
<div class="card">{_div(f_trend, 380)}</div>
<div class="card">{_div(f_store, 420)}</div>
</section>
<section id="category" class="tab">
<div class="card">{_div(f_quad, 480)}</div>
<div class="grid2"><div class="card">{_div(f_contrib, 440)}</div><div class="card">{_div(f_promo, 440)}</div></div>
<div class="card"><h3>Category review table</h3><div class="scroll">{_table(
        c, pct_cols=("sales_growth", "gross_margin_pct_2025", "gm_pct_change_pts", "sales_share_2025",
                     "margin_contribution_2025"),
        money_cols=("net_sales_2024", "net_sales_2025", "gross_margin_2025"), table_id="cat")}</div></div>
</section>
<section id="supplier" class="tab">
<div class="card">{_div(f_sup, 480)}</div>
<div class="card"><h3>Supplier scorecard (click a header to sort)</h3>
<p class="note">Score = weighted percentile ranks: fill rate 30%, OTIF 20%, availability 20%, sales growth 15%,
margin index vs category 15%. Tier A above 67, B 40 to 67, C 40 or below.</p>
<div class="scroll">{_table(sc_tbl, pct_cols=("sales_growth", "gross_margin_pct_2025", "fill_rate", "otif", "oos_rate"),
                            money_cols=("net_sales_2025",), table_id="sup")}</div></div>
</section>
<section id="stock" class="tab">
<div class="grid2"><div class="card">{_div(f_flags, 420)}</div><div class="card">{_div(f_heat, 420)}</div></div>
<div class="card"><h3>Stock anomalies in the latest week (top 60 by excess value)</h3>
<p class="note">OVERSTOCK: more than 8 weeks of cover, or stock with no sales in 8 weeks. OUT_OF_STOCK: closing stock is zero.</p>
<div class="scroll">{_table(anomalies, money_cols=("excess_value_cost",), table_id="anom")}</div></div>
<div class="card"><h3>Slow movers</h3>
<p class="note">Under 1 unit per store per week over the last 13 weeks, with more than 8 weeks of chain stock cover.</p>
<div class="scroll">{_table(slow, pct_cols=("yoy_units_change",), money_cols=("closing_value_cost",), table_id="slow")}</div></div>
</section>
</main>
<script>
function show(id, btn) {{
  document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
  document.querySelectorAll('nav button').forEach(b => b.classList.remove('active'));
  document.getElementById(id).classList.add('active'); btn.classList.add('active');
  document.querySelectorAll('#' + id + ' .js-plotly-plot').forEach(p => Plotly.Plots.resize(p));
}}
function sortTable(id, col) {{
  const tb = document.getElementById(id).tBodies[0];
  const rows = Array.from(tb.rows);
  const asc = tb.dataset.col == col && tb.dataset.dir != 'asc';
  rows.sort((a, b) => {{
    const x = a.cells[col].dataset.v, y = b.cells[col].dataset.v;
    const nx = parseFloat(x), ny = parseFloat(y);
    const r = (!isNaN(nx) && !isNaN(ny)) ? nx - ny : x.localeCompare(y);
    return asc ? r : -r;
  }});
  rows.forEach(r => tb.appendChild(r));
  tb.dataset.col = col; tb.dataset.dir = asc ? 'asc' : 'desc';
}}
</script>
</body></html>"""
    path.write_text(page, encoding="utf-8")
    return str(path)
