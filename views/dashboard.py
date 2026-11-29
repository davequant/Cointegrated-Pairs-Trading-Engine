"""Streamlit dashboard: interactive views over the saved study and live prices."""

from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from cpte import pipeline, stats
from cpte.backtest import LABELS, METHODS, PAIR_METHODS, base_cost, borrow_rate, returns, single_pair
from cpte.config import load_config
from cpte.data import load_prices
from cpte.kalman import kalman_regression
from cpte.metrics import monthly, summary

cfg = load_config()
COLORS = {"distance": "#6ea2ff", "cointegration": "#3cc3c9", "johansen": "#b195f0", "kalman": "#f08a70",
          "scanner": "#e6bd4c", "residual": "#7fd18b", "random": "#8f9aa3"}
UNI = pipeline.UNIVERSE_NAMES
TEMPLATE = "plotly_dark"


def fig_layout(fig: go.Figure, height: int = 420, **kw) -> go.Figure:
    fig.update_layout(template=TEMPLATE, height=height, margin=dict(l=50, r=20, t=30, b=40),
                      legend=dict(orientation="h", y=-0.15), paper_bgcolor="rgba(0,0,0,0)",
                      plot_bgcolor="rgba(0,0,0,0)", **kw)
    return fig


@st.cache_data(ttl=6 * 3600, show_spinner="Loading prices...")
def prices(universe: str) -> pd.DataFrame:
    try:
        return load_prices(cfg, universe)
    except Exception as e:  # network or source failure
        st.error(f"Prices for {UNI.get(universe, universe)} could not be loaded: {e}")
        return pd.DataFrame()


@st.cache_data
def daily(universe: str, method: str):
    return pipeline.load_daily(cfg, universe, method)


@st.cache_data
def trades(universe: str, method: str):
    return pipeline.load_trades(cfg, universe, method)


@st.cache_data
def pairs(universe: str, method: str):
    return pipeline.load_pairs(cfg, universe, method)


@st.cache_data
def report(name: str):
    p = cfg.reports_dir / name
    return pd.read_csv(p) if p.exists() else None


def available(universe: str) -> list[str]:
    return [m for m in METHODS if (cfg.reports_dir / "daily" / f"{universe}_{m}.csv.gz").exists()]


def zline(fig: go.Figure, band: float) -> None:
    for lvl in (band, -band):
        fig.add_hline(y=lvl, line_dash="dot", line_color="#f08a70")
    fig.add_hline(y=0, line_color="#93a3ad")


PAGES = ["Method race", "Strategy backtest", "Pair Lab", "Today's signals", "Why pairs die", "Trades",
         "Published results"]
page = st.sidebar.radio("Page", PAGES)
st.sidebar.caption("Backtests are research on historical data and do not guarantee future performance. "
                   "Nothing here is investment advice.")

summ = report("summary.csv")
if summ is None:
    st.error("No saved study found. Run `make backtest` first.")
    st.stop()
universes = [u for u in cfg["data"]["universes"] if u in set(summ.universe)]

# ----------------------------------------------------------------------------- method race
if page == "Method race":
    st.title("Method race")
    st.write("Seven ways to pick and trade relative value, run on five markets with only past data, the next "
             "day's prices and each market's trading costs. Every method has to beat random pairs.")
    c = st.columns(3)
    costs = c[0].selectbox("Costs", ["net", "gross", "net_est"],
                           format_func={"net": "After base costs", "gross": "Before costs",
                                        "net_est": "After spread-model costs"}.get)
    period = c[1].selectbox("Period", ["full", "2000-2009", "2010-2019", "2020-now", "holdout"])
    stat = c[2].selectbox("Statistic", ["sharpe", "ann_return", "pass_rate"],
                          format_func={"sharpe": "Sharpe ratio", "ann_return": "Return / yr",
                                       "pass_rate": "Pass rate (net)"}.get)
    q = summ[(summ.basis == "committed") & (summ.costs == costs) & (summ.period == period)]
    if stat not in q:
        st.info("This statistic is only saved for the after-base-costs view.")
        st.stop()
    piv = q.pivot_table(index="method", columns="universe", values=stat).reindex(
        index=[m for m in METHODS if m in set(q.method)], columns=universes)
    fmt = ".2f" if stat == "sharpe" else ".1%"
    fig = go.Figure(go.Heatmap(z=piv.values, x=[UNI[u] for u in piv.columns], y=[LABELS[m] for m in piv.index],
                               colorscale=[[0, "#f08a70"], [0.5, "#161c24"], [1, "#3cc3c9"]],
                               zmid=0 if stat != "pass_rate" else 0.5,
                               zmin=-1 if stat == "sharpe" else None, zmax=1 if stat == "sharpe" else None,
                               text=[[("" if pd.isna(v) else format(v, fmt)) for v in row] for row in piv.values],
                               texttemplate="%{text}", hovertemplate="%{y}, %{x}: %{text}<extra></extra>"))
    st.plotly_chart(fig_layout(fig, 420, yaxis_autorange="reversed"), width="stretch")
    plc = report("placebo.csv")
    if plc is not None and len(plc):
        st.subheader("Against random pairs")
        st.caption("p vs placebo: share of 20 random-pair portfolios with a higher net Sharpe ratio. Small is good.")
        show = plc.copy()
        show["universe"] = show.universe.map(UNI)
        show["method"] = show.method.map(LABELS)
        show = show.rename(columns={"universe": "Market", "method": "Method", "sharpe": "Net Sharpe",
                                    "placebo_p05": "Placebo 5%", "placebo_median": "Placebo median",
                                    "placebo_p95": "Placebo 95%", "p_vs_placebo": "p vs placebo",
                                    "pass_rate": "Pass rate", "placebo_pass_rate": "Placebo pass rate"})
        fmts = {c: "{:.2f}" for c in show.columns if c not in ("Market", "Method")}
        fmts.update({c: "{:.0%}" for c in ("Pass rate", "Placebo pass rate") if c in show})
        st.dataframe(show.style.format(fmts, na_rep="–"),
            hide_index=True, width="stretch")
    uni = st.selectbox("Growth of $1 in", universes, format_func=UNI.get)
    fig = go.Figure()
    for m in available(uni):
        d = daily(uni, m)
        r = returns(d, cfg, uni, **({"cost_bps": 0.0, "borrow_bps": 0.0} if costs == "gross" else
                                    {"model": "estimated"} if costs == "net_est" else {}))
        eq = (1 + r).cumprod()
        fig.add_scatter(x=eq.index, y=eq, name=LABELS[m],
                        line=dict(color=COLORS[m], dash="dot" if m == "random" else "solid"))
    st.plotly_chart(fig_layout(fig, 440, yaxis_type="log", yaxis_title="Value of $1"), width="stretch")

# ----------------------------------------------------------------------------- strategy backtest
elif page == "Strategy backtest":
    st.title("Strategy backtest")
    c = st.columns([1, 1.4, 1, 2])
    uni = c[0].selectbox("Market", universes, format_func=UNI.get)
    meths = available(uni)
    method = c[1].selectbox("Method", meths, index=meths.index("scanner") if "scanner" in meths else 0,
                            format_func=LABELS.get)
    basis = c[2].selectbox("Capital", ["committed", "employed"])
    base = base_cost(cfg, uni) * 1e4
    cost = c[3].slider("Cost per leg, per side (bp)", 0.0, 25.0, float(base), 0.5)
    borrow = st.sidebar.slider("Borrow fee on shorts (bp / yr)", 0, 300, int(round(borrow_rate(cfg, uni) * 252e4)), 10)
    d = daily(uni, method)
    r = returns(d, cfg, uni, cost, borrow, basis)
    g = returns(d, cfg, uni, 0.0, 0.0, basis)
    s = summary(r, pipeline.market_returns(cfg))
    k = st.columns(5)
    k[0].metric("Return / yr", f"{s['ann_return'] * 100:.2f}%")
    k[1].metric("Sharpe", f"{s['sharpe']:.2f}")
    k[2].metric("Max drawdown", f"{s['max_drawdown'] * 100:.1f}%")
    k[3].metric("Beta to S&P 500", f"{s.get('beta_mkt', np.nan):.2f}")
    k[4].metric("Months up", f"{s['pct_months_up'] * 100:.0f}%")
    fig = go.Figure()
    fig.add_scatter(x=r.index, y=(1 + g).cumprod(), name="Before costs", line=dict(color="#8f9aa3", dash="dot"))
    fig.add_scatter(x=r.index, y=(1 + r).cumprod(), name="After costs", line=dict(color=COLORS[method]))
    band = cfg.reports_dir / "placebo" / f"{uni}_band.csv"
    if band.exists() and basis == "committed":
        b = pd.read_csv(band, index_col=0, parse_dates=True)
        if {"p05", "p95"} <= set(b.columns):
            fig.add_scatter(x=b.index, y=b.p95, line=dict(width=0), showlegend=False, hoverinfo="skip")
            fig.add_scatter(x=b.index, y=b.p05, line=dict(width=0), fill="tonexty", name="Random pairs, 5-95%",
                            fillcolor="rgba(143,154,163,0.18)", hoverinfo="skip")
    hs = pd.Timestamp(cfg["backtest"]["holdout_start"])
    fig.add_vline(x=hs, line_dash="dash", line_color="#93a3ad")
    fig.add_annotation(x=hs, y=1, yref="paper", text="holdout", showarrow=False, xanchor="left")
    st.plotly_chart(fig_layout(fig, yaxis_title="Value of $1"), width="stretch")
    c1, c2 = st.columns(2)
    eq = (1 + r).cumprod()
    dd = eq / eq.cummax() - 1
    c1.subheader("Drawdown")
    c1.plotly_chart(fig_layout(go.Figure(go.Scatter(x=dd.index, y=dd, fill="tozeroy", line=dict(color="#f0707a"))),
                               300, yaxis_tickformat=".0%"), width="stretch")
    roll = r.rolling(252).mean() / r.rolling(252).std() * np.sqrt(252)
    f3 = go.Figure(go.Scatter(x=roll.index, y=roll, line=dict(color=COLORS[method])))
    f3.add_hline(y=0, line_color="#93a3ad")
    c2.subheader("Rolling 1-year Sharpe")
    c2.plotly_chart(fig_layout(f3, 300), width="stretch")
    mo = monthly(r)
    tab = pd.DataFrame({"y": mo.index.year, "m": mo.index.month, "r": mo.values}).pivot(index="y", columns="m",
                                                                                      values="r")
    f4 = go.Figure(go.Heatmap(z=tab.values * 100, x=[pd.Timestamp(2000, m, 1).strftime("%b") for m in tab.columns],
                              y=tab.index.astype(str), colorscale="RdBu", zmid=0, colorbar=dict(title="%"),
                              hovertemplate="%{y} %{x}: %{z:.2f}%<extra></extra>"))
    st.subheader("Monthly returns after costs")
    st.plotly_chart(fig_layout(f4, 620, yaxis_autorange="reversed"), width="stretch")

# ----------------------------------------------------------------------------- pair lab
elif page == "Pair Lab":
    st.title("Pair Lab")
    st.write("Test any two instruments: cointegration statistics on a window you choose, the Kalman hedge ratio, "
             "and the trading rule run on back-to-back 12-month formation and 6-month trading windows.")
    uni = st.sidebar.selectbox("Market", universes, format_func=UNI.get)
    px = prices(uni)
    if px.empty:
        st.stop()
    tick = list(px.columns)
    defaults = {"us": ("KO", "PEP"), "etf": ("EWA", "EWC"), "futures": ("GC", "SI"), "fx": ("AUD", "NZD"),
                "rates": ("UST5Y", "UST10Y")}.get(uni, (tick[0], tick[1]))
    c = st.columns(4)
    y = c[0].selectbox("Dependent leg (y)", tick, index=tick.index(defaults[0]) if defaults[0] in tick else 0)
    x = c[1].selectbox("Hedge leg (x)", tick, index=tick.index(defaults[1]) if defaults[1] in tick else 1)
    pair = px[[y, x]].dropna()
    if y == x or len(pair) < 400:
        st.warning("Pick two different instruments with at least 400 days of common history.")
        st.stop()
    start = c[2].date_input("Test window start", pair.index[-504].date(), pair.index[0].date(),
                            pair.index[-60].date())
    method = c[3].selectbox("Trading rule", ["cointegration", "distance", "kalman"], format_func=LABELS.get)
    w = np.log(pair.loc[str(start):])
    a, b = stats.ols_hedge(w[[y]].to_numpy(), w[[x]].to_numpy())
    resid = w[y] - a[0] - b[0] * w[x]
    eg = stats.engle_granger(w.to_numpy(), np.array([0]), np.array([1]))
    jo = stats.johansen(w[y].to_numpy(), w[x].to_numpy())
    hl = stats.half_life(resid.to_numpy())[0]
    z_now = float(resid.iloc[-1] / resid.std())
    p20 = float(pipeline.reversion_probability(np.array([z_now]), np.array([hl]), np.array([20]))[0])
    k = st.columns(6)
    k[0].metric("Hedge ratio (OLS)", f"{b[0]:.2f}")
    k[1].metric("Engle-Granger p", f"{eg['pvalue'][0]:.3f}")
    k[2].metric("Johansen trace (5%)", "cointegrated" if jo[0] else "not", f"stat {jo[2]:.1f}", delta_color="off")
    k[3].metric("Half-life", "no reversion" if not np.isfinite(hl) else "over a year" if hl > 252 else f"{hl:.0f} days")
    k[4].metric("z-score now", f"{z_now:+.2f}")
    k[5].metric("P(back to mean in 20d)", f"{p20 * 100:.0f}%" if np.isfinite(p20) else "n/a")
    st.caption("The reversion probability treats the spread as an Ornstein-Uhlenbeck process with the fitted "
               "half-life. In the backtest these probabilities ran far too high (see Why pairs die), so read it "
               "as an upper bound, not a forecast.")
    c1, c2 = st.columns(2)
    norm = pair.loc[str(start):] / pair.loc[str(start):].iloc[0]
    f1 = go.Figure([go.Scatter(x=norm.index, y=norm[y], name=y, line=dict(color="#3cc3c9")),
                    go.Scatter(x=norm.index, y=norm[x], name=x, line=dict(color="#f08a70"))])
    c1.subheader("Normalised prices")
    c1.plotly_chart(fig_layout(f1, 330), width="stretch")
    f2 = go.Figure(go.Scatter(x=resid.index, y=resid / resid.std(), line=dict(color="#3cc3c9"), name="z"))
    zline(f2, cfg["backtest"]["entry_z"])
    c2.subheader("Spread z-score (in-sample fit)")
    c2.plotly_chart(fig_layout(f2, 330), width="stretch")
    full = np.log(pair)
    kf = kalman_regression(full[y].to_numpy(), full[x].to_numpy(), cfg["kalman"]["delta"], float(resid.var()),
                           (float(b[0]), float(a[0])), 1e-2)
    st.subheader("Kalman-filter hedge ratio over the whole history")
    st.plotly_chart(fig_layout(go.Figure(go.Scatter(x=full.index, y=kf.beta, line=dict(color="#e6bd4c"))), 300),
                    width="stretch")
    d, tr = single_pair(pair, method, cfg)
    if not d.empty:
        cost = st.slider("Cost per leg, per side (bp)", 0.0, 25.0, float(base_cost(cfg, uni) * 1e4), 0.5)
        net = d.pnl - cost / 1e4 * d.tc_units - borrow_rate(cfg, uni) * d.short
        f4 = go.Figure([go.Scatter(x=d.index, y=d.pnl.cumsum(), name="Before costs",
                                   line=dict(color="#8f9aa3", dash="dot")),
                        go.Scatter(x=d.index, y=net.cumsum(), name="After costs", line=dict(color=COLORS[method]))])
        st.subheader(f"Trading rule on {y}/{x}: cumulative P&L per $1 per leg")
        st.caption("The pair is traded in every window whether or not it passes a test, so this shows the rule, "
                   "not a strategy's pair selection.")
        st.plotly_chart(fig_layout(f4, 330), width="stretch")
        if len(tr):
            st.dataframe(tr.sort_values("open", ascending=False).style.format({"gross_return": "{:.2%}"}),
                         hide_index=True, width="stretch")

# ----------------------------------------------------------------------------- today's signals
elif page == "Today's signals":
    st.title("Today's signals")
    st.write("The selection step run on the latest 12 months. The z-score is measured against that window, so "
             "it describes today's divergence. A list of candidates, not a recommendation.")
    c = st.columns(2)
    uni = c[0].selectbox("Market", universes, format_func=UNI.get)
    method = c[1].selectbox("Method", ["scanner", "cointegration", "distance", "johansen"], format_func=LABELS.get)
    px = prices(uni)
    if px.empty:
        st.stop()
    with st.spinner("Scanning every pair in the latest window..."):
        lp = pipeline.latest_pairs(cfg, uni, method, px)
    st.caption(f"Prices up to {px.index[-1].date()}.")
    if lp.empty:
        st.info("No pair passes the screen in the latest window. For the scanner that is common: it finds pairs in "
                "under a third of months for stocks and ETFs, and rarely elsewhere. Below: the plain cointegration "
                "pairs with the widest spreads today, for watching only.")
        lp = pipeline.latest_pairs(cfg, uni, "cointegration", px)
        if lp.empty:
            st.stop()
        lp = lp.reindex(lp.z_now.abs().sort_values(ascending=False).index).head(15)
    names = {"y": "y", "x": "x", "group": "Group", "beta": "Hedge ratio", "pvalue": "EG p-value", "qvalue": "q-value",
             "half_life": "Half-life (days)", "z_now": "z today", "p_revert_20d": "P(revert in 20d)", "signal": "Rule says"}
    view = lp.drop(columns=[c for c in ("qvalue",) if c in lp and lp[c].isna().all()]).rename(columns=names)
    st.dataframe(view.style.format({"Hedge ratio": "{:.2f}", "EG p-value": "{:.4f}", "q-value": "{:.3f}",
                                    "Half-life (days)": "{:.0f}", "z today": "{:+.2f}", "P(revert in 20d)": "{:.0%}"},
                                   na_rep="–"),
                 hide_index=True, width="stretch")
    pick = st.selectbox("Show spread", [f"{r.y} / {r.x}" for r in lp.itertuples()])
    yy, xx = pick.split(" / ")
    w = np.log(px[[yy, xx]].iloc[-cfg["backtest"]["formation_days"]:])
    a, b = stats.ols_hedge(w[[yy]].to_numpy(), w[[xx]].to_numpy())
    z = w[yy] - a[0] - b[0] * w[xx]
    fig = go.Figure(go.Scatter(x=z.index, y=z / z.std(), line=dict(color="#3cc3c9")))
    zline(fig, cfg["backtest"]["entry_z"])
    st.plotly_chart(fig_layout(fig, 360, yaxis_title="z-score"), width="stretch")

# ----------------------------------------------------------------------------- why pairs die
elif page == "Why pairs die":
    st.title("Why pairs die")
    st.write("A pair is picked because it looked mean-reverting in the formation window. These tables compare "
             "that window with the next six months.")
    dec = report("decay.csv")
    if dec is not None:
        show = dec.copy()
        show["universe"] = show.universe.map(UNI)
        show["method"] = show.method.map(LABELS)
        st.subheader("In-sample vs out-of-sample net P&L per pair window")
        show = show.rename(columns={"universe": "Market", "method": "Method", "pair_windows": "Pair windows",
                                    "in_sample_net": "Net on formation window", "out_of_sample_net": "Net, next 6 months",
                                    "still_cointegrated": "Still cointegrated", "median_half_life": "Median half-life"})
        st.dataframe(show.style.format({"Net on formation window": "{:.2%}", "Net, next 6 months": "{:.2%}",
                                        "Still cointegrated": "{:.0%}", "Median half-life": "{:.0f}"}, na_rep="–"),
                     hide_index=True, width="stretch")
    uni = st.selectbox("Market", universes, format_func=UNI.get)
    meths = [m for m in PAIR_METHODS if pairs(uni, m) is not None]
    rows = []
    for m in meths:
        p = pairs(uni, m)
        net = p.oos_gross - base_cost(cfg, uni) * p.oos_tc_units - borrow_rate(cfg, uni) * p.oos_short
        yr = pd.to_datetime(p.cohort).dt.year
        rows.append(pd.DataFrame({"year": yr, "pass": (net > 0) & (p.n_trades > 0), "traded": p.n_trades > 0})
                    .groupby("year").apply(lambda g: g["pass"].sum() / max(g.traded.sum(), 1), include_groups=False)
                    .rename(LABELS[m]))
    if rows:
        pr = pd.concat(rows, axis=1)
        fig = go.Figure([go.Scatter(x=pr.index, y=pr[c], name=c, line=dict(color=COLORS[m]))
                         for c, m in zip(pr.columns, meths)])
        fig.add_hline(y=0.5, line_dash="dot", line_color="#93a3ad")
        st.subheader("Pass rate by year: share of traded pair windows that made money after costs")
        st.plotly_chart(fig_layout(fig, 380, yaxis_tickformat=".0%"), width="stretch")
    cal = report("reversion_calibration.csv")
    if cal is not None:
        st.subheader("Reversion probability: predicted at entry vs realised")
        st.dataframe(cal, hide_index=True, width="stretch")

# ----------------------------------------------------------------------------- trades
elif page == "Trades":
    st.title("Trades")
    c = st.columns(2)
    uni = c[0].selectbox("Market", universes, format_func=UNI.get)
    meths = [m for m in available(uni) if m != "residual"]
    method = c[1].selectbox("Method", meths, format_func=LABELS.get)
    t = trades(uni, method)
    if t is None or t.empty:
        st.warning("No trades saved.")
        st.stop()
    groups = sorted(t.sector.astype(str).unique())
    pick = st.multiselect("Groups", groups, groups)
    t = t[t.sector.astype(str).isin(pick)]
    k = st.columns(4)
    k[0].metric("Trades", f"{len(t):,}")
    k[1].metric("Win rate (gross)", f"{(t.gross_return > 0).mean() * 100:.0f}%")
    k[2].metric("Converged", f"{t.converged.mean() * 100:.0f}%")
    k[3].metric("Average days held", f"{t.days.mean():.0f}")
    c1, c2 = st.columns(2)
    f1 = go.Figure(go.Histogram(x=t.gross_return.clip(-0.3, 0.3) * 100, nbinsx=60, marker_color=COLORS[method]))
    c1.subheader("Trade return before costs (%)")
    c1.plotly_chart(fig_layout(f1, 320), width="stretch")
    by = t.groupby("sector").gross_return.mean().sort_values()
    f2 = go.Figure(go.Bar(x=by * 100, y=by.index.astype(str), orientation="h", marker_color=COLORS[method]))
    c2.subheader("Average trade return by group (%)")
    c2.plotly_chart(fig_layout(f2, 320), width="stretch")
    yr = t.groupby(t.open.dt.year).gross_return.agg(["mean", "size"])
    f3 = go.Figure(go.Bar(x=yr.index, y=yr["mean"] * 100, marker_color=COLORS[method], customdata=yr["size"],
                          hovertemplate="%{x}: %{y:.2f}% over %{customdata} trades<extra></extra>"))
    st.subheader("Average trade return by year opened (%)")
    st.plotly_chart(fig_layout(f3, 300), width="stretch")
    st.dataframe(t.sort_values("close", ascending=False).head(500).style.format({"gross_return": "{:.2%}"}),
                 hide_index=True, width="stretch")

# ----------------------------------------------------------------------------- literature
elif page == "Published results":
    st.title("Compared with published results")
    lit = report("literature.csv")
    q = summ[(summ.universe == "us") & (summ.period == "full")]

    def ours(m, basis, costs):
        v = q[(q.method == m) & (q.basis == basis) & (q.costs == costs)].monthly_mean
        return float(v.iloc[0]) * 100 if len(v) else np.nan

    comp = pd.DataFrame([
        ("Distance, employed, gross", 0.895, 0.91, ours("distance", "employed", "gross")),
        ("Distance, employed, net", np.nan, 0.38, ours("distance", "employed", "net")),
        ("Distance, committed, gross", 0.520, 0.68, ours("distance", "committed", "gross")),
        ("Cointegration, employed, gross", np.nan, 0.85, ours("cointegration", "employed", "gross")),
        ("Cointegration, employed, net", np.nan, 0.33, ours("cointegration", "employed", "net")),
    ], columns=["Monthly excess return, %", "GGR 1962-2002 (wait one day)", "Rad et al. 1962-2014",
                "This study, US stocks"])
    st.dataframe(comp.style.format(precision=2, na_rep="–"), hide_index=True, width="stretch")
    chan = report("replication_chan.csv")
    if chan is not None:
        st.subheader("Chan (2013) EWA/EWC Kalman pair, rebuilt")
        st.dataframe(chan[["window", "costs", "start", "end", "ann_return", "sharpe", "max_drawdown"]]
                     .style.format({"ann_return": "{:.1%}", "sharpe": "{:.2f}", "max_drawdown": "{:.1%}"}),
                     hide_index=True, width="stretch")
    if lit is not None:
        st.subheader("Sources")
        st.dataframe(lit, hide_index=True, width="stretch",
                     column_config={"url": st.column_config.LinkColumn("Source")})
