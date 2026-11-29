"""Build the results page: one self-contained HTML file with every number inlined.

The same page is the Streamlit app's home view and the static page from
`make web`, so both always show the same results.
"""

from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

import numpy as np
import pandas as pd

from .backtest import LABELS, METHODS
from .config import Config
from .pipeline import load_daily, load_trades

PLACEHOLDER = "__CPTE_DATA__"


def _r(x, d=5):
    a = np.round(np.asarray(x, dtype=float), d)
    return [None if not np.isfinite(v) else float(v) for v in a.ravel()]


def _records(df: pd.DataFrame, d: int = 5) -> list[dict]:
    return json.loads(df.round(d).to_json(orient="records"))


def monthly_components(daily: pd.DataFrame, cfg: Config, universe: str) -> dict:
    """Monthly sums of daily return components, linear in the cost rate so the page can re-price costs."""
    from .backtest import borrow_rate

    borrow = borrow_rate(cfg, universe)
    out = {}
    for basis, den in (("committed", daily.slots), ("employed", daily.held.where(daily.held > 0))):
        comp = pd.DataFrame({"g": daily.pnl / den, "t": daily.tc_units / den * 1e-4,
                             "b": borrow * daily.short / den}).fillna(0.0)
        m = comp.resample("ME").sum()
        out[basis] = {k: _r(m[k], 7) for k in m.columns}
    out["months"] = [d.strftime("%Y-%m") for d in m.index]
    return out


def example_trade(cfg: Config, prices: pd.DataFrame, trades: pd.DataFrame) -> dict | None:
    """A recent completed cointegration trade drawn as z-score with bands, for the 'how it works' chart."""
    from .stats import ols_hedge

    bt = cfg["backtest"]
    t = trades[(trades.converged) & (trades.gross_return > 0) & (trades.days.between(10, 60))]
    if t.empty:
        return None
    row = t.sort_values("close").iloc[-1]
    idx = prices.index
    s = idx.get_loc(row.cohort)
    form = np.log(prices[[row.y, row.x]].iloc[s - bt["formation_days"]:s])
    alpha, beta = ols_hedge(form[[row.y]].to_numpy(), form[[row.x]].to_numpy())
    resid = form[row.y] - alpha[0] - beta[0] * form[row.x]
    sd = resid.std(ddof=1)
    win = np.log(prices[[row.y, row.x]].iloc[s - 60:min(s + bt["trading_days"], len(idx))])
    z = (win[row.y] - alpha[0] - beta[0] * win[row.x]) / sd
    return {"y": row.y, "x": row.x, "sector": row.sector, "beta": float(beta[0]),
            "dates": [d.strftime("%Y-%m-%d") for d in z.index], "z": _r(z, 3),
            "trading_start": str(row.cohort.date()), "open": str(row.open.date()), "close": str(row.close.date()),
            "side": int(row.side), "gross_return": float(row.gross_return), "days": int(row.days),
            "entry_z": bt["entry_z"]}


def build_page_data(cfg: Config, latest: dict | None = None) -> dict:
    from .data import load_universe
    from .pipeline import UNIVERSE_NAMES

    rd = cfg.reports_dir
    summ = pd.read_csv(rd / "summary.csv")
    data = {"meta": {"generated": str(dt.date.today()), "rules": cfg["backtest"], "labels": LABELS,
                     "methods": METHODS, "universe_names": UNIVERSE_NAMES,
                     "base_bps": {u: cfg["universes"][u]["base_bps"] for u in cfg["data"]["universes"]},
                     "borrow_bps": {u: cfg["universes"][u]["borrow_bps"] for u in cfg["data"]["universes"]},
                     "scanner": cfg["scanner"]}}
    data["universes"] = {}
    for u in cfg["data"]["universes"]:
        uni = load_universe(cfg, u)
        q = summ[(summ.universe == u) & (summ.period == "full")]
        if q.empty:
            continue
        block = {"n_tickers": len(uni.tickers), "groups": sorted(uni.sectors.unique().tolist()),
                 "tickers": uni.tickers, "methods": {}, "trades": {}, "start": q.start.min(), "end": q.end.max()}
        for m in METHODS:
            d = load_daily(cfg, u, m)
            if d is None or d.empty:
                continue
            block["methods"][m] = monthly_components(d, cfg, u)
            tr = load_trades(cfg, u, m)
            if tr is not None and len(tr) and "y" in tr:
                hist = np.histogram(tr.days.clip(upper=126), bins=[0, 2, 5, 10, 20, 40, 60, 90, 127])[0]
                top = (tr.assign(pair=tr.y + " / " + tr.x).groupby("pair")
                       .agg(trades=("days", "size"), avg_days=("days", "mean"),
                            win=("gross_return", lambda s: (s > 0).mean()),
                            total=("gross_return", "sum"), sector=("sector", "first"))
                       .sort_values("trades", ascending=False).head(10).reset_index())
                block["trades"][m] = {"hist": hist.tolist(), "top": _records(top, 4)}
        band = rd / "placebo" / f"{u}_band.csv"
        if band.exists():
            b = pd.read_csv(band, index_col=0, parse_dates=True)
            block["placebo_band"] = {"months": [d.strftime("%Y-%m") for d in b.index],
                                     **{c: _r(b[c], 5) for c in b.columns}}
        data["universes"][u] = block
    keep = ["universe", "method", "basis", "costs", "period", "start", "end", "ann_return", "ann_vol", "sharpe",
            "monthly_mean", "t_stat_nw", "max_drawdown", "pct_months_up", "beta_mkt", "corr_mkt", "trades_per_year",
            "avg_days", "win_rate", "converged", "pass_rate", "traded_share", "pair_windows", "avg_net_per_pair", "dsr"]
    data["summary"] = _records(summ[[c for c in keep if c in summ.columns]])
    for name in ("cost_sensitivity", "placebo", "decay", "reversion_calibration", "replication_chan"):
        p = rd / f"{name}.csv"
        if p.exists():
            data[name] = _records(pd.read_csv(p))
    data["literature"] = json.loads(pd.read_csv(rd / "literature.csv").to_json(orient="records"))
    ch = rd / "daily" / "chan_ewa_ewc.csv.gz"
    if ch.exists():
        df = pd.read_csv(ch, index_col=[0, 1], parse_dates=[1])
        chan = {}
        for w in df.index.get_level_values(0).unique():
            s = df.loc[w]
            wk = s[["gross", "net"]].resample("W-FRI").sum()
            chan[w] = {"dates": [d.strftime("%Y-%m-%d") for d in wk.index],
                       "gross": _r(np.cumprod(1 + wk.gross) - 1, 4), "net": _r(np.cumprod(1 + wk.net) - 1, 4)}
        data["chan"] = chan
    ex = rd / "example_trade.json"
    if ex.exists():
        data["example"] = json.loads(ex.read_text())
    if latest:
        data["latest"] = latest
    return data


def latest_block(cfg: Config) -> dict:
    """Pairs the engine would pick from the latest formation window, per universe."""
    from .pipeline import latest_pairs

    out = {}
    for u in cfg["data"]["universes"]:
        try:
            from .data import load_prices

            px = load_prices(cfg, u, download_if_missing=False)
            lp = latest_pairs(cfg, u, "scanner", px)
            watch = latest_pairs(cfg, u, "cointegration", px)
            watch = watch.reindex(watch.z_now.abs().sort_values(ascending=False).index).head(10) if len(watch) else watch
            out[u] = {"as_of": lp.attrs.get("as_of"), "rows": _records(lp, 4), "watch": _records(watch, 4)}
        except Exception:  # the page still renders without the live table
            out[u] = []
    return out


def render_page(cfg: Config, template: Path, data: dict | None = None) -> str:
    html = Path(template).read_text(encoding="utf-8")
    payload = json.dumps(data or build_page_data(cfg, latest_block(cfg)), separators=(",", ":")).replace("</", "<\\/")
    return html.replace(PLACEHOLDER, payload)
