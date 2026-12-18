"""Central configuration: paths, simulation size and KPI thresholds."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "data"
SAMPLE_DIR = DATA_DIR / "sample"      # small samples committed to the repo
DB_PATH = DATA_DIR / "retail.db"      # SQLite database (gitignored)
SQL_DIR = ROOT / "sql"
OUT_DIR = ROOT / "outputs"
CHART_DIR = OUT_DIR / "charts"
EXCEL_DIR = OUT_DIR / "excel"
DASH_DIR = OUT_DIR / "dashboard"
DECK_DIR = OUT_DIR / "deck"
POWERBI_DIR = ROOT / "powerbi"
RAW_DIR = POWERBI_DIR / "data"        # full star-schema CSVs for Power BI (large fact files gitignored)

SEED = 2024
START_DATE = "2024-01-01"   # a Monday
N_WEEKS = 104               # two full trading years: 2024 and 2025
N_STORES = 12
SKUS_PER_CATEGORY = 25
SUPPLIERS_PER_CATEGORY = 3

# KPI thresholds (used in SQL and Python, documented in the README)
OVERSTOCK_COVER_WEEKS = 8.0     # stock cover above this is flagged as overstock
LOW_COVER_WEEKS = 1.0           # stock cover below this is flagged as at risk of going out of stock
SLOW_MOVER_UNITS_PER_STORE_WEEK = 1.0   # rate of sale threshold over the last 13 weeks
COVER_LOOKBACK_WEEKS = 8        # average weekly sales window used for stock cover

# Chart palette (validated categorical order, light mode)
PALETTE = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
GREY = "#9c9c9c"
TEXT = "#191919"
TEXT_2 = "#666666"
