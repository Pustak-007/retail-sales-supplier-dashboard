"""Category review deck (PowerPoint) generated from the KPI results.

All numbers on the slides are computed from the data, so the deck stays consistent with
the dashboard and Excel workbook if the simulation is re-run.
"""
from __future__ import annotations

import pandas as pd
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
from pptx.util import Emu, Inches, Pt

from . import config
from .kpis import KPIResults

NAVY = RGBColor(0x1F, 0x3A, 0x5F)
DARK = RGBColor(0x19, 0x19, 0x19)
GREY = RGBColor(0x66, 0x66, 0x66)
ACCENT = RGBColor(0xF2, 0xA6, 0x00)
LIGHT = RGBColor(0xF3, 0xF5, 0xF8)


def _hkd(v: float) -> str:
    return f"HKD {v / 1e6:,.2f}m" if abs(v) >= 1e6 else f"HKD {v / 1e3:,.0f}k"


class Deck:
    def __init__(self):
        self.prs = Presentation()
        self.prs.slide_width, self.prs.slide_height = Inches(13.333), Inches(7.5)
        self.blank = self.prs.slide_layouts[6]
        self.n = 0

    def _text(self, slide, x, y, w, h, paras, size=14, color=DARK, bold=False, align=PP_ALIGN.LEFT):
        tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
        tf = tb.text_frame
        tf.word_wrap = True
        for i, p in enumerate(paras if isinstance(paras, list) else [paras]):
            para = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            para.alignment = align
            run = para.add_run()
            run.text = p
            run.font.size, run.font.color.rgb, run.font.bold = Pt(size), color, bold
            para.space_after = Pt(8)
        return tb

    def _bullets(self, slide, x, y, w, h, items, size=14):
        tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
        tf = tb.text_frame
        tf.word_wrap = True
        for i, item in enumerate(items):
            para = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            head, _, rest = item.partition("::")
            r = para.add_run()
            r.text = "\u2022  " + head + (":" if rest else "")
            r.font.size, r.font.color.rgb, r.font.bold = Pt(size), DARK, bool(rest)
            if rest:
                r2 = para.add_run()
                r2.text = " " + rest.strip()
                r2.font.size, r2.font.color.rgb = Pt(size), DARK
            para.space_after = Pt(10)
        return tb

    def slide(self, title: str, subtitle: str | None = None):
        s = self.prs.slides.add_slide(self.blank)
        self.n += 1
        bar = s.shapes.add_shape(1, 0, 0, self.prs.slide_width, Inches(0.12))
        bar.fill.solid()
        bar.fill.fore_color.rgb = NAVY
        bar.line.fill.background()
        self._text(s, 0.6, 0.35, 12, 0.8, title, size=26, color=NAVY, bold=True)
        if subtitle:
            self._text(s, 0.6, 1.05, 12, 0.5, subtitle, size=14, color=GREY)
        self._text(s, 0.6, 7.0, 9, 0.3, "Simulated data for portfolio purposes. Category Review 2025.", size=9, color=GREY)
        self._text(s, 12.2, 7.0, 0.6, 0.3, str(self.n), size=9, color=GREY, align=PP_ALIGN.RIGHT)
        return s

    def image(self, s, name, x, y, w=None, h=None):
        kw = {}
        if w:
            kw["width"] = Inches(w)
        if h:
            kw["height"] = Inches(h)
        return s.shapes.add_picture(str(config.CHART_DIR / name), Inches(x), Inches(y), **kw)

    def table(self, s, df: pd.DataFrame, x, y, w, h, size=11):
        rows, cols = df.shape[0] + 1, df.shape[1]
        t = s.shapes.add_table(rows, cols, Inches(x), Inches(y), Inches(w), Inches(h)).table
        for j, c in enumerate(df.columns):
            cell = t.cell(0, j)
            cell.text = str(c)
            cell.fill.solid()
            cell.fill.fore_color.rgb = NAVY
            p = cell.text_frame.paragraphs[0]
            p.runs[0].font.size, p.runs[0].font.bold = Pt(size), True
            p.runs[0].font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
        for i, (_, r) in enumerate(df.iterrows(), start=1):
            for j, v in enumerate(r):
                cell = t.cell(i, j)
                cell.text = str(v)
                cell.fill.solid()
                cell.fill.fore_color.rgb = LIGHT if i % 2 else RGBColor(0xFF, 0xFF, 0xFF)
                cell.text_frame.paragraphs[0].runs[0].font.size = Pt(size)
        return t

    def kpi_box(self, s, x, y, value, label):
        box = s.shapes.add_shape(1, Inches(x), Inches(y), Inches(2.85), Inches(1.25))
        box.fill.solid()
        box.fill.fore_color.rgb = LIGHT
        box.line.fill.background()
        self._text(s, x + 0.15, y + 0.12, 2.6, 0.6, value, size=24, color=NAVY, bold=True)
        self._text(s, x + 0.15, y + 0.72, 2.6, 0.5, label, size=11, color=GREY)


def build_deck(k: KPIResults, path=None) -> str:
    path = path or config.DECK_DIR / "category_review_2025.pptx"
    path.parent.mkdir(parents=True, exist_ok=True)
    h = k.headline.set_index("kpi")["value"]
    cat = k.category.set_index("category")
    sc = k.scorecard
    growth, gm = h["Net sales growth vs 2024"], h["Gross margin % 2025"]

    # quantities used in the opportunities
    star = cat[(cat.sales_growth > growth) & (cat.gross_margin_pct_2025 > gm)].sort_values("sales_growth", ascending=False)
    lost = k.lost_sales.set_index("category")
    perish = ["Meat & Seafood", "Fresh Produce", "Bakery", "Dairy & Chilled"]
    lost_perish = lost.loc[lost.index.intersection(perish), "est_lost_sales"].sum()
    poor = sc[sc.fill_rate < 0.90].sort_values("fill_rate")
    excess = h["Excess stock above 8 weeks cover (HKD at cost)"]
    slow_val = h["Slow-mover stock at cost (HKD)"]
    gm_change = h["Gross margin % change (pts)"]
    top3_sup = sc.sort_values("net_sales_2025", ascending=False).head(3)
    gm_at_stake = abs(gm_change) * h["Net sales 2025 (HKD)"]
    best_store, worst_store = k.store.iloc[0], k.store.iloc[-1]

    d = Deck()

    # 1. title
    s = d.prs.slides.add_slide(d.blank)
    d.n += 1
    bg = s.shapes.add_shape(1, 0, 0, d.prs.slide_width, d.prs.slide_height)
    bg.fill.solid()
    bg.fill.fore_color.rgb = NAVY
    bg.line.fill.background()
    d._text(s, 0.9, 2.3, 11.5, 1.2, "Category Review 2025", size=44, color=RGBColor(0xFF, 0xFF, 0xFF), bold=True)
    d._text(s, 0.9, 3.4, 11.5, 0.8, "Sales growth, margin contribution, supplier performance and stock health",
            size=20, color=RGBColor(0xDD, 0xE6, 0xF0))
    d._text(s, 0.9, 5.6, 11.5, 0.9, ["Pustak Poudel", "Simulated supermarket chain: 12 stores, 10 categories, "
                                     "250 SKUs, 30 suppliers, 2024 to 2025"], size=14, color=RGBColor(0xDD, 0xE6, 0xF0))

    # 2. executive summary
    s = d.slide("Executive summary", "2025 vs 2024, all stores")
    d.kpi_box(s, 0.6, 1.7, _hkd(h["Net sales 2025 (HKD)"]), f"Net sales, {growth:+.1%} vs 2024")
    d.kpi_box(s, 3.65, 1.7, f"{gm:.1%}", f"Gross margin, {gm_change * 100:+.2f} pts vs 2024")
    d.kpi_box(s, 6.7, 1.7, f"{h['Supplier fill rate 2025']:.1%}", f"Supplier fill rate (OTIF {h['Supplier OTIF 2025']:.1%})")
    d.kpi_box(s, 9.75, 1.7, f"{h['Out-of-stock rate 2025']:.1%}", "Store-SKU-weeks ending out of stock")
    d._bullets(s, 0.6, 3.3, 12.2, 3.6, [
        f"Growth leaders::{', '.join(cat.sort_values('sales_growth', ascending=False).index[:3])} grew fastest; "
        + (f"{', '.join(cat[cat.sales_growth < 0].index)} declined." if (cat.sales_growth < 0).any()
           else "every category grew."),
        f"Margin rate {'slipped' if gm_change < 0 else 'improved'}::like-for-like unit cost inflation was "
        f"{h['Like-for-like unit cost inflation']:.1%} vs {h['Like-for-like list price inflation']:.1%} on list prices; "
        f"the {abs(gm_change) * 100:.2f} pt GM change is worth about {_hkd(gm_at_stake)} at 2025 sales.",
        f"Availability is a fresh-food problem::perishables account for {lost_perish / lost.est_lost_sales.sum():.0%} "
        f"of the estimated {_hkd(lost.est_lost_sales.sum())} sales lost to stock-outs.",
        f"{len(poor)} suppliers deliver under 90% of ordered units::they need recovery plans "
        f"({', '.join(poor.supplier_name)}).",
        f"Working capital is tied up in the wrong lines::{_hkd(excess)} of stock sits above 8 weeks of cover and "
        f"{int(h['Slow-moving SKUs'])} slow movers hold {_hkd(slow_val)}.",
    ], size=15)

    # 3. sales trend and stores
    mon = k.monthly_category.groupby("year_month").net_sales.sum()
    m24, m25 = mon[mon.index.str.startswith("2024")].values, mon[mon.index.str.startswith("2025")].values
    up = int((m25 > m24).sum())
    s = d.slide(f"Net sales up {growth:.1%}, ahead of 2024 in {up} of 12 months",
                f"Store growth ranges from "
                f"{worst_store.sales_growth:+.1%} ({worst_store.store_name}) to {best_store.sales_growth:+.1%} "
                f"({best_store.store_name})")
    d.image(s, "monthly_sales_trend.png", 0.5, 1.6, w=6.3)
    d.image(s, "store_growth.png", 6.9, 1.6, w=6.0)
    d._bullets(s, 0.6, 5.3, 6.2, 1.6, [
        "Seasonal peaks at Chinese New Year, Mid-Autumn and Christmas. CNY fell in January in 2025 "
        "(February in 2024), which explains the January spike and the soft February.",
        f"{worst_store.store_name} is the only store in decline; worth a local competitor review.",
    ], size=13)

    # 4. category growth vs margin
    s = d.slide("Category growth vs margin", "Top-right quadrant: growing faster than the chain at above-average margin")
    d.image(s, "category_growth_vs_margin.png", 0.5, 1.5, w=7.4)
    tbl = k.category[["category", "sales_growth", "gross_margin_pct_2025", "margin_contribution_2025"]].copy()
    tbl.columns = ["Category", "Growth", "GM %", "Margin share"]
    for c in ["Growth", "GM %", "Margin share"]:
        tbl[c] = tbl[c].map(lambda v: f"{v:.1%}")
    d.table(s, tbl, 8.1, 1.6, 4.8, 4.6, size=10)

    # 5. margin contribution
    over = (cat.margin_contribution_2025 - cat.sales_share_2025).sort_values()
    s = d.slide("Where the margin comes from",
                f"{' and '.join(over.index[-2:][::-1])} contribute the most margin relative to their sales share")
    d.image(s, "margin_contribution.png", 0.5, 1.5, w=7.6)
    d._bullets(s, 8.4, 1.8, 4.5, 4.8, [
        f"Over-indexing on margin::{', '.join(over.index[-3:][::-1])}.",
        f"Under-indexing::{', '.join(over.index[:2])} (traffic drivers with thinner margins).",
        "Space and promotion decisions should weigh margin contribution, not sales alone.",
    ], size=14)

    # 6. suppliers
    s = d.slide("Supplier scorecard", "Score combines fill rate, OTIF, availability, growth and margin vs category")
    d.image(s, "supplier_scorecard.png", 0.5, 1.5, w=7.2)
    bt = sc.sort_values("score").head(6)[["supplier_name", "primary_category", "fill_rate", "otif", "score", "tier"]].copy()
    bt.columns = ["Supplier", "Category", "Fill rate", "OTIF", "Score", "Tier"]
    bt["Fill rate"] = bt["Fill rate"].map(lambda v: f"{v:.1%}")
    bt["OTIF"] = bt["OTIF"].map(lambda v: f"{v:.1%}")
    d._text(s, 7.9, 1.55, 5, 0.4, "Lowest-scoring suppliers", size=14, color=NAVY, bold=True)
    d.table(s, bt, 7.9, 2.0, 5.0, 3.2, size=10)
    d._text(s, 7.9, 5.5, 5.0, 1.2, f"Tier counts: A {sum(sc.tier == 'A')}, B {sum(sc.tier == 'B')}, "
            f"C {sum(sc.tier == 'C')}. Chain fill rate {h['Supplier fill rate 2025']:.1%} vs a 95% target.",
            size=12, color=GREY)

    # 7. stock health
    s = d.slide("Stock health: empty shelves in fresh, excess stock in ambient",
                f"{int(h['Out-of-stock store-SKUs (latest week)'])} store-SKUs at zero stock and "
                f"{int(h['Overstocked store-SKUs (latest week)'])} overstocked in the latest week")
    d.image(s, "oos_heatmap.png", 0.4, 1.5, w=7.4)
    d.image(s, "stock_health.png", 7.9, 1.6, w=5.1)
    d._text(s, 7.9, 4.2, 5.0, 2.5, [
        f"Estimated 2025 sales lost to stock-outs: {_hkd(lost.est_lost_sales.sum())}.",
        "Method: in weeks ending at zero stock, lost units = prior 4-week average sales minus actual sales. "
        "This is conservative; the simulation's true unmet demand is about "
        f"{lost.simulated_true_lost_sales.sum() / lost.est_lost_sales.sum():.1f}x higher.",
    ], size=12, color=DARK)

    # 8. growth opportunities
    s = d.slide("Four growth opportunities", "Sized from 2025 data; sizes are indicative, not additive")
    opps = [
        ("1. Fix fresh availability",
         f"Perishable stock-outs cost an estimated {_hkd(lost_perish)} in 2025. Daily ordering and higher "
         f"cover targets for Meat & Seafood and Bakery; recovering half is worth about {_hkd(lost_perish / 2)}."),
        ("2. Supplier recovery plans",
         f"{len(poor)} suppliers deliver under 90% of ordered units ({', '.join(poor.supplier_name)}). Agree "
         "fill-rate targets with penalties, add a second source for key lines, review monthly on the scorecard."),
        ("3. Free up working capital",
         f"Mark down or return {_hkd(excess)} of excess stock and review {int(h['Slow-moving SKUs'])} slow movers "
         f"({_hkd(slow_val)}). Reorder parameters for over-ordered ambient lines should be reset."),
        ("4. Back the winning categories",
         f"{', '.join(star.index)} grow faster than the chain at above-average margin. Give them the space freed by "
         f"slow movers; protect margin by negotiating cost with the top suppliers ({', '.join(top3_sup.supplier_name)})."),
    ]
    for i, (head, body) in enumerate(opps):
        x, y = 0.6 + (i % 2) * 6.25, 1.65 + (i // 2) * 2.6
        box = s.shapes.add_shape(1, Inches(x), Inches(y), Inches(6.0), Inches(2.35))
        box.fill.solid()
        box.fill.fore_color.rgb = LIGHT
        box.line.fill.background()
        acc = s.shapes.add_shape(1, Inches(x), Inches(y), Emu(60000), Inches(2.35))
        acc.fill.solid()
        acc.fill.fore_color.rgb = ACCENT
        acc.line.fill.background()
        d._text(s, x + 0.25, y + 0.15, 5.6, 0.5, head, size=17, color=NAVY, bold=True)
        d._text(s, x + 0.25, y + 0.7, 5.6, 1.6, body, size=13, color=DARK)

    # 9. next steps and method
    s = d.slide("Next steps and method")
    d._bullets(s, 0.6, 1.5, 6.0, 5, [
        "Week 1::share supplier scorecards with buyers; agree recovery plans with the C-tier suppliers.",
        "Weeks 2 to 4::pilot daily ordering and higher cover targets for fresh in two stores; track availability.",
        "Month 2::clearance plan for excess stock and slow movers; re-plan space for growing categories.",
        "Monthly::refresh the dashboard and scorecard; track fill rate, OTIF, OOS rate and stock cover.",
    ], size=14)
    d._text(s, 7.0, 1.5, 5.8, 5, [
        "Method",
        f"Data: {int(h['Rows in fact tables']):,} simulated fact rows (daily POS sales lines by store and SKU, weekly "
        "inventory snapshots, purchase order lines) generated by a seeded Python simulation.",
        "KPIs are computed in SQL (SQLite) and exported to Excel, an interactive HTML dashboard and a Power BI-ready "
        "star schema.",
        "Limitations: simulated data; weekly inventory snapshots understate intraday out-of-stocks for fresh; "
        "lost sales are estimated from observable sales only.",
    ], size=13, color=DARK)

    d.prs.save(path)
    return str(path)
