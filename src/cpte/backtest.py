"""Rolling formation / trading backtest with overlapping monthly portfolios (GGR design).

Every ``cohort_every`` days a new portfolio is formed from the previous
``formation_days`` of prices only, then traded for ``trading_days``. Up to
``n_pairs`` slots each hold $1 of capital; unused slots sit in cash, so the
*committed-capital* return counts idle money exactly as Gatev et al. (2006)
do. The *employed-capital* return divides by the slots actually trading.
The strategy return on a day is the average over active portfolios.

Pair methods (all rules pre-registered, see configs/default.toml):

- ``distance``      GGR: smallest sum of squared differences of normalised prices.
- ``cointegration`` Engle-Granger p < 0.05 and beta > 0, ranked by SSD (Rad et al. 2016).
- ``johansen``      Johansen trace test at 5% among the 100 closest pairs, ranked by SSD.
- ``kalman``        the cointegration pairs, traded on a Kalman-filter hedge ratio (Chan 2013).
- ``scanner``       every pair in the universe; Benjamini-Hochberg FDR on Engle-Granger,
                    half-life filter, then a forward check on the last third of the formation
                    window (hedge fitted on the first two thirds only): the spread must stay
                    stationary and the rule must make money after costs there.
- ``random``        placebo: random pairs on the distance rule (many seeds give a band).

The single-stock residual strategy of Avellaneda & Lee lives in ``residual.py``.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

import numpy as np
import pandas as pd
from statsmodels.tsa.adfvalues import mackinnonp

from . import stats
from .config import Config
from .kalman import kalman_regression
from .trading import Rule, beta_notional, desired_positions, simulate

log = logging.getLogger(__name__)

PAIR_METHODS = ["distance", "cointegration", "johansen", "kalman", "scanner", "random"]
METHODS = PAIR_METHODS + ["residual"]
LABELS = {"distance": "Distance (GGR)", "cointegration": "Cointegration (Engle-Granger)",
          "johansen": "Johansen", "kalman": "Kalman hedge", "scanner": "Scanner (FDR + forward check)",
          "random": "Random pairs (placebo)", "residual": "Residual reversion (Avellaneda-Lee)"}


@dataclass
class Pair:
    y: int            # dependent leg (column index)
    x: int            # hedge leg
    ssd: float
    alpha: float = 0.0
    beta: float = 1.0
    sigma: float = 1.0
    pvalue: float = np.nan
    qvalue: float = np.nan
    half_life: float = np.nan
    score: float = np.nan  # scanner: net P&L of the rule on the validation third


def base_cost(cfg: Config, universe: str) -> float:
    """Flat headline cost per leg per side for a universe, as a fraction of notional."""
    return cfg["universes"][universe]["base_bps"] / 1e4


def borrow_rate(cfg: Config, universe: str) -> float:
    return cfg["universes"][universe]["borrow_bps"] / 1e4 / 252


# ----------------------------------------------------------------------------- selection

def bh_qvalues(p: np.ndarray) -> np.ndarray:
    """Benjamini-Hochberg adjusted p-values (q-values)."""
    p = np.asarray(p, dtype=float)
    n = len(p)
    if n == 0:
        return p
    order = np.argsort(p)
    ranked = p[order] * n / np.arange(1, n + 1)
    q = np.minimum.accumulate(ranked[::-1])[::-1]
    out = np.empty(n)
    out[order] = np.minimum(q, 1.0)
    return out


def _rule(cfg: Config) -> Rule:
    bt = cfg["backtest"]
    return Rule(bt["entry_z"], bt["exit_z"], delay=int(bt["delay"]))


def _validate(logp: np.ndarray, form: np.ndarray, y: int, x: int, cfg: Config, cost: float, borrow: float):
    """Forward check inside the formation window: fit on the first part, trade the last part."""
    sc = cfg["scanner"]
    T = len(logp)
    s = int(round(T * (1 - sc["validation_share"])))
    a, b = stats.ols_hedge(logp[:s, [y]], logp[:s, [x]])
    a, b = float(a[0]), float(b[0])
    if b <= 0:
        return None
    est = logp[:s, y] - a - b * logp[:s, x]
    sd = est.std(ddof=1)
    val = logp[s:, y] - a - b * logp[s:, x]
    t = stats.adf_t(val[:, None])[0]
    p = mackinnonp(t, regression="n", N=1)
    if p > sc["validation_adf_p"]:
        return None
    seg = form[s - 1:]
    rets = seg[1:] / seg[:-1] - 1
    d = desired_positions(val / sd, _rule(cfg))
    res = simulate(rets[:, y], rets[:, x], d, lambda k: beta_notional(b), int(cfg["backtest"]["delay"]))
    net = res.pnl.sum() - cost * res.tc_units.sum() - borrow * res.short.sum()
    return net


def select_pairs(method: str, form: np.ndarray, groups: np.ndarray, cfg: Config, same_sector: bool = True,
                 rng: np.random.Generator | None = None, cost: float = 5e-4, borrow: float = 0.0) -> list[Pair]:
    """Choose up to n_pairs pairs from one formation window of prices (T x n, no NaN)."""
    bt = cfg["backtest"]
    n_pairs, level = bt["n_pairs"], bt["pvalue"]
    norm = form / form[0]
    i, j = stats.all_pairs(groups, same_sector and method != "scanner")
    if len(i) == 0:
        return []
    d = stats.ssd(norm, i, j)
    order = np.argsort(d)
    if method == "distance":
        return [Pair(int(i[k]), int(j[k]), float(d[k])) for k in order[:n_pairs]]
    if method == "random":
        rng = rng or np.random.default_rng(0)
        pick = rng.choice(len(i), size=min(n_pairs, len(i)), replace=False)
        return [Pair(int(i[k]), int(j[k]), float(d[k])) for k in pick]
    logp = np.log(form)
    if method == "johansen":
        out = []
        for k in order[:100]:
            ok, beta, _ = stats.johansen(logp[:, i[k]], logp[:, j[k]], level)
            if ok and beta > 0:
                e = logp[:, i[k]] - beta * logp[:, j[k]]
                out.append(Pair(int(i[k]), int(j[k]), float(d[k]), float(e.mean()), beta,
                                float(e.std(ddof=1)), np.nan, np.nan, float(stats.half_life(e)[0])))
            if len(out) == n_pairs:
                break
        return out
    eg = stats.engle_granger(logp, i, j)
    yy = np.where(eg["flip"], j, i)
    xx = np.where(eg["flip"], i, j)
    if method in ("cointegration", "kalman"):
        keep = (eg["pvalue"] < level) & (eg["beta"] > 0)
        out = []
        for k in order:
            if keep[k]:
                e = logp[:, yy[k]] - eg["alpha"][k] - eg["beta"][k] * logp[:, xx[k]]
                out.append(Pair(int(yy[k]), int(xx[k]), float(d[k]), float(eg["alpha"][k]), float(eg["beta"][k]),
                                float(eg["sigma"][k]), float(eg["pvalue"][k]), np.nan, float(stats.half_life(e)[0])))
                if len(out) == n_pairs:
                    break
        return out
    if method != "scanner":
        raise ValueError(method)
    sc = cfg["scanner"]
    q = bh_qvalues(eg["pvalue"])
    keep = np.flatnonzero((q <= sc["fdr_q"]) & (eg["beta"] > 0))
    if len(keep) == 0:
        return []
    resid = logp[:, yy[keep]] - eg["alpha"][keep] - eg["beta"][keep] * logp[:, xx[keep]]
    hl = stats.half_life(resid)
    ok = (hl >= 1) & (hl <= sc["max_half_life"])
    keep, hl = keep[ok], hl[ok]
    keep_order = np.argsort(eg["pvalue"][keep], kind="stable")[: sc["max_candidates"]]
    cands = []
    for kk in keep_order:
        k = keep[kk]
        score = _validate(logp, form, int(yy[k]), int(xx[k]), cfg, cost, borrow)
        if score is not None and score > 0:
            cands.append(Pair(int(yy[k]), int(xx[k]), float(d[k]), float(eg["alpha"][k]), float(eg["beta"][k]),
                              float(eg["sigma"][k]), float(eg["pvalue"][k]), float(q[k]), float(hl[kk]), float(score)))
    cands.sort(key=lambda p: -p.score)
    out, used = [], {}
    for p in cands:
        if used.get(p.y, 0) >= sc["max_pairs_per_ticker"] or used.get(p.x, 0) >= sc["max_pairs_per_ticker"]:
            continue
        out.append(p)
        used[p.y] = used.get(p.y, 0) + 1
        used[p.x] = used.get(p.x, 0) + 1
        if len(out) == n_pairs:
            break
    return out


# ----------------------------------------------------------------------------- one portfolio

def _signal(method: str, form: np.ndarray, trade: np.ndarray, p: Pair, cfg: Config):
    """z-score over a window, the trading rule, an optional mask and the notional function."""
    bt, kc = cfg["backtest"], cfg["kalman"]
    delay = int(bt["delay"])
    if method in ("distance", "random"):
        fn = form[:, [p.y, p.x]] / form[0, [p.y, p.x]]
        sd = np.std(fn[:, 0] - fn[:, 1], ddof=1)
        tn = trade[:, [p.y, p.x]] / form[-1, [p.y, p.x]]   # re-normalised at trading start
        return (tn[:, 0] - tn[:, 1]) / sd, _rule(cfg), None, (lambda k: (1.0, -1.0))
    if method == "kalman":
        ly = np.log(np.concatenate([form[:, p.y], trade[:, p.y]]))
        lx = np.log(np.concatenate([form[:, p.x], trade[:, p.x]]))
        kf = kalman_regression(ly, lx, delta=kc["delta"], ve=p.sigma ** 2, state0=(p.beta, p.alpha), p0=1e-2)
        m = len(form)
        betas = kf.beta[m:]
        return kf.z[m:], Rule(kc["entry_z"], kc["exit_z"], delay=delay), betas > 0, \
            (lambda k, b=betas: beta_notional(b[max(k, 0)]))
    z = (np.log(trade[:, p.y]) - p.beta * np.log(trade[:, p.x]) - p.alpha) / p.sigma
    return z, _rule(cfg), None, (lambda k, b=p.beta: beta_notional(b))


def trade_cohort(method: str, form: np.ndarray, trade: np.ndarray, pairs: list[Pair], cfg: Config,
                 costs: np.ndarray | None = None) -> tuple:
    """Trade selected pairs over one window. ``trade`` holds prices for the days after formation.

    ``costs`` (same shape as ``trade``) are per-leg cost rates for the cost model.
    Returns summed daily arrays (pnl, tc_units, tc_cost, short, held), the trade
    list and one diagnostics row per pair.
    """
    delay = int(cfg["backtest"]["delay"])
    full = np.vstack([form[-1:], trade])          # last formation close is the reference
    rets = full[1:] / full[:-1] - 1
    n = len(trade)
    agg = np.zeros((5, n))
    trades, diags = [], []
    for slot, p in enumerate(pairs):
        z, rule, allowed, notional = _signal(method, form, trade, p, cfg)
        d = desired_positions(z, rule, allowed)
        cy = costs[:, p.y] if costs is not None else None
        cx = costs[:, p.x] if costs is not None else None
        res = simulate(rets[:, p.y], rets[:, p.x], d, notional, delay, cy, cx)
        agg += np.vstack([res.pnl, res.tc_units, res.tc_cost, res.short, res.held])
        for t0, t1, side, gross, tcu, tcc, sh in res.trades:
            k_sig = max(t1 - delay, 0)
            conv = bool((side == 1 and z[k_sig] >= -rule.exit_z) or (side == -1 and z[k_sig] <= rule.exit_z))
            trades.append((slot, p.y, p.x, t0, t1, side, gross, tcu, tcc, sh, conv, float(z[max(t0 - delay, 0)])))
        diags.append((res.pnl.sum(), res.tc_units.sum(), res.tc_cost.sum(), res.short.sum(), len(res.trades)))
    return agg, trades, diags


def _decay_diagnostics(form: np.ndarray, trade: np.ndarray, pairs: list[Pair], cfg: Config) -> list[tuple]:
    """Why pairs die: is the pair still cointegrated in the trading window, and how did the rule do in-sample?"""
    out = []
    lf, lt = np.log(form), np.log(trade)
    rets_f = form[1:] / form[:-1] - 1
    for p in pairs:
        if len(trade) >= 60:
            eg = stats.engle_granger(lt[:, [p.y, p.x]], np.array([0]), np.array([1]))
            p_after = float(eg["pvalue"][0])
        else:
            p_after = np.nan
        # in-sample: the same rule on the formation window it was fitted on (look-ahead by design)
        a, b = stats.ols_hedge(lf[:, [p.y]], lf[:, [p.x]])
        e = lf[:, p.y] - a[0] - b[0] * lf[:, p.x]
        z = (e / e.std(ddof=1))[1:]
        d = desired_positions(z, _rule(cfg))
        res = simulate(rets_f[:, p.y], rets_f[:, p.x], d, lambda k, bb=float(b[0]): beta_notional(bb),
                       int(cfg["backtest"]["delay"]))
        out.append((p_after, res.pnl.sum(), res.tc_units.sum(), res.short.sum()))
    return out


# ----------------------------------------------------------------------------- full backtest

@dataclass
class BacktestResult:
    daily: pd.DataFrame     # per date: pnl, tc_units, tc_cost, short, held, slots (summed over cohorts)
    trades: pd.DataFrame
    pairs: pd.DataFrame     # every selected pair per cohort, with out-of-sample outcome and diagnostics


def cohort_starts(index: pd.DatetimeIndex, cfg: Config) -> list[int]:
    """Row positions where a trading window starts (the formation window is the rows before it)."""
    bt = cfg["backtest"]
    return list(range(bt["formation_days"], len(index) - 1, bt["cohort_every"]))


def run_backtest(prices: pd.DataFrame, sectors: pd.Series, method: str, cfg: Config, universe: str = "us",
                 costs: pd.DataFrame | None = None, seed: int = 0, end: str | None = None,
                 diagnostics: bool = False) -> BacktestResult:
    """Run one pair method over the whole price history; every cohort selects from past data only."""
    bt = cfg["backtest"]
    us = cfg["universes"][universe]
    f, n_trade, n_pairs = bt["formation_days"], bt["trading_days"], bt["n_pairs"]
    px = prices if end is None else prices.loc[:end]
    idx = px.index
    vals = px.to_numpy(dtype=float)
    cvals = costs.reindex(index=idx, columns=px.columns).to_numpy(float) if costs is not None else None
    tick = np.array(px.columns)
    grp = sectors.reindex(px.columns).fillna("other").to_numpy()
    cost, borrow = base_cost(cfg, universe), borrow_rate(cfg, universe)
    agg = np.zeros((len(idx), 6))  # pnl, tc_units, tc_cost, short, held, slots
    trade_rows, pair_rows = [], []
    for c, s in enumerate(cohort_starts(idx, cfg)):
        form = vals[s - f:s]
        ok = np.isfinite(form).all(0) & (np.nan_to_num(form, nan=0).min(0) >= us.get("min_price", 0.0)) \
            & (np.nan_to_num(form, nan=1).min(0) > 0)
        cols = np.flatnonzero(ok)
        e = min(s + n_trade, len(idx))
        agg[s:e, 5] += n_pairs
        if len(cols) < 2:
            continue
        trade = pd.DataFrame(vals[s:e][:, cols]).ffill().to_numpy()
        tc = None if cvals is None else np.nan_to_num(cvals[s - 1:e - 1][:, cols], nan=cost)  # yesterday's estimate
        rng = np.random.default_rng(seed * 100_003 + c)
        pairs = select_pairs(method, form[:, cols], grp[cols], cfg, us["same_sector"], rng, cost, borrow)
        if not pairs:
            continue
        a, trades, diags = trade_cohort(method, form[:, cols], trade, pairs, cfg, tc)
        agg[s:e, :5] += a.T
        dec = _decay_diagnostics(form[:, cols], trade, pairs, cfg) if diagnostics else [(np.nan,) * 4] * len(pairs)
        for p, dg, dc in zip(pairs, diags, dec):
            pair_rows.append((idx[s], tick[cols[p.y]], tick[cols[p.x]], grp[cols[p.y]], grp[cols[p.x]], p.ssd, p.beta,
                              p.pvalue, p.qvalue, p.half_life, p.score, *dg, *dc))
        for _slot, y, x, t0, t1, side, gross, tcu, tcc, sh, conv, z0 in trades:
            trade_rows.append((idx[s], tick[cols[y]], tick[cols[x]], grp[cols[y]], idx[s + t0], idx[s + t1], t1 - t0,
                               side, gross, tcu, tcc, sh, conv, z0, e - (s + t0)))
    daily = pd.DataFrame(agg, index=idx, columns=["pnl", "tc_units", "tc_cost", "short", "held", "slots"])
    daily = daily[daily.slots > 0]
    trades = pd.DataFrame(trade_rows, columns=["cohort", "y", "x", "sector", "open", "close", "days", "side",
                                               "gross_return", "tc_units", "tc_cost", "short_days", "converged",
                                               "z_entry", "days_left"])
    pairs = pd.DataFrame(pair_rows, columns=["cohort", "y", "x", "sector_y", "sector_x", "ssd", "beta", "pvalue",
                                             "qvalue", "half_life", "score", "oos_gross", "oos_tc_units", "oos_tc_cost",
                                             "oos_short", "n_trades", "p_after", "is_gross", "is_tc_units",
                                             "is_short"])
    return BacktestResult(daily, trades, pairs)


def returns(daily: pd.DataFrame, cfg: Config, universe: str, cost_bps: float | None = None,
            borrow_bps: float | None = None, basis: str = "committed", model: str = "flat") -> pd.Series:
    """Daily net strategy return from the summed slot accounting.

    model ``flat``: cost_bps per leg per side (default: the universe's base cost);
    model ``estimated``: the per-leg spread-estimate cost model.
    committed: P&L over all capital of the active portfolios (idle slots earn zero);
    employed:  P&L over the slots that held or traded a position that day.
    """
    cost = base_cost(cfg, universe) if cost_bps is None else cost_bps / 1e4
    borrow = borrow_rate(cfg, universe) if borrow_bps is None else borrow_bps / 1e4 / 252
    tc = daily.tc_cost if model == "estimated" else cost * daily.tc_units
    net = daily.pnl - tc - borrow * daily.short
    if basis == "committed":
        return net / daily.slots
    return (net / daily.held.where(daily.held > 0)).fillna(0.0)


def trim_rampup(daily: pd.DataFrame, cfg: Config) -> pd.DataFrame:
    """Drop the first months, before all overlapping portfolios are live."""
    bt = cfg["backtest"]
    full = bt["n_pairs"] * (bt["trading_days"] // bt["cohort_every"])
    ok = daily.slots >= full
    return daily.loc[ok.idxmax():] if ok.any() else daily


# ----------------------------------------------------------------------------- one pair, for exploration

def single_pair(prices: pd.DataFrame, method: str, cfg: Config) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Back-to-back formation / trading windows for one pair (columns y, x), always trading it.

    Unlike the portfolio backtest the pair is not screened, so this shows how
    the trading rule behaves on a pair you choose, not how a strategy would
    have picked it. Returns daily (pnl, tc_units, short, held, z) and trades.
    """
    bt = cfg["backtest"]
    f, n = bt["formation_days"], bt["trading_days"]
    px = prices.dropna()
    vals = px.to_numpy(float)
    rows, trows = [], []
    for s in range(f, len(px) - 1, n):
        form, trade = vals[s - f:s], vals[s:min(s + n, len(px))]
        lp = np.log(form)
        alpha, beta = stats.ols_hedge(lp[:, [0]], lp[:, [1]])
        e = lp[:, 0] - alpha[0] - beta[0] * lp[:, 1]
        p = Pair(0, 1, 0.0, float(alpha[0]), float(beta[0]), float(e.std(ddof=1)), np.nan, np.nan,
                 float(stats.half_life(e)[0]))
        if method in ("cointegration", "johansen", "kalman", "scanner") and p.beta <= 0:
            continue
        m = "cointegration" if method in ("johansen", "scanner") else method
        a, trades, _ = trade_cohort(m, form, trade, [p], cfg)
        ly, lx = np.log(trade[:, 0]), np.log(trade[:, 1])
        z = (ly - p.beta * lx - p.alpha) / p.sigma
        idx = px.index[s:s + len(trade)]
        rows.append(pd.DataFrame({"pnl": a[0], "tc_units": a[1], "short": a[3], "held": a[4], "z": z,
                                  "beta": p.beta}, index=idx))
        for _, _, _, t0, t1, side, gross, *_ in trades:
            trows.append((idx[t0], idx[t1], t1 - t0, "long spread" if side > 0 else "short spread", gross))
    daily = pd.concat(rows) if rows else pd.DataFrame()
    return daily, pd.DataFrame(trows, columns=["open", "close", "days", "side", "gross_return"])
