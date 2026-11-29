"""End-to-end study: download every universe, race every method, write reports/."""

from __future__ import annotations

import json
import logging
import time

import numpy as np
import pandas as pd
from scipy.special import erfc

from .backtest import (
    LABELS,
    METHODS,
    PAIR_METHODS,
    base_cost,
    borrow_rate,
    returns,
    run_backtest,
    trim_rampup,
)
from .config import Config
from .data import download_prices, load_prices, load_universe
from .data.prices import cost_rates
from .metrics import deflated_sharpe, sharpe, summary, trade_summary

log = logging.getLogger(__name__)

UNIVERSE_NAMES = {"us": "US stocks", "etf": "ETFs", "futures": "Futures", "fx": "FX", "rates": "Treasury curve"}


def periods(cfg: Config) -> dict:
    h = cfg["backtest"]["holdout_start"]
    return {"full": (None, None), "2000-2009": (None, "2009-12-31"), "2010-2019": ("2010-01-01", "2019-12-31"),
            "2020-now": ("2020-01-01", None), "pre-holdout": (None, str(pd.Timestamp(h) - pd.Timedelta(days=1))[:10]),
            "holdout": (h, None)}


def download_all(cfg: Config) -> None:
    for u in cfg["data"]["universes"]:
        try:
            download_prices(cfg, u)
        except Exception as e:  # one failed source should not stop the others
            log.error("download failed for %s: %s", u, e)


def _dir(cfg: Config, name: str):
    p = cfg.reports_dir / name
    p.mkdir(parents=True, exist_ok=True)
    return p


def run_residual_for(cfg: Config, u: str, px: pd.DataFrame, costs: pd.DataFrame | None):
    from .residual import run_residual

    if u == "us":
        etf = load_prices(cfg, "etf")
        uni = load_universe(cfg, u)
        fmap = {t: cfg["universes"]["us"]["factor_etf"].get(s) for t, s in uni.sectors.items()}
        return run_residual(px, cfg, u, factors=etf, factor_map=fmap, costs=costs)
    return run_residual(px, cfg, u, n_pcs=cfg["residual"]["n_pcs"][u], costs=costs)


def run_study(cfg: Config, universes: list[str] | None = None, methods: list[str] | None = None) -> None:
    universes = universes or cfg["data"]["universes"]
    methods = methods or METHODS
    t0 = time.time()
    for u in universes:
        px, uni = load_prices(cfg, u), load_universe(cfg, u)
        costs = cost_rates(cfg, u, px)
        for m in methods:
            t = time.time()
            if m == "residual":
                res = run_residual_for(cfg, u, px, costs)
                res["daily"].round(8).to_csv(_dir(cfg, "daily") / f"{u}_{m}.csv.gz")
                res["trades"].to_csv(_dir(cfg, "trades") / f"{u}_{m}.csv.gz", index=False)
                log.info("%s %s: %d trades in %.0fs", u, m, len(res["trades"]), time.time() - t)
                continue
            res = run_backtest(px, uni.sectors, m, cfg, u, costs, diagnostics=m != "random")
            res.daily.round(8).to_csv(_dir(cfg, "daily") / f"{u}_{m}.csv.gz")
            res.trades.to_csv(_dir(cfg, "trades") / f"{u}_{m}.csv.gz", index=False)
            res.pairs.to_csv(_dir(cfg, "pairs") / f"{u}_{m}.csv.gz", index=False)
            log.info("%s %s: %d trades in %.0fs", u, m, len(res.trades), time.time() - t)
            if m == "random":
                placebo_band(cfg, u, px, uni, costs)
    from .replication import run_chan

    chan = run_chan(cfg, load_prices(cfg, "etf"))
    pd.concat({k: v["series"] for k, v in chan.items()}, names=["window"]).round(8) \
        .to_csv(_dir(cfg, "daily") / "chan_ewa_ewc.csv.gz")
    write_tables(cfg)
    log.info("study finished in %.1f min", (time.time() - t0) / 60)


def placebo_band(cfg: Config, u: str, px: pd.DataFrame, uni, costs) -> None:
    """Many random-pair portfolios: their net Sharpe ratios, pass rates and monthly equity percentiles."""
    rows, eqs = [], []
    for seed in range(cfg["backtest"]["placebo_seeds"]):
        r = run_backtest(px, uni.sectors, "random", cfg, u, costs, seed=seed + 1)
        d = trim_rampup(r.daily, cfg)
        ret = returns(d, cfg, u)
        pr = pass_rate(r.pairs, cfg, u)
        rows.append({"seed": seed + 1, "sharpe": sharpe(ret), "ann_return": ret.mean() * 252, **pr})
        eqs.append(ret.resample("ME").sum())
    pd.DataFrame(rows).to_csv(_dir(cfg, "placebo") / f"{u}_seeds.csv", index=False)
    m = pd.concat(eqs, axis=1)
    eq = (1 + m).cumprod()
    band = eq.quantile([0.05, 0.5, 0.95], axis=1).T
    band.columns = ["p05", "p50", "p95"]
    band.round(6).to_csv(_dir(cfg, "placebo") / f"{u}_band.csv")


# ----------------------------------------------------------------------------- loading

def load_daily(cfg: Config, universe: str, method: str) -> pd.DataFrame | None:
    p = cfg.reports_dir / "daily" / f"{universe}_{method}.csv.gz"
    if not p.exists():
        return None
    d = pd.read_csv(p, index_col=0, parse_dates=True)
    return d if method == "residual" else trim_rampup(d, cfg)


def load_trades(cfg: Config, universe: str, method: str) -> pd.DataFrame | None:
    p = cfg.reports_dir / "trades" / f"{universe}_{method}.csv.gz"
    if not p.exists():
        return None
    t = pd.read_csv(p, parse_dates=["open", "close"])
    if "cohort" in t:
        t["cohort"] = pd.to_datetime(t.cohort)
    return t


def load_pairs(cfg: Config, universe: str, method: str) -> pd.DataFrame | None:
    p = cfg.reports_dir / "pairs" / f"{universe}_{method}.csv.gz"
    return pd.read_csv(p, parse_dates=["cohort"]) if p.exists() else None


def market_returns(cfg: Config) -> pd.Series:
    return load_prices(cfg, "etf")["SPY"].pct_change()


def _slice(s, a, b):
    return s.loc[(a or s.index[0]):(b or s.index[-1])]


# ----------------------------------------------------------------------------- tables

def pass_rate(pairs: pd.DataFrame | None, cfg: Config, u: str, start=None, end=None) -> dict:
    """Share of selected pair-windows that made money out of sample, net of the base cost."""
    if pairs is None or pairs.empty:
        return {"pair_windows": 0, "traded_share": np.nan, "pass_rate": np.nan, "avg_net_per_pair": np.nan}
    p = pairs
    if start is not None:
        p = p[(p.cohort >= start) & (p.cohort <= end)]
    net = p.oos_gross - base_cost(cfg, u) * p.oos_tc_units - borrow_rate(cfg, u) * p.oos_short
    traded = p.n_trades > 0
    return {"pair_windows": int(len(p)), "traded_share": float(traded.mean()) if len(p) else np.nan,
            "pass_rate": float((net[traded] > 0).mean()) if traded.any() else np.nan,
            "avg_net_per_pair": float(net[traded].mean()) if traded.any() else np.nan}


def summary_table(cfg: Config) -> pd.DataFrame:
    """Every universe x method x basis x cost model x period."""
    mkt = market_returns(cfg)
    rows = []
    for u in cfg["data"]["universes"]:
        for m in METHODS:
            d = load_daily(cfg, u, m)
            if d is None or d.empty:
                continue
            tr, pr = load_trades(cfg, u, m), load_pairs(cfg, u, m)
            for basis in ("committed", "employed"):
                for costs, kw in (("gross", dict(cost_bps=0.0, borrow_bps=0.0)), ("net", {}),
                                  ("net_est", dict(model="estimated"))):
                    if basis == "employed" and costs == "net_est":
                        continue
                    r = returns(d, cfg, u, basis=basis, **kw)
                    for per, (a, b) in periods(cfg).items():
                        rr = _slice(r, a, b)
                        if len(rr) < 120:
                            continue
                        row = {"universe": u, "method": m, "basis": basis, "costs": costs, "period": per,
                               "start": str(rr.index[0].date()), "end": str(rr.index[-1].date())}
                        row.update(summary(rr, mkt))
                        if basis == "committed" and costs == "net":
                            if tr is not None and len(tr):
                                tt = tr[(tr.open >= rr.index[0]) & (tr.open <= rr.index[-1])]
                                row.update(trade_summary(tt) if "gross_return" in tt else {"trades": len(tt)})
                            if m != "residual":
                                row.update(pass_rate(pr, cfg, u, rr.index[0], rr.index[-1]))
                        rows.append(row)
    return pd.DataFrame(rows)


def placebo_table(cfg: Config, tab: pd.DataFrame) -> pd.DataFrame:
    """Each method's net Sharpe and pass rate against the random-pair placebo distribution."""
    rows = []
    for u in cfg["data"]["universes"]:
        p = cfg.reports_dir / "placebo" / f"{u}_seeds.csv"
        if not p.exists():
            continue
        seeds = pd.read_csv(p)
        q = tab[(tab.universe == u) & (tab.basis == "committed") & (tab.costs == "net") & (tab.period == "full")]
        for r in q.itertuples():
            rows.append({"universe": u, "method": r.method, "sharpe": r.sharpe,
                         "placebo_p05": seeds.sharpe.quantile(0.05), "placebo_median": seeds.sharpe.median(),
                         "placebo_p95": seeds.sharpe.quantile(0.95),
                         "p_vs_placebo": float((seeds.sharpe >= r.sharpe).mean()),
                         "pass_rate": getattr(r, "pass_rate", np.nan),
                         "placebo_pass_rate": seeds.pass_rate.median()})
    return pd.DataFrame(rows)


def cost_table(cfg: Config) -> pd.DataFrame:
    """Net Sharpe at each flat cost level, plus the break-even cost per leg and side."""
    rows = []
    for u in cfg["data"]["universes"]:
        for m in METHODS:
            d = load_daily(cfg, u, m)
            if d is None or d.empty:
                continue
            be = (d.pnl - borrow_rate(cfg, u) * d.short).sum() / d.tc_units.sum() * 1e4
            row = {"universe": u, "method": m, "breakeven_bps": be, "base_bps": cfg["universes"][u]["base_bps"],
                   "turnover_per_year": d.tc_units.sum() / d.slots.mean() / (len(d) / 252)}
            for c in cfg["costs"]["flat_bps"]:
                row[f"sharpe_{c:g}bp"] = sharpe(returns(d, cfg, u, c))
            row["sharpe_estimated"] = sharpe(returns(d, cfg, u, model="estimated"))
            rows.append(row)
    return pd.DataFrame(rows)


def decay_table(cfg: Config) -> pd.DataFrame:
    """Why pairs die: in-sample vs out-of-sample P&L per pair window and cointegration persistence."""
    rows = []
    for u in cfg["data"]["universes"]:
        for m in PAIR_METHODS:
            p = load_pairs(cfg, u, m)
            if p is None or p.empty or p.is_gross.isna().all():
                continue
            c, b = base_cost(cfg, u), borrow_rate(cfg, u)
            is_net = p.is_gross - c * p.is_tc_units - b * p.is_short
            oos_net = p.oos_gross - c * p.oos_tc_units - b * p.oos_short
            rows.append({"universe": u, "method": m, "pair_windows": len(p),
                         "in_sample_net": float(is_net.mean()), "out_of_sample_net": float(oos_net.mean()),
                         "still_cointegrated": float((p.p_after < 0.05).mean()),
                         "median_half_life": float(p.half_life.median())})
    return pd.DataFrame(rows)


def reversion_probability(z: np.ndarray, half_life: np.ndarray, horizon: np.ndarray) -> np.ndarray:
    """P(an Ornstein-Uhlenbeck spread at z stationary sds reaches its mean within `horizon` days).

    For dX = -k X dt + s dW, hitting 0 from x0 is a Brownian first passage after
    the time change tau = s^2 (e^{2kt} - 1) / 2k, which gives
    P = erfc(|z| / sqrt(2 (e^{2kt} - 1))) with z = x0 / (s / sqrt(2k)).
    """
    k = np.log(2) / np.asarray(half_life, dtype=float)
    g = np.expm1(2 * k * np.asarray(horizon, dtype=float))
    with np.errstate(invalid="ignore", divide="ignore"):
        return erfc(np.abs(z) / np.sqrt(2 * g))


def calibration_table(cfg: Config, method: str = "cointegration") -> pd.DataFrame:
    """Out-of-sample check of the reversion probability: predicted at entry vs realised convergence."""
    rows = []
    for u in cfg["data"]["universes"]:
        t, p = load_trades(cfg, u, method), load_pairs(cfg, u, method)
        if t is None or p is None or t.empty:
            continue
        t = t.merge(p[["cohort", "y", "x", "half_life"]], on=["cohort", "y", "x"], how="left")
        t = t[np.isfinite(t.half_life) & (t.half_life > 0)]
        horizon = (t.days_left - cfg["backtest"]["delay"]).clip(lower=1)
        t = t.assign(p_hat=reversion_probability(t.z_entry.to_numpy(), t.half_life.to_numpy(), horizon.to_numpy()))
        t["bin"] = pd.cut(t.p_hat, [0, 0.5, 0.7, 0.8, 0.9, 0.95, 1.0], include_lowest=True)
        g = t.groupby("bin", observed=True).agg(trades=("p_hat", "size"), predicted=("p_hat", "mean"),
                                                realised=("converged", "mean")).reset_index()
        g["bin"] = g["bin"].astype(str)
        g.insert(0, "universe", u)
        rows.append(g)
    return pd.concat(rows) if rows else pd.DataFrame()


def write_tables(cfg: Config) -> None:
    from .literature import literature_table
    from .report import write_results_md
    from .webpage import example_trade

    tab = summary_table(cfg)
    full_net = (tab.basis == "committed") & (tab.costs == "net") & (tab.period == "full")
    trials = tab[full_net].sharpe.tolist()   # every universe x method run counts as a trial
    dsr = []
    for row in tab.itertuples():
        if row.costs != "net":
            dsr.append(np.nan)
            continue
        d = load_daily(cfg, row.universe, row.method)
        r = _slice(returns(d, cfg, row.universe, basis=row.basis), row.start, row.end)
        dsr.append(deflated_sharpe(r, trials))
    tab["dsr"] = dsr
    tab.insert(2, "label", tab.method.map(LABELS))
    rd = cfg.reports_dir
    tab.round(6).to_csv(rd / "summary.csv", index=False)
    placebo_table(cfg, tab).round(4).to_csv(rd / "placebo.csv", index=False)
    cost_table(cfg).round(4).to_csv(rd / "cost_sensitivity.csv", index=False)
    decay_table(cfg).round(5).to_csv(rd / "decay.csv", index=False)
    pd.concat([calibration_table(cfg, m).assign(method=m) for m in ("cointegration", "scanner")]) \
        .round(4).to_csv(rd / "reversion_calibration.csv", index=False)
    literature_table().to_csv(rd / "literature.csv", index=False)
    chan_table(cfg).round(4).to_csv(rd / "replication_chan.csv", index=False)
    tr = load_trades(cfg, "us", "cointegration")
    if tr is not None:
        ex = example_trade(cfg, load_prices(cfg, "us"), tr)
        if ex:
            (rd / "example_trade.json").write_text(json.dumps(ex))
    write_results_md(cfg)


def chan_table(cfg: Config) -> pd.DataFrame:
    p = cfg.reports_dir / "daily" / "chan_ewa_ewc.csv.gz"
    if not p.exists():
        return pd.DataFrame()
    df = pd.read_csv(p, index_col=[0, 1], parse_dates=[1])
    rows = []
    for w in df.index.get_level_values(0).unique():
        s = df.loc[w]
        for c in ("gross", "net"):
            row = {"window": w, "costs": c, "start": str(s.index[0].date()), "end": str(s.index[-1].date())}
            row.update(summary(s[c]))
            rows.append(row)
    return pd.DataFrame(rows)


# ----------------------------------------------------------------------------- live book

def latest_pairs(cfg: Config, universe: str, method: str = "scanner",
                 prices: pd.DataFrame | None = None) -> pd.DataFrame:
    """Pairs a method would select from the latest formation window, with today's z-score.

    The z-score is measured against the formation window itself, so it describes
    today's divergence; the reversion probabilities use the formation half-life.
    """
    from . import stats
    from .backtest import select_pairs

    px = prices if prices is not None else load_prices(cfg, universe)
    uni = load_universe(cfg, universe)
    us = cfg["universes"][universe]
    f = cfg["backtest"]["formation_days"]
    form_df = px.iloc[-f:]
    form_df = form_df.loc[:, form_df.notna().all() & (form_df.min() >= us.get("min_price", 0.0)) & (form_df.min() > 0)]
    form = form_df.to_numpy(float)
    m = "cointegration" if method == "kalman" else method
    pairs = select_pairs(m, form, uni.sectors.reindex(form_df.columns).fillna("other").to_numpy(), cfg,
                         us["same_sector"], None, base_cost(cfg, universe), borrow_rate(cfg, universe))
    rows = []
    cols = list(form_df.columns)
    lp = np.log(form)
    for p in pairs:
        if m in ("distance", "random"):
            n = form[:, [p.y, p.x]] / form[0, [p.y, p.x]]
            spread = n[:, 0] - n[:, 1]
            z = (spread[-1] - spread.mean()) / spread.std(ddof=1)
        else:
            spread = lp[:, p.y] - p.beta * lp[:, p.x] - p.alpha
            z = spread[-1] / p.sigma
        hl = stats.half_life(spread)[0]
        rows.append({"y": cols[p.y], "x": cols[p.x], "group": uni.sectors.get(cols[p.y], ""),
                     "beta": p.beta, "pvalue": p.pvalue, "qvalue": p.qvalue, "half_life": hl, "z_now": z,
                     "p_revert_20d": float(reversion_probability(np.array([z]), np.array([hl]), np.array([20]))[0]),
                     "signal": "short spread" if z > cfg["backtest"]["entry_z"]
                     else "long spread" if z < -cfg["backtest"]["entry_z"] else "no trade"})
    out = pd.DataFrame(rows)
    out.attrs["as_of"] = str(px.index[-1].date())
    return out
