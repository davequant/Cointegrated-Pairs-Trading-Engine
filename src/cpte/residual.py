"""Residual mean reversion (Avellaneda & Lee 2010), on any universe.

Each day, for every asset with a full window of returns:

1. regress its last ``window`` daily returns on factor returns: its sector
   ETF (the paper's ETF version, used for US stocks) or the top principal
   components of the universe (the PCA version, used elsewhere);
2. cumulate the residuals into X, fit an AR(1) / Ornstein-Uhlenbeck process,
   and keep the asset only if it mean-reverts fast enough (kappa > min_kappa);
3. compute the s-score  s = -(m - mean(m)) / sigma_eq  and trade it with the
   paper's bands: open long below -1.25, open short above +1.25, close a long
   above -0.50 and a short below +0.75.

A position is $1 in the asset against its factor hedge, so the P&L is the
next day's residual return. Signals use data to the close of day t and the
trade happens at the close of t + delay, like the pair methods. Capital is
$1 per eligible asset (committed) or per open position (employed). Hedge
legs are charged their gross notional when a position opens or closes; the
small daily hedge rebalancing is not charged.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from .config import Config


def _ols_multi(y: np.ndarray, F: np.ndarray):
    """Regression of every column of y (T x n) on the shared factors [1, F] (F is T x k)."""
    X = np.column_stack([np.ones(len(F)), F])
    coef, *_ = np.linalg.lstsq(X, y, rcond=None)
    return coef[0], coef[1:], y - X @ coef


def _ou_scores(eps: np.ndarray, min_kappa: float):
    """s-scores and eligibility from residual returns (T x n), Avellaneda-Lee appendix."""
    X = np.cumsum(eps, axis=0)
    a_, b_ = X[:-1], X[1:]
    am, bm = a_.mean(0), b_.mean(0)
    da = a_ - am
    b = (da * (b_ - bm)).sum(0) / (da ** 2).sum(0)
    a = bm - b * am
    zeta = b_ - a - b * a_
    with np.errstate(invalid="ignore", divide="ignore"):
        kappa = -np.log(b) * 252
        m = a / (1 - b)
        seq = np.sqrt(zeta.var(0, ddof=1) / (1 - b ** 2))
    ok = (b > 0) & (b < 1) & np.isfinite(kappa) & (kappa > min_kappa) & (seq > 0)
    mc = m - np.nanmean(np.where(ok, m, np.nan)) if ok.any() else m
    s = np.where(ok, -mc / seq, np.nan)
    return s, ok, kappa


def run_residual(prices: pd.DataFrame, cfg: Config, universe: str, factors: pd.DataFrame | None = None,
                 factor_map: dict | None = None, n_pcs: int = 3, costs: pd.DataFrame | None = None) -> dict:
    """Backtest the residual strategy. ``factors`` + ``factor_map`` (asset -> factor column) select the
    ETF version; otherwise the top ``n_pcs`` principal components of the window are the factors."""
    rc, bt = cfg["residual"], cfg["backtest"]
    W, delay = rc["window"], int(bt["delay"])
    rets = prices.pct_change(fill_method=None)
    if factors is not None:
        frets = factors.pct_change(fill_method=None).reindex(rets.index)
    R = rets.to_numpy(float)
    C = None if costs is None else costs.reindex(index=prices.index, columns=prices.columns).to_numpy(float)
    T, n = R.shape
    names = list(prices.columns)
    s_all = np.full((T, n), np.nan)
    beta_store = [None] * T
    for t in range(W, T):
        win = R[t - W + 1:t + 1]
        ok = np.isfinite(win).all(0)
        if factors is not None:
            fcols = [factor_map.get(a) for a in names]
            have = np.array([f is not None and f in frets.columns for f in fcols])
            ok &= have
            if ok.sum() < 2:
                continue
            idx = np.flatnonzero(ok)
            F = np.column_stack([frets[fcols[i]].to_numpy()[t - W + 1:t + 1] for i in idx])
            good = np.isfinite(F).all(0)
            idx, F = idx[good], F[:, good]
            y = win[:, idx]
            fm, ym = F.mean(0), y.mean(0)
            beta = ((F - fm) * (y - ym)).sum(0) / ((F - fm) ** 2).sum(0)
            eps = y - (ym - beta * fm) - beta * F
            beta_store[t] = ("etf", idx, beta, [fcols[i] for i in idx])
        else:
            idx = np.flatnonzero(ok)
            if len(idx) <= n_pcs + 1:
                continue
            y = win[:, idx]
            sd = y.std(0, ddof=1)
            Z = (y - y.mean(0)) / sd
            vals, vecs = np.linalg.eigh(np.corrcoef(Z, rowvar=False))
            Q = vecs[:, ::-1][:, :n_pcs] / sd[:, None]        # eigenportfolio weights (assets x k)
            F = y @ Q
            _, B, eps = _ols_multi(y, F)                     # B: k x assets
            beta_store[t] = ("pca", idx, B, Q)
        s, elig, _ = _ou_scores(eps, rc["min_kappa"])
        s_all[t, idx] = np.where(elig, s, np.nan)

    # positions from s-scores, with the paper's bands
    pos = np.zeros((T, n))
    cur = np.zeros(n)
    for t in range(T):
        s = s_all[t]
        fin = np.isfinite(s)
        new = cur.copy()
        new[(cur == 0) & fin & (s < -rc["open_z"])] = 1
        new[(cur == 0) & fin & (s > rc["open_z"])] = -1
        new[(cur == 1) & (~fin | (s > -rc["close_long_z"]))] = 0
        new[(cur == -1) & (~fin | (s < rc["close_short_z"]))] = 0
        cur = new
        pos[t] = cur
    held = np.zeros((T, n))
    held[delay:] = pos[:-delay] if delay else pos

    # daily residual returns with yesterday's hedge, and hedge gross notional per asset
    pnl = np.zeros(T)
    gross_h = np.zeros((T, n))
    for t in range(W + 1, T):
        info = beta_store[t - 1]
        if info is None:
            continue
        kind, idx, B, extra = info
        h = held[t - 1, idx]
        if not h.any():
            continue
        r = R[t, idx]
        if kind == "etf":
            fr = np.array([frets[f].iat[t] for f in extra])
            res = r - B * fr
            gross_h[t - 1, idx] = np.abs(B)
        else:
            Q = extra
            rr = np.nan_to_num(R[t, idx])
            res = r - (rr @ Q) @ B
            hedge_w = Q @ B                                   # assets x assets: hedge weights of each residual
            gross_h[t - 1, idx] = np.abs(hedge_w).sum(0)
        pnl[t] = np.nansum(h * res)
    dh = np.abs(np.diff(np.vstack([np.zeros((1, n)), held]), axis=0))
    gh = pd.DataFrame(gross_h).replace(0, np.nan).ffill().fillna(1.0).to_numpy()
    tc_units = (dh * (1 + gh)).sum(1)
    cmat = np.nan_to_num(C, nan=np.nanmedian(C)) if C is not None else np.zeros((T, n))
    tc_cost = (dh * cmat * (1 + gh)).sum(1)
    short = np.where(held > 0, gh, np.where(held < 0, 1.0, 0.0)).sum(1)
    n_elig = np.isfinite(s_all).sum(1).astype(float)
    n_elig = pd.Series(n_elig).replace(0, np.nan).ffill().to_numpy()
    daily = pd.DataFrame({"pnl": pnl, "tc_units": tc_units, "tc_cost": tc_cost, "short": short,
                          "held": np.maximum((held != 0).sum(1), (dh > 0).sum(1)).astype(float),
                          "slots": n_elig}, index=prices.index).iloc[W + 1:].dropna()
    # trades: one row per open-to-close episode of each asset
    rows = []
    for j in range(n):
        hj = held[:, j]
        chg = np.flatnonzero(np.diff(np.concatenate([[0], hj])) != 0)
        for a, b in zip(chg[:-1], chg[1:]):
            if hj[a] != 0:
                rows.append((names[j], prices.index[a], prices.index[b], b - a, int(hj[a])))
    trades = pd.DataFrame(rows, columns=["asset", "open", "close", "days", "side"])
    return {"daily": daily, "trades": trades, "s": pd.DataFrame(s_all, index=prices.index, columns=names)}
