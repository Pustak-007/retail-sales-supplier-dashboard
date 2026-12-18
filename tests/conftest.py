import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from retail_dashboard.build_db import load_sqlite  # noqa: E402
from retail_dashboard.generate_data import simulate  # noqa: E402


@pytest.fixture(scope="session")
def small_sim():
    # 60 weeks covers all of 2024 and the start of 2025, enough for year-on-year SQL
    return simulate(seed=7, n_weeks=60)


@pytest.fixture(scope="session")
def small_db(small_sim, tmp_path_factory):
    path = tmp_path_factory.mktemp("db") / "test.db"
    load_sqlite(small_sim, path)
    return path
