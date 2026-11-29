"""Performance statistics: Sharpe, Newey-West t-stats, drawdowns, probabilistic / deflated Sharpe."""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats as st

DAYS = 252


def sharpe(r: pd.Series) -> float:
    r = r.dropna()
    sd = r.std(ddof=1)
    return float(r.mean() / sd * np.sqrt(DAYS)) if sd > 0 else float("nan")


def max_drawdown(r: pd.Series) -> float:
    eq = (1 + r.fillna(0)).cumprod()
    return float((eq / eq.cummax() - 1).min())


def monthly(r: pd.Series) -> pd.Series:
    return (1 + r).resample("ME").prod() - 1


def newey_west_t(x: pd.Series, lags: int = 6) -> float:
    """t-statistic of the mean with Newey-West (Bartlett) standard errors."""
    x = np.asarray(x.dropna(), dtype=float)
    n = len(x)
    if n < 3:
        return float("nan")
    u = x - x.mean()
    s = u @ u / n
    for lag in range(1, min(lags, n - 1) + 1):
        s += 2 * (1 - lag / (lags + 1)) * (u[lag:] @ u[:-lag]) / n
    return float(x.mean() / np.sqrt(s / n))


def probabilistic_sharpe(r: pd.Series, benchmark_sr: float = 0.0) -> float:
    """P(true Sharpe > benchmark) given skew and kurtosis (Bailey & Lopez de Prado 2012). Per-period SR."""
    r = r.dropna()
    n = len(r)
    sr = r.mean() / r.std(ddof=1)
    g3, g4 = st.skew(r), st.kurtosis(r, fisher=False)
    den = np.sqrt(max(1 - g3 * sr + (g4 - 1) / 4 * sr ** 2, 1e-12))
    return float(st.norm.cdf((sr - benchmark_sr) * np.sqrt(n - 1) / den))


def deflated_sharpe(r: pd.Series, trial_srs: list[float]) -> float:
    """Deflated Sharpe ratio: PSR against the expected max Sharpe of N independent trials.

    ``trial_srs`` are the *annualised* Sharpe ratios of every variant tried.
    """
    trial = np.asarray([s for s in trial_srs if np.isfinite(s)]) / np.sqrt(DAYS)
    n = len(trial)
    if n < 2:
        return probabilistic_sharpe(r)
    g = 0.5772156649
    v = trial.var(ddof=1)
    sr0 = np.sqrt(v) * ((1 - g) * st.norm.ppf(1 - 1 / n) + g * st.norm.ppf(1 - 1 / (n * np.e)))
    return probabilistic_sharpe(r, sr0)


def summary(r: pd.Series, market: pd.Series | None = None) -> dict:
    r = r.dropna()
    m = monthly(r)
    out = {
        "ann_return": float(r.mean() * DAYS),
        "ann_vol": float(r.std(ddof=1) * np.sqrt(DAYS)),
        "sharpe": sharpe(r),
        "monthly_mean": float(m.mean()),
        "t_stat_nw": newey_west_t(m),
        "max_drawdown": max_drawdown(r),
        "pct_months_up": float((m > 0).mean()),
        "worst_month": float(m.min()),
        "skew_monthly": float(st.skew(m)) if len(m) > 2 else float("nan"),
    }
    if market is not None:
        mk = market.reindex(r.index).fillna(0)
        cov = np.cov(r, mk)
        out["beta_mkt"] = float(cov[0, 1] / cov[1, 1])
        out["corr_mkt"] = float(np.corrcoef(r, mk)[0, 1])
    return out


def trade_summary(trades: pd.DataFrame) -> dict:
    if trades.empty:
        return {"trades": 0}
    years = max((trades.close.max() - trades.open.min()).days / 365.25, 1e-9)
    return {
        "trades": int(len(trades)),
        "trades_per_year": float(len(trades) / years),
        "avg_days": float(trades.days.mean()),
        "win_rate": float((trades.gross_return > 0).mean()),
        "converged": float(trades.converged.mean()),
        "avg_trade_gross": float(trades.gross_return.mean()),
    }
