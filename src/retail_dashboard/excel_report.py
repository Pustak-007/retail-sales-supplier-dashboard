"""Excel workbook: KPI summary, supplier scorecard, pivot-style summaries and stock anomaly lists."""
from __future__ import annotations

import pandas as pd
from openpyxl import load_workbook
from openpyxl.formatting.rule import ColorScaleRule, DataBarRule
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from . import config
from .kpis import FILL_RATE_TARGET, SCORE_WEIGHTS, KPIResults

HEADER_FILL = PatternFill("solid", fgColor="1F3A5F")
HEADER_FONT = Font(bold=True, color="FFFFFF")
PCT_WORDS = ("growth", "pct", "rate", "otif", "share", "contribution", "change", "uplift")
MONEY_WORDS = ("sales", "margin_20", "value", "gross_margin")


def _fmt_for(col: str) -> str | None:
    c = col.lower()
    if any(w in c for w in PCT_WORDS) and "units" not in c:
        return "0.0%"
    if any(w in c for w in MONEY_WORDS):
        return "#,##0"
    return None


def _style_sheet(ws, df: pd.DataFrame, start_row: int = 1) -> None:
    for j, col in enumerate(df.columns, start=1):
        cell = ws.cell(row=start_row, column=j)
        cell.fill, cell.font = HEADER_FILL, HEADER_FONT
        cell.alignment = Alignment(wrap_text=True, vertical="center")
        fmt = _fmt_for(str(col))
        if fmt:
            for r in range(start_row + 1, start_row + 1 + len(df)):
                ws.cell(row=r, column=j).number_format = fmt
        width = max(len(str(col)), *(len(f"{v:,.0f}" if isinstance(v, float) else str(v)) for v in df[col].head(200)))
        ws.column_dimensions[get_column_letter(j)].width = min(max(10, width + 2), 45)
    ws.freeze_panes = ws.cell(row=start_row + 1, column=2)
    ws.auto_filter.ref = f"A{start_row}:{get_column_letter(len(df.columns))}{start_row + len(df)}"


def build_workbook(k: KPIResults, path=None) -> str:
    path = path or config.EXCEL_DIR / "retail_kpi_workbook.xlsx"
    path.parent.mkdir(parents=True, exist_ok=True)

    month_pivot = k.monthly_category.pivot_table(index="category", columns="year_month", values="net_sales",
                                                 aggfunc="sum", margins=True, margins_name="Total")
    store_pivot = k.store_category.pivot_table(index="store_name", columns="category", values="net_sales_2025",
                                               aggfunc="sum", margins=True, margins_name="Total")
    oos_pivot = k.oos_store_category.pivot_table(index="store_name", columns="category", values="oos_rate")
    anomalies = (k.stock_latest[k.stock_latest.stock_flag != "OK"]
                 .sort_values(["stock_flag", "excess_value_cost"], ascending=[True, False]))
    definitions = pd.DataFrame([
        ("Net sales", "gross sales - promotional discount", "fact_sales"),
        ("Sales growth", "net sales 2025 / net sales 2024 - 1", "02, 03, 05 .sql"),
        ("Gross margin", "net sales - cost of goods sold", "fact_sales"),
        ("Margin contribution", "category gross margin / total gross margin", "02_category_growth_margin.sql"),
        ("Fill rate", "units delivered / units ordered (2025 PO lines)", "04_supplier_fill_rate.sql"),
        ("OTIF", "PO lines delivered in full and on or before expected date / PO lines", "04_supplier_fill_rate.sql"),
        ("Out-of-stock rate", "store-SKU-weeks with closing stock = 0 / all store-SKU-weeks", "06, 10 .sql"),
        ("Weeks of cover", "closing units / average weekly units sold over the last 8 weeks", "07_stock_cover_latest.sql"),
        ("Overstock flag", f"weeks of cover > {config.OVERSTOCK_COVER_WEEKS:g}, or stock with no sales in 8 weeks", "07"),
        ("Low cover flag", f"weeks of cover < {config.LOW_COVER_WEEKS:g}", "07"),
        ("Slow mover", "< 1 unit per store per week over 13 weeks and > 8 weeks of chain cover", "08_slow_movers.sql"),
        ("Margin index", "supplier GM% / its category GM% (1.00 = category average)", "05_supplier_sales.sql"),
        ("Supplier score", "weighted percentile ranks: " + ", ".join(f"{c} {w:.0%}" for c, w in SCORE_WEIGHTS.items()),
         "kpis.build_scorecard"),
        ("Tier", "A: score > 67, B: 40 to 67, C: 40 or below", "kpis.build_scorecard"),
        ("Fill-rate flag", f"target {FILL_RATE_TARGET:.0%}; below 90% needs a recovery plan", "kpis.build_scorecard"),
        ("Estimated lost sales", "OOS weeks: max(0, avg units of prior 4 weeks - units sold) x avg net price",
         "kpis.estimate_lost_sales"),
        ("Data", "All data is simulated by src/retail_dashboard/generate_data.py (seed 2024)", ""),
    ], columns=["metric", "formula", "source"])

    sheets = {
        "KPI Summary": k.headline,
        "Supplier Scorecard": k.scorecard,
        "Category Review": k.category,
        "Store Performance": k.store,
        "Pivot Category x Month": month_pivot.reset_index(),
        "Pivot Store x Category": store_pivot.reset_index(),
        "OOS Rate Store x Category": oos_pivot.reset_index(),
        "Stock Anomalies": anomalies,
        "Slow Movers": k.slow_movers,
        "Lost Sales Estimate": k.lost_sales,
        "Promo Uplift (naive)": k.promo_uplift,
        "Definitions": definitions,
    }
    with pd.ExcelWriter(path, engine="openpyxl") as xw:
        for name, df in sheets.items():
            df.to_excel(xw, sheet_name=name, index=False)

    wb = load_workbook(path)
    for name, df in sheets.items():
        _style_sheet(wb[name], df)

    # KPI summary: format the value column row by row
    ws = wb["KPI Summary"]
    for r, kpi in enumerate(k.headline.kpi, start=2):
        is_pct = any(w in kpi.lower() for w in ("growth", "%", "rate", "otif", "share"))
        ws.cell(row=r, column=2).number_format = "0.0%" if is_pct and "HKD" not in kpi else "#,##0"
    ws.column_dimensions["A"].width = 46
    ws.column_dimensions["C"].width = 60

    # scorecard: colour scales on score, fill rate and OOS rate
    ws = wb["Supplier Scorecard"]
    n = len(k.scorecard) + 1
    cols = {c: get_column_letter(i + 1) for i, c in enumerate(k.scorecard.columns)}
    ws.conditional_formatting.add(f"{cols['score']}2:{cols['score']}{n}",
                                  ColorScaleRule(start_type="min", start_color="F8696B", mid_type="percentile",
                                                 mid_value=50, mid_color="FFEB84", end_type="max", end_color="63BE7B"))
    ws.conditional_formatting.add(f"{cols['fill_rate']}2:{cols['fill_rate']}{n}",
                                  ColorScaleRule(start_type="min", start_color="F8696B", end_type="max", end_color="FFFFFF"))
    ws.conditional_formatting.add(f"{cols['oos_rate']}2:{cols['oos_rate']}{n}",
                                  ColorScaleRule(start_type="min", start_color="FFFFFF", end_type="max", end_color="F8696B"))
    ws.conditional_formatting.add(f"{cols['net_sales_2025']}2:{cols['net_sales_2025']}{n}",
                                  DataBarRule(start_type="min", end_type="max", color="5B9BD5"))

    for name in ["Pivot Category x Month", "Pivot Store x Category"]:
        ws = wb[name]
        for row in ws.iter_rows(min_row=2, min_col=2):
            for c in row:
                c.number_format = "#,##0"
    ws = wb["OOS Rate Store x Category"]
    for row in ws.iter_rows(min_row=2, min_col=2):
        for c in row:
            c.number_format = "0.0%"
    last = get_column_letter(ws.max_column)
    ws.conditional_formatting.add(f"B2:{last}{ws.max_row}",
                                  ColorScaleRule(start_type="min", start_color="FFFFFF", end_type="max", end_color="F8696B"))
    wb.save(path)
    return str(path)
