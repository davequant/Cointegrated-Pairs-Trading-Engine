"""Write reports/RESULTS.md from the saved study tables."""

from __future__ import annotations

import pandas as pd

from .backtest import LABELS, METHODS
from .config import Config

NAMES = {"us": "US stocks", "etf": "ETFs", "futures": "Futures", "fx": "FX", "rates": "Treasury curve"}


def _pct(x, d=2):
    return "" if pd.isna(x) else f"{x * 100:+.{d}f}%"


def _f(x, d=2):
    return "" if pd.isna(x) else f"{x:.{d}f}"


def _be(x):
    return "" if pd.isna(x) else ("loses before costs" if x < 0 else f"{x:.1f}")


def _md(df: pd.DataFrame) -> str:
    cols = list(df.columns)
    lines = ["| " + " | ".join(map(str, cols)) + " |", "|" + "---|" * len(cols)]
    lines += ["| " + " | ".join(str(v) for v in row) + " |" for row in df.itertuples(index=False)]
    return "\n".join(lines)


def _get(tab, u, m, basis, costs, period, col):
    v = tab[(tab.universe == u) & (tab.method == m) & (tab.basis == basis) & (tab.costs == costs)
            & (tab.period == period)]
    return v[col].iloc[0] if len(v) and col in v else float("nan")


def headline(tab: pd.DataFrame, plc: pd.DataFrame, cost: pd.DataFrame, u: str) -> pd.DataFrame:
    rows = []
    for m in METHODS:
        if tab[(tab.universe == u) & (tab.method == m)].empty:
            continue
        pp = plc[(plc.universe == u) & (plc.method == m)]
        cc = cost[(cost.universe == u) & (cost.method == m)]
        rows.append({
            "Method": LABELS[m],
            "Gross Sharpe": _f(_get(tab, u, m, "committed", "gross", "full", "sharpe")),
            "Net Sharpe": _f(_get(tab, u, m, "committed", "net", "full", "sharpe")),
            "Net Sharpe, spread model": _f(_get(tab, u, m, "committed", "net_est", "full", "sharpe")),
            "Holdout net Sharpe": _f(_get(tab, u, m, "committed", "net", "holdout", "sharpe")),
            "Net / yr": _pct(_get(tab, u, m, "committed", "net", "full", "ann_return")),
            "Pass rate": _pct(_get(tab, u, m, "committed", "net", "full", "pass_rate"), 0).lstrip("+"),
            "p vs placebo": _f(pp.p_vs_placebo.iloc[0]) if len(pp) and m != "random" else "",
            "Break-even (bp)": _be(cc.breakeven_bps.iloc[0]) if len(cc) else "",
            "DSR": _f(_get(tab, u, m, "committed", "net", "full", "dsr")),
        })
    return pd.DataFrame(rows)


def write_results_md(cfg: Config) -> None:
    rd = cfg.reports_dir
    tab = pd.read_csv(rd / "summary.csv")
    plc = pd.read_csv(rd / "placebo.csv") if (rd / "placebo.csv").exists() else pd.DataFrame(
        columns=["universe", "method", "p_vs_placebo"])
    cost = pd.read_csv(rd / "cost_sensitivity.csv")
    bt = cfg["backtest"]
    parts = ["# Results", "",
             f"Rules: {bt['formation_days']}-day formation, {bt['trading_days']}-day trading, a new portfolio each "
             f"month (six overlap), up to {bt['n_pairs']} pairs, open at {bt['entry_z']:g} sd, close at the mean, "
             "trade one day after the signal. Returns are long-short excess returns on committed capital. "
             "'Net' uses each universe's flat base cost per leg per side (stocks 5 bp, ETFs 3 bp, futures, FX "
             "and Treasuries 1 bp) plus borrow fees on short stocks and ETFs; 'spread model' charges commission "
             "plus half the Abdi-Ranaldo spread estimated from daily highs and lows. Pass rate: share of selected "
             f"pair windows that made money out of sample, net of costs. Holdout: {bt['holdout_start']} onward. "
             "p vs placebo: share of 20 random-pair portfolios with a higher net Sharpe. DSR: deflated Sharpe "
             "ratio across every universe and method run.", ""]
    for u in cfg["data"]["universes"]:
        h = headline(tab, plc, cost, u)
        if h.empty:
            continue
        q = tab[(tab.universe == u) & (tab.period == "full")]
        parts += [f"## {NAMES.get(u, u)} ({q.start.min()} to {q.end.max()})", "", _md(h), ""]
    per = tab[(tab.basis == "committed") & (tab.costs == "net")]
    piv = per.pivot_table(index=["universe", "method"], columns="period", values="sharpe")
    piv = piv[[c for c in ("2000-2009", "2010-2019", "2020-now", "holdout") if c in piv.columns]].round(2)
    piv = piv.reset_index()
    piv["method"] = piv.method.map(LABELS)
    parts += ["## Net Sharpe ratio by period", "", _md(piv), ""]
    dec = rd / "decay.csv"
    if dec.exists():
        d = pd.read_csv(dec)
        d["method"] = d.method.map(LABELS)
        parts += ["## Why pairs die: in-sample vs out-of-sample", "",
                  "Average net P&L per selected pair window (per $1 per leg) when the rule is run on the formation "
                  "window it was fitted on, against the next six months; and the share of pairs still "
                  "cointegrated (Engle-Granger p < 0.05) in the trading window.", "", _md(d.round(4)), ""]
    cal = rd / "reversion_calibration.csv"
    if cal.exists():
        c = pd.read_csv(cal)
        parts += ["## Reversion probability: predicted at entry vs realised", "", _md(c.round(3)), ""]
    ch = rd / "replication_chan.csv"
    if ch.exists():
        t = pd.read_csv(ch)[["window", "costs", "start", "end", "ann_return", "sharpe", "max_drawdown"]]
        parts += ["## Replication: Chan (2013) EWA/EWC Kalman pair", "", _md(t.round(3)), ""]
    lit = pd.read_csv(rd / "literature.csv")[["study", "sample", "method", "basis", "gross", "net", "sharpe"]].fillna("")
    parts += ["## Published results for comparison", "", _md(lit), ""]
    (rd / "RESULTS.md").write_text("\n".join(parts), encoding="utf-8")
