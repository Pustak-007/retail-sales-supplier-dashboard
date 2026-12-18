"""Run the whole pipeline: simulate -> CSV + SQLite -> SQL KPIs -> Excel, charts, dashboard, deck.

Usage:  python scripts/run_all.py
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from retail_dashboard import charts, config  # noqa: E402
from retail_dashboard.build_db import load_sqlite, write_csvs  # noqa: E402
from retail_dashboard.dashboard import build_dashboard  # noqa: E402
from retail_dashboard.deck import build_deck  # noqa: E402
from retail_dashboard.excel_report import build_workbook  # noqa: E402
from retail_dashboard.generate_data import simulate  # noqa: E402
from retail_dashboard.kpis import compute_all  # noqa: E402


def main() -> None:
    t0 = time.time()
    print("1/6 simulating data (seed %d) ..." % config.SEED)
    sim = simulate()
    print(f"    fact_sales {len(sim.fact_sales):,} rows | fact_inventory {len(sim.fact_inventory):,} | "
          f"fact_purchase_orders {len(sim.fact_purchase_orders):,}")
    print("2/6 writing Power BI CSVs and loading SQLite ...")
    write_csvs(sim)
    load_sqlite(sim)
    print("3/6 running SQL KPIs ...")
    k = compute_all()
    print(k.headline.to_string(index=False))
    print("4/6 Excel workbook:", build_workbook(k))
    print("5/6 charts:", *charts.make_all(k), sep="\n    ")
    print("    dashboard:", build_dashboard(k))
    print("6/6 deck:", build_deck(k))
    k.scorecard.to_csv(config.OUT_DIR / "supplier_scorecard.csv", index=False)
    k.headline.to_csv(config.OUT_DIR / "kpi_summary.csv", index=False)
    print(f"done in {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
