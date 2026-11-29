"""Generate notebooks/research_walkthrough.ipynb (run it with `make notebook`)."""

from pathlib import Path

import nbformat as nbf

nb = nbf.v4.new_notebook()
C = []


def md(s):
    C.append(nbf.v4.new_markdown_cell(s.strip()))


def code(s):
    C.append(nbf.v4.new_code_cell(s.strip()))


md("""
# Cointegrated Pairs Trading Engine: research walkthrough

This notebook walks through the study step by step. Every calculation calls the `cpte`
package, so the notebook holds no logic of its own and can't drift from the pipeline.

1. Data: five markets of free daily prices (Yahoo Finance and FRED).
2. One pair by hand: Engle-Granger, Johansen, half-life, Kalman hedge ratio, reversion probability.
3. Selection: seven methods, including the scanner (false-discovery-rate test plus a forward check).
4. The trading rule, its timing and its costs.
5. The method race: every method on every market, against random pairs.
6. Pass rates and why pairs die.
7. Comparison with published results, and the Chan (2013) replication.
8. Conclusions.

Run `make backtest` first so the saved results in `reports/` exist.
""")
code("""
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from cpte import pipeline, stats
from cpte.backtest import LABELS, METHODS, base_cost, returns, select_pairs, single_pair
from cpte.config import load_config
from cpte.data import load_prices, load_universe
from cpte.kalman import kalman_regression

plt.rcParams.update({"figure.figsize": (11, 4), "axes.grid": True, "grid.alpha": 0.3})
cfg = load_config()
NAMES = pipeline.UNIVERSE_NAMES
""")
md("## 1. Data")
code("""
px = {u: load_prices(cfg, u) for u in cfg["data"]["universes"]}
pd.DataFrame({NAMES[u]: {"instruments": p.shape[1], "from": p.index[0].date(), "to": p.index[-1].date(),
                         "base cost (bp per leg per side)": base_cost(cfg, u) * 1e4}
              for u, p in px.items()}).T
""")
md("""
- **US stocks**: 189 of today's large caps in 11 sectors, adjusted closes. Today's list means
  **survivorship bias**: companies that were delisted are missing, and those are often the pairs
  that broke apart. This flatters pairs trading.
- **ETFs**: 71 funds across equity, bonds, commodities and currencies.
- **Futures**: continuous front-month contracts from Yahoo (equity index, Treasury, metals). The
  roll is not adjusted, which adds noise around roll dates.
- **FX**: 12 currencies against the dollar, all quoted as dollars per unit.
- **Treasury curve**: total-return indices built from FRED constant-maturity yields (carry,
  duration and convexity), so a 2s10s spread is a tradable pair of bond returns.
""")
md("## 2. One pair by hand: Coca-Cola and PepsiCo")
code("""
us = px["us"]
w = np.log(us[["KO", "PEP"]].loc["2023-01-01":"2023-12-31"])
a, b = stats.ols_hedge(w[["KO"]].to_numpy(), w[["PEP"]].to_numpy())
resid = w.KO - a[0] - b[0] * w.PEP
eg = stats.engle_granger(w.to_numpy(), np.array([0]), np.array([1]))
jo = stats.johansen(w.KO.to_numpy(), w.PEP.to_numpy())
hl = stats.half_life(resid.to_numpy())[0]
print(f"hedge ratio {b[0]:.2f}, Engle-Granger p = {eg['pvalue'][0]:.3f}, Johansen cointegrated: {jo[0]}, "
      f"half-life {hl:.0f} days")
(resid / resid.std()).plot(title="KO vs PEP spread z-score, 2023 (in-sample fit)")
for lvl in (2, -2):
    plt.axhline(lvl, ls=":", c="C3")
plt.show()
""")
md("""
If the spread is an Ornstein-Uhlenbeck process with that half-life, the chance it returns to its
mean within *h* days from a z-score *z* has a closed form (first passage of an OU process):
""")
code("""
z = np.array([1.0, 2.0, 3.0])
pd.DataFrame({f"{h} days": pipeline.reversion_probability(z, np.full(3, hl), np.full(3, h)) for h in (5, 20, 60)},
             index=[f"z = {v:g}" for v in z]).round(2)
""")
md("The Kalman filter lets the hedge ratio drift instead of fixing it for a year.")
code("""
full = np.log(us[["KO", "PEP"]].dropna())
kf = kalman_regression(full.KO.to_numpy(), full.PEP.to_numpy(), cfg["kalman"]["delta"], float(resid.var()),
                       (b[0], a[0]), 1e-2)
pd.Series(kf.beta, full.index).plot(title="Kalman-filter hedge ratio, KO on PEP")
plt.show()
""")
md("""
## 3. Selection

Each month the engine looks back 252 trading days, using only those prices, and picks up to 20 pairs:

- **Distance (Gatev, Goetzmann and Rouwenhorst 2006):** smallest sum of squared differences between
  normalised prices, same sector.
- **Cointegration (Rad, Low and Faff 2016):** Engle-Granger p < 0.05, positive hedge ratio, ranked by distance.
- **Johansen:** trace test at 5% among the 100 closest pairs.
- **Kalman:** the cointegration pairs, traded on a filtered hedge ratio.
- **Scanner:** every pair in the market, including cross-sector ones. Keep a pair only if its
  Engle-Granger test survives a Benjamini-Hochberg false-discovery-rate cut at 5% across all pairs
  tested that month, its half-life is 1 to 40 days, and a **forward check** inside the formation
  window passes: fit on the first two thirds, then the spread must still be stationary and the rule
  must make money after costs on the last third. Rank by that last-third profit.
- **Residual reversion (Avellaneda and Lee 2010):** not pairs but each asset against its factors
  (sector ETF for stocks, principal components elsewhere), traded on an OU s-score.
- **Random:** 20 random pairs. The placebo every method must beat.
""")
code("""
uni = load_universe(cfg, "us")
form = us.iloc[-252:]
form = form.loc[:, form.notna().all()]
groups = uni.sectors.reindex(form.columns).to_numpy()
for m in ["distance", "cointegration", "scanner"]:
    ps = select_pairs(m, form.to_numpy(), groups, cfg, cost=base_cost(cfg, "us"))
    print(f"{LABELS[m]:32s} {len(ps):2d} pairs:", ", ".join(f"{form.columns[p.y]}/{form.columns[p.x]}" for p in ps[:6]))
""")
md("""
## 4. The trading rule

Open when the spread is more than 2 formation-period standard deviations from its mean, close when
it crosses back. The signal uses today's close and the trade happens at **tomorrow's** close
(Gatev et al.'s "wait one day"). All positions close at the end of the 6-month trading window.
Costs are charged per leg per side: 5 bp for stocks, 3 bp for ETFs, 1 bp for futures, FX and
Treasuries, plus 50 bp a year to borrow the short leg of stocks and ETFs. A stress model charges
half the Abdi-Ranaldo spread estimated from daily highs and lows instead.

Here is the rule on one pair, traded in back-to-back windows whether or not it passes a test:
""")
code("""
d, tr = single_pair(us[["KO", "PEP"]], "cointegration", cfg)
net = d.pnl - 5e-4 * d.tc_units - 0.005 / 252 * d.short
pd.DataFrame({"before costs": d.pnl.cumsum(), "after costs": net.cumsum()}).plot(
    title="KO/PEP, cumulative P&L per $1 per leg")
plt.show()
tr.tail()
""")
md("## 5. The method race")
code("""
res = pd.read_csv(cfg.reports_dir / "summary.csv")
q = res[(res.basis == "committed") & (res.costs == "net") & (res.period == "full")]
q.pivot_table(index="method", columns="universe", values="sharpe").rename(index=LABELS, columns=NAMES).round(2)
""")
code("""
pd.read_csv(cfg.reports_dir / "placebo.csv").round(3)
""")
code("""
fig, axes = plt.subplots(1, 2, figsize=(13, 4))
for ax, u in zip(axes, ["us", "futures"]):
    for m in METHODS:
        d = pipeline.load_daily(cfg, u, m)
        if d is None:
            continue
        (1 + returns(d, cfg, u)).cumprod().plot(ax=ax, label=LABELS[m], ls=":" if m == "random" else "-")
    ax.set_yscale("log"); ax.set_title(f"Growth of $1 after costs, {NAMES[u]}")
axes[0].legend(fontsize=7)
plt.show()
""")
md("Sharpe ratio by period. The holdout (2015 onward) was never used to choose anything.")
code("""
res[(res.basis == "committed") & (res.costs == "net")] \\
    .pivot_table(index=["universe", "method"], columns="period", values="sharpe").round(2)
""")
md("Break-even cost: the cost per leg per side at which each method's net return reaches zero.")
code("""
pd.read_csv(cfg.reports_dir / "cost_sensitivity.csv").round(2)
""")
md("""
## 6. Pass rates and why pairs die

The pass rate is the share of selected pair windows that made money out of sample after costs.
The decay table compares each pair's P&L in the window it was picked on with the next six months.
""")
code("""
q[["universe", "method", "pass_rate"]].pivot_table(index="method", columns="universe", values="pass_rate") \\
    .rename(index=LABELS, columns=NAMES).round(2)
""")
code("""
pd.read_csv(cfg.reports_dir / "decay.csv").round(4)
""")
code("""
pd.read_csv(cfg.reports_dir / "reversion_calibration.csv").round(3)
""")
md("## 7. Published results and the Chan replication")
code("""
pd.read_csv(cfg.reports_dir / "literature.csv")[["study", "sample", "method", "basis", "gross", "net", "sharpe"]]
""")
code("""
pd.read_csv(cfg.reports_dir / "replication_chan.csv")[["window", "costs", "start", "end", "ann_return", "sharpe",
                                                        "max_drawdown"]].round(3)
""")
md("## 8. Conclusions\n\nSee `reports/RESULTS.md` and the README for the full discussion.")
code("""
print(open(cfg.reports_dir / "RESULTS.md").read()[:4000])
""")

nb["cells"] = C
nb["metadata"]["kernelspec"] = {"name": "python3", "display_name": "Python 3", "language": "python"}
out = Path(__file__).resolve().parents[1] / "notebooks" / "research_walkthrough.ipynb"
nbf.write(nb, out)
print("wrote", out)
