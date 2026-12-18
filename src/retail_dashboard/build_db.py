"""Write the simulated tables to CSV (data/raw) and load them into SQLite (data/retail.db)."""
from __future__ import annotations

import sqlite3

import pandas as pd

from . import config
from .generate_data import SimulationResult

TABLES = ["dim_date", "dim_store", "dim_supplier", "dim_product",
          "fact_sales", "fact_inventory", "fact_purchase_orders", "fact_promotions"]

INDEXES = [
    "CREATE INDEX IF NOT EXISTS ix_sales_date ON fact_sales(date)",
    "CREATE INDEX IF NOT EXISTS ix_sales_sku ON fact_sales(sku_id)",
    "CREATE INDEX IF NOT EXISTS ix_sales_store ON fact_sales(store_id)",
    "CREATE INDEX IF NOT EXISTS ix_inv_week ON fact_inventory(week_start)",
    "CREATE INDEX IF NOT EXISTS ix_inv_sku ON fact_inventory(sku_id, store_id)",
    "CREATE INDEX IF NOT EXISTS ix_po_supplier ON fact_purchase_orders(supplier_id)",
    "CREATE UNIQUE INDEX IF NOT EXISTS ix_product ON dim_product(sku_id)",
    "CREATE UNIQUE INDEX IF NOT EXISTS ix_store ON dim_store(store_id)",
]


def _to_text_dates(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    for c in out.columns:
        if pd.api.types.is_datetime64_any_dtype(out[c]):
            out[c] = out[c].dt.strftime("%Y-%m-%d")
        elif out[c].dtype == bool:
            out[c] = out[c].astype(int)
    return out


def write_csvs(sim: SimulationResult) -> None:
    config.RAW_DIR.mkdir(parents=True, exist_ok=True)
    config.SAMPLE_DIR.mkdir(parents=True, exist_ok=True)
    for name in TABLES:
        df = _to_text_dates(getattr(sim, name))
        df.to_csv(config.RAW_DIR / f"{name}.csv", index=False)
        # small sample committed to git so the schema is visible without running anything
        df.head(2000).to_csv(config.SAMPLE_DIR / f"{name}_sample.csv", index=False)


def load_sqlite(sim: SimulationResult, db_path=config.DB_PATH) -> None:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    if db_path.exists():
        db_path.unlink()
    with sqlite3.connect(db_path) as conn:
        for name in TABLES:
            _to_text_dates(getattr(sim, name)).to_sql(name, conn, index=False, chunksize=200_000)
        for stmt in INDEXES:
            conn.execute(stmt)
        conn.execute("ANALYZE")
