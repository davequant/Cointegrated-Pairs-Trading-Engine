import numpy as np
import pandas as pd
import pytest

from cpte.config import load_config


@pytest.fixture
def cfg(tmp_path):
    c = load_config()
    c["paths"]["data_dir"] = str(tmp_path / "data")
    c["paths"]["reports_dir"] = str(tmp_path / "reports")
    c["backtest"]["formation_days"] = 120
    c["backtest"]["trading_days"] = 60
    c["backtest"]["cohort_every"] = 20
    c["backtest"]["n_pairs"] = 3
    return c


def make_prices(n_days=700, seed=0):
    """Synthetic universe: 3 cointegrated pairs in sector A, 4 independent random walks in sector B."""
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2010-01-01", periods=n_days)
    cols, sect = {}, {}
    for k in range(3):
        common = np.cumsum(rng.normal(0, 0.01, n_days))
        ou = np.zeros(n_days)
        for t in range(1, n_days):
            ou[t] = 0.85 * ou[t - 1] + rng.normal(0, 0.01)
        cols[f"A{k}y"] = 50 * np.exp(common + ou)
        cols[f"A{k}x"] = 40 * np.exp(common)
        sect[f"A{k}y"] = sect[f"A{k}x"] = f"A{k}"
    for k in range(4):
        cols[f"B{k}"] = 30 * np.exp(np.cumsum(rng.normal(0, 0.012, n_days)))
        sect[f"B{k}"] = "B"
    return pd.DataFrame(cols, index=idx), pd.Series(sect)


@pytest.fixture
def synthetic():
    return make_prices()
