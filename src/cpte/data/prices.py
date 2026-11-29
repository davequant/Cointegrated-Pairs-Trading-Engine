"""Daily prices for every universe, cached as gzipped CSV under data/.

Sources (all free, no key):

- Yahoo Finance: stocks, ETFs, futures (continuous front month) and FX spot.
  Closes are split- and dividend-adjusted. FX pairs quoted as USD per foreign
  unit (``invert`` flips e.g. USDJPY into JPY in dollars).
- FRED: constant-maturity Treasury yields, turned into total-return indices
  of a par bond at each maturity (see ``treasury_index``).

Alongside the closes, each Yahoo universe stores a bid-ask spread estimate
per ticker per day from daily highs, lows and closes (Abdi & Ranaldo 2017),
used by the cost model. Vendor data stays local and is never committed.
"""

from __future__ import annotations

import io
import logging
import time
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from ..config import Config

log = logging.getLogger(__name__)


@dataclass
class Universe:
    name: str
    table: pd.DataFrame  # index ticker; columns sector, symbol, invert

    @property
    def sectors(self) -> pd.Series:
        return self.table["sector"]

    @property
    def tickers(self) -> list[str]:
        return list(self.table.index)

    @property
    def settings(self) -> dict:
        return self._settings

    def with_settings(self, s: dict) -> Universe:
        self._settings = s
        return self


def load_universe(cfg: Config, name: str) -> Universe:
    df = pd.read_csv(cfg.configs_dir / f"universe_{name}.csv").set_index("ticker")
    if "symbol" not in df:
        df["symbol"] = df.index
    df["invert"] = df["invert"].fillna(0).astype(bool) if "invert" in df else False
    return Universe(name, df).with_settings(cfg["universes"][name])


def prices_path(cfg: Config, name: str) -> Path:
    return cfg.data_dir / f"prices_{name}.csv.gz"


def spread_path(cfg: Config, name: str) -> Path:
    return cfg.data_dir / f"spread_{name}.csv.gz"


# ----------------------------------------------------------------------------- Yahoo

def _yahoo(symbols: list[str], start: str) -> pd.DataFrame:
    import yfinance as yf

    for attempt in range(4):
        try:
            raw = yf.download(symbols, start=start, auto_adjust=True, progress=False, threads=True,
                              group_by="column")
            if len(raw):
                if not isinstance(raw.columns, pd.MultiIndex):
                    raw.columns = pd.MultiIndex.from_product([raw.columns, symbols])
                return raw
        except Exception as e:  # network hiccup: back off and retry
            log.warning("Yahoo download failed (%s), retry %d", e, attempt + 1)
        time.sleep(2 ** attempt)
    raise RuntimeError("Yahoo Finance download failed after 4 attempts")


def abdi_ranaldo(high: pd.DataFrame, low: pd.DataFrame, close: pd.DataFrame, window: int = 63) -> pd.DataFrame:
    """Bid-ask spread estimate from daily high, low and close (Abdi & Ranaldo 2017), as a fraction of price.

    s^2 = 4 E[(c_t - eta_t)(c_t - eta_{t+1})], eta = mid-range in logs, averaged
    over a rolling window; negative estimates are set to zero. Uses only data
    up to day t+1, and the backtest lags it one more day before use.
    """
    c, eta = np.log(close), (np.log(high) + np.log(low)) / 2
    prod = (c - eta) * (c - eta.shift(-1))
    s2 = 4 * prod.rolling(window, min_periods=window // 2).mean()
    return np.sqrt(s2.clip(lower=0)).shift(1)


def _download_yahoo(cfg: Config, uni: Universe) -> tuple[pd.DataFrame, pd.DataFrame]:
    tab = uni.table
    raw = _yahoo(list(tab.symbol), cfg["data"]["start"])
    field = {k: raw[k].reindex(columns=list(tab.symbol)) for k in ("Close", "High", "Low")}
    for k in field:
        f = field[k]
        f.columns = list(tab.index)
        f.index = pd.DatetimeIndex(f.index).tz_localize(None).normalize()
        inv = tab.invert.to_numpy()
        f.loc[:, inv] = 1.0 / f.loc[:, inv]
        field[k] = f.sort_index()
    if tab.invert.any():  # inverting swaps high and low
        inv = list(tab.index[tab.invert])
        field["High"][inv], field["Low"][inv] = field["Low"][inv].copy(), field["High"][inv].copy()
    close = field["Close"]
    spread = abdi_ranaldo(field["High"], field["Low"], close)
    return close, spread


# ----------------------------------------------------------------------------- FRED

def fred_series(series_id: str, start: str) -> pd.Series:
    """One FRED series via the public fredgraph CSV (no key). Uses the default requests user agent."""
    import requests

    url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={series_id}&cosd={start}"
    for attempt in range(4):
        try:
            r = requests.get(url, timeout=60)
            r.raise_for_status()
            df = pd.read_csv(io.StringIO(r.text), index_col=0, parse_dates=True, na_values=".")
            return df.iloc[:, 0].astype(float)
        except Exception as e:
            log.warning("FRED %s failed (%s), retry %d", series_id, e, attempt + 1)
            time.sleep(2 ** attempt)
    raise RuntimeError(f"FRED download failed for {series_id}")


def treasury_index(yield_pct: pd.Series, maturity: float) -> pd.Series:
    """Total-return index of a constant-maturity par Treasury from its daily yield.

    Daily return = carry - modified duration * dy + 1/2 convexity * dy^2, with
    duration and convexity of a semi-annual par bond at yesterday's yield. Gaps
    in the yield series stay gaps.
    """
    y = yield_pct / 100
    yl = y.shift(1).clip(lower=1e-4)
    n = 2 * maturity
    v = 1 + yl / 2
    dur = (1 - v ** (-n)) / yl                        # modified duration of a par bond
    conv = 2 * (1 - v ** (-n)) / yl ** 2 - 2 * n * v ** (-n - 1) / yl   # convexity of a par bond
    dy = y - y.shift(1)
    days = y.index.to_series().diff().dt.days.fillna(1)
    r = yl * days / 365 - dur * dy + 0.5 * conv * dy ** 2
    idx = 100 * (1 + r).where(r.notna(), 1.0).cumprod()
    return idx.where(y.notna())


def _download_fred(cfg: Config, uni: Universe) -> pd.DataFrame:
    cols = {}
    for t, row in uni.table.iterrows():
        mat = float(row.symbol.replace("DGS", ""))
        cols[t] = treasury_index(fred_series(row.symbol, cfg["data"]["start"]), mat)
    return pd.DataFrame(cols).sort_index()


# ----------------------------------------------------------------------------- public API

def download_prices(cfg: Config, name: str) -> pd.DataFrame:
    """Download (or refresh) one universe and cache closes and spread estimates."""
    uni = load_universe(cfg, name)
    if uni.settings.get("source", "yahoo") == "fred":
        close, spread = _download_fred(cfg, uni), None
    else:
        close, spread = _download_yahoo(cfg, uni)
    close = close.dropna(how="all", axis=1)
    close = close[(close.index.dayofweek < 5) & (close.notna().mean(axis=1) >= 0.5)]  # drop weekend / holiday stubs
    close = close.loc[:, close.notna().sum() >= 300]
    missing = sorted(set(uni.tickers) - set(close.columns))
    if missing:
        log.warning("%s: no usable data for %s", name, ", ".join(missing))
    close.round(6).to_csv(prices_path(cfg, name), compression="gzip")
    if spread is not None:
        spread.reindex(index=close.index, columns=close.columns).round(6).to_csv(spread_path(cfg, name), compression="gzip")
    log.info("%s: %d series, %s to %s", name, close.shape[1], close.index[0].date(), close.index[-1].date())
    return close


def load_prices(cfg: Config, name: str, download_if_missing: bool = True) -> pd.DataFrame:
    p = prices_path(cfg, name)
    if not p.exists():
        if not download_if_missing:
            raise FileNotFoundError(p)
        return download_prices(cfg, name)
    return pd.read_csv(p, index_col=0, parse_dates=True)


def cost_rates(cfg: Config, name: str, prices: pd.DataFrame) -> pd.DataFrame:
    """Cost per leg per side, as a fraction of notional, for every ticker and day.

    commission + half the estimated spread, clipped to the universe's floor and
    cap. Universes without a spread estimate (FRED, futures) pay the floor.
    """
    s = cfg["universes"][name]
    floor, cap, comm = s["floor_bps"] / 1e4, s["cap_bps"] / 1e4, s["commission_bps"] / 1e4
    p = spread_path(cfg, name)
    if s.get("spread_model", "none") == "abdi_ranaldo" and p.exists():
        sp = pd.read_csv(p, index_col=0, parse_dates=True).reindex(index=prices.index, columns=prices.columns)
        c = (comm + sp / 2).clip(lower=floor, upper=cap)
        # no estimate yet (first weeks of a series, or bad highs/lows): charge the universe default
        return c.fillna(s["default_bps"] / 1e4)
    return pd.DataFrame(max(floor, comm), index=prices.index, columns=prices.columns)
