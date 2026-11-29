[![PairTrade: cointegrated pairs and statistical arbitrage](docs/images/pairtrade-banner.png)](https://pairtrade.streamlit.app/)

# Cointegrated Pairs Trading Engine

Seven ways to find and trade mean-reverting spreads, raced on five markets
(US stocks, ETFs, futures, FX and the Treasury curve) from 1999 to 2026 with
the same engine, the same one-day trading delay and realistic costs. Every pair
is chosen from past prices only and judged on the six months that follow,
against 20 random-pair placebo portfolios, a 2015+ holdout and published
results.

**Live app: [pairtrade.streamlit.app](https://pairtrade.streamlit.app/)**
([tour below](#app-tour))

> **Backtested results are not a guarantee of future performance.** Everything
> below is a research study on historical daily closes, not a record of real
> trades. Read the [limitations](#limitations) before relying on any number.

## Contents

- [What it does](#what-it-does)
- [Quick start](#quick-start)
- [Results](#results)
- [App tour](#app-tour)
- [Deploy the app on Streamlit Community Cloud](#deploy-the-app-on-streamlit-community-cloud)
- [Method](#method)
- [Data](#data)
- [Repository layout](#repository-layout)
- [Limitations](#limitations)

## What it does

Each month the engine looks back 252 trading days, picks up to 20 pairs, and
trades them for the next 126 days, so six monthly portfolios overlap at any
time (the Gatev, Goetzmann and Rouwenhorst design). A position opens when the
spread is 2 standard deviations from its mean and closes when it crosses back.
The signal uses today's close and the trade happens at tomorrow's close.

The seven methods:

| Method | How it picks | Source |
|---|---|---|
| Distance | Smallest sum of squared differences between normalised prices, same sector | Gatev, Goetzmann & Rouwenhorst (2006) |
| Cointegration | Engle-Granger p < 0.05, positive hedge ratio, ranked by distance | Rad, Low & Faff (2016) |
| Johansen | Trace test at 5% among the 100 closest pairs | Johansen (1991) |
| Kalman hedge | The cointegration pairs, traded on a Kalman-filtered hedge ratio | Chan (2013) |
| **Scanner** | Every pair in the market, cross-sector too, kept only if it survives a false-discovery-rate test and a forward check (below) | this project |
| Residual reversion | Each asset against its sector ETF or principal components, traded on an Ornstein-Uhlenbeck s-score | Avellaneda & Lee (2010) |
| Random pairs | 20 random pairs: the placebo every method has to beat | |

**The scanner** answers "which pairs, across the whole market, actually keep
paying after costs?" Using only the formation window, a pair must:

1. pass Engle-Granger at a Benjamini-Hochberg false-discovery rate of 5% across
   every pair tested that month (about 17,800 pairs for US stocks);
2. revert with a half-life of 1 to 40 days;
3. survive a forward check: with the hedge fitted on the first two thirds of
   the window, the spread in the last third must still be stationary
   (ADF p < 0.10) and the trading rule must make money there after costs.

The 20 best by that last-third profit, at most two per ticker, are traded.
None of these thresholds was tuned.

On top of returns, every result reports:

- **Pass rate:** share of selected pair windows that made money out of sample
  after costs, compared with random pairs.
- **p vs placebo:** share of 20 random-pair portfolios with a higher net
  Sharpe ratio.
- **Break-even cost** per leg per side, and a full cost sweep.
- **Deflated Sharpe ratio** over every market and method tried.
- **Why pairs die:** P&L on the window that picked a pair against the next six
  months, and the share still cointegrated.
- **Reversion probability:** the chance a spread returns to its mean, from the
  Ornstein-Uhlenbeck first-passage formula, checked against what happened.

## Quick start

Requirements: Python 3.10+ and `make` (macOS/Linux; on Windows use WSL or the
`pip` commands below).

```bash
git clone https://github.com/davequant/Cointegrated-Pairs-Trading-Engine
cd Cointegrated-Pairs-Trading-Engine
make all          # venv + install + download prices + full study + report
```

`make all` downloads the prices (a few minutes), then the study takes about 13
minutes on 4 cores. It writes [`reports/RESULTS.md`](reports/RESULTS.md) with
every table. Other targets:

| Command | What it does |
|---|---|
| `make data` | Download or refresh Yahoo Finance and FRED prices into `data/` |
| `make backtest` | Full study: 5 markets x 7 methods + placebo, then the report |
| `make report` | Rebuild the tables and `RESULTS.md` from the saved backtests |
| `make signals` | Today's scanner picks with z-scores and reversion probabilities |
| `make app` | Streamlit app at http://localhost:8501 (results page plus dashboard) |
| `make notebook` | Re-run the research walkthrough notebook |
| `make web` | Static results page at http://localhost:8000 |
| `make test` | Offline unit tests, including look-ahead tests |
| `make lint` | Ruff |

Without `make`:

```bash
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -e ".[dev,app]"
cpte all
```

No API keys are needed. All settings live in
[`configs/default.toml`](configs/default.toml).

## Results

Prices to 2026-11-27, downloaded 2026-11-29. Net Sharpe ratio on committed
capital after each market's base cost (stocks 5 bp per leg per side, ETFs 3 bp,
futures, FX and Treasuries 1 bp, plus 50 bp a year to borrow short stocks and
ETFs). In brackets: p vs placebo, where small is good.

| Method | US stocks | ETFs | Futures | FX | Treasury curve |
|---|---|---|---|---|---|
| Distance (GGR) | 0.09 (1.00) | 0.05 (0.65) | 0.13 (0.60) | 0.05 (0.90) | −0.00 (0.95) |
| Cointegration | 0.18 (1.00) | 0.01 (0.95) | −0.20 (1.00) | −0.08 (1.00) | −0.29 (1.00) |
| Johansen | 0.19 (1.00) | −0.04 (1.00) | −0.10 (1.00) | −0.02 (1.00) | −0.24 (1.00) |
| Kalman hedge | **0.42 (0.05)** | **0.44 (0.00)** | 0.12 (0.85) | −0.21 (1.00) | −0.09 (1.00) |
| Scanner | 0.21 (0.95) | 0.07 (0.40) | **0.40 (0.00)** | −0.16 (1.00) | 0.01 (0.70) |
| Random pairs | 0.20 | 0.06 | 0.12 | 0.06 | 0.01 |
| Residual reversion | −0.24 | −1.07 | 0.08 | −0.11 | −2.10 |

What that means:

- **An edge shows up in 3 of 30 combinations, and it is small.** Kalman hedge
  on ETFs (holdout 2015+ net Sharpe 0.21), Kalman hedge on US stocks (0.12)
  and the scanner on futures (0.41) beat 95% of random-pair placebos after
  costs and stayed positive in the holdout. They return under 1% a year on
  committed capital, and none reaches a deflated Sharpe ratio of 0.95 once
  every combination tried is counted.
- **The scanner is the most selective method, not a money machine.** In
  futures 86% of its pair windows paid after costs (random pairs: 51%), but
  that is 44 pair windows made of a handful of repeated trades. In US stocks it
  passes 57% against 51% for random pairs.
- **Residual reversion is real before costs and dead after them.** On US
  stocks the Avellaneda-Lee strategy has a gross Sharpe ratio of 0.95, close
  to the published figure, and −0.24 after 5 bp per leg: it trades too often.
- **Pairs break.** Only about 11% of selected pairs are still cointegrated in
  the next six months. On US stocks the rule makes 12% to 55% per pair window
  on the data that picked the pair, and under 2% in the six months after. Entries the Ornstein-Uhlenbeck
  model called 99% likely to revert did so 54% of the time.
- **Classic pairs faded after 2009,** matching the papers: US distance pairs
  had a net Sharpe ratio of 0.27 in 2000-2009 and −0.19 in 2010-2019.
- **Chan's EWA/EWC Kalman example reproduces** with a Sharpe ratio of 1.87 over
  the book's 2006-2012 window (2.4 reported by replicators, no costs), and 0.57
  after costs since 2012.

The full tables, by period and after the spread-model stress test, are in
[`reports/RESULTS.md`](reports/RESULTS.md) and on the results page.

## App tour

The app opens on the results page; the **Dashboard** tab at the top has seven
interactive pages. Screenshots use the app's dark theme.

**Results page.** The verdicts first, then the method race, growth of $1 with
the placebo band and a cost slider, results by market and period, pass rates,
costs, why pairs die, reversion calibration, published results, the Chan
replication, one trade explained, trades and today's scanner picks.

![Results page](docs/images/app-results.png)

![Method race on the results page](docs/images/app-results-race.png)

**Method race.** Every method on every market as a heatmap, before or after
costs, by period, for Sharpe ratio, return or pass rate, with the placebo
table and growth of $1 for each market.

![Method race](docs/images/app-1-method-race.png)

**Strategy backtest.** One method on one market: re-price costs and borrow
fees with sliders, switch between committed and employed capital, and see
growth of $1 against the random-pair band, drawdown, rolling Sharpe and a
calendar of monthly returns.

![Strategy backtest](docs/images/app-2-strategy-backtest.png)

**Pair Lab.** Test any two instruments in any market: hedge ratio,
Engle-Granger and Johansen tests, half-life, today's z-score, the chance of
reverting within 20 days, the Kalman hedge ratio, and the trading rule run on
that pair.

![Pair Lab](docs/images/app-3-pair-lab.png)

**Today's signals.** The scanner (or another method) run on the latest 12
months of prices. When the scanner picks nothing, which happens in most
months, it shows the widest plain cointegration spreads as a watch list.

![Today's signals](docs/images/app-4-today-s-signals.png)

**Why pairs die.** In-sample against out-of-sample P&L for every method and
market, the pass rate year by year, and the reversion-probability calibration.

![Why pairs die](docs/images/app-5-why-pairs-die.png)

**Trades.** Every simulated trade: return distribution, results by sector or
group and by year, and the trade list.

![Trades](docs/images/app-6-trades.png)

**Published results.** This study's numbers next to Gatev et al. (2006) and
Rad, Low and Faff (2016), the Chan replication, and links to every source.

![Published results](docs/images/app-7-published-results.png)

## Deploy the app on Streamlit Community Cloud

The repository already has everything the app needs: `streamlit_app.py`,
`requirements.txt`, the dark theme in `.streamlit/config.toml`, and the saved
study in `reports/`. On first load the app downloads fresh prices (a minute or
two), then caches them for six hours.

1. Go to [share.streamlit.io](https://share.streamlit.io) and sign in with
   GitHub.
2. Click **Create app**, then **Deploy a public app from GitHub**.
3. Fill in:
   - **Repository:** `davequant/Cointegrated-Pairs-Trading-Engine`
   - **Branch:** `main`
   - **Main file path:** `streamlit_app.py`
   - **App URL:** pick a name, for example `pairs-engine`.
4. Open **Advanced settings** and choose a Python version: 3.11 to 3.14 all
   work (CI tests 3.11 and 3.14). No secrets are needed.
5. Click **Deploy**. The first build takes about five minutes.
6. Copy the app's address into the "Live app" line at the top of this README.

The live app for this repository is
[pairtrade.streamlit.app](https://pairtrade.streamlit.app/).

## Method

**Formation and trading.** 252-day formation, 126-day trading, a new
portfolio every 21 trading days. Pairs are chosen with prices up to the
formation end only. Unit tests check that changing any future price leaves
every selection and signal unchanged.

**Spread and signal.** Distance pairs trade normalised prices. The
cointegration, Johansen and scanner pairs trade the log-price spread
y − α − βx from the formation regression, scaled by its formation standard
deviation. Kalman pairs re-estimate α and β each day (δ = 1e-4) and open at
1 standard deviation of the filter's forecast error. Each pair holds $1 per
leg scaled by the hedge ratio, and all positions close when the trading window
ends.

**Capital.** Committed capital divides P&L by every slot of the active
portfolios, idle or not; employed capital divides by slots that traded. The
headline uses committed capital.

**Costs.** Each leg pays the market's base cost per side on its notional.
Short stock and ETF legs pay 50 bp a year to borrow. The stress model replaces
the base cost with commission plus half the Abdi-Ranaldo (2017) spread
estimated from daily highs and lows; it overstates costs for very liquid names.

**Residual reversion.** For each asset, a 60-day regression of returns on its
sector ETF (stocks) or the top principal components of the market (others).
The cumulated residual is fitted as an Ornstein-Uhlenbeck process; assets
whose mean-reversion speed is above 8.4 a year are traded on the s-score with
the paper's bands (open beyond ±1.25, close longs at −0.50 and shorts at
+0.75). Hedge legs are charged when a position opens or closes.

**Placebo.** 20 portfolios of random pairs, each with its own seed, run with
the same rule and costs. The band on the growth chart is their 5th to 95th
percentile.

**Reversion probability.** For an Ornstein-Uhlenbeck spread with half-life H,
the chance of reaching the mean within h days from z standard deviations is
erfc(|z| / sqrt(2(e^(2κh) − 1))), with κ = ln 2 / H.

**Multiple testing.** The scanner controls the false-discovery rate inside each
month; the deflated Sharpe ratio (Bailey and López de Prado 2014) deflates
each result for all 35 market-method runs. The 2015+ holdout is reported
separately, and nothing was tuned on any period.

## Data

All data is free and downloaded by `make data`. Nothing in `data/` is
committed.

| Market | Instruments | Source |
|---|---|---|
| US stocks | 189 large caps in 11 GICS sectors ([list](configs/universe_us.csv)) | Yahoo Finance, adjusted closes |
| ETFs | 71 equity, bond, commodity and currency funds ([list](configs/universe_etf.csv)) | Yahoo Finance |
| Futures | 13 continuous front-month contracts: equity index, Treasury, metals ([list](configs/universe_futures.csv)) | Yahoo Finance |
| FX | 12 currencies against the US dollar, all quoted as dollars per unit ([list](configs/universe_fx.csv)) | Yahoo Finance |
| Treasury curve | 8 total-return indices built from constant-maturity yields, 1 to 30 years | FRED |

## Repository layout

```
configs/            settings (default.toml) and the five instrument lists
src/cpte/           the package: data, stats, kalman, trading, backtest,
                    residual, pipeline, metrics, report, webpage, cli
streamlit_app.py    app entry point (results page)
views/dashboard.py  the seven dashboard pages
web/                results page template
notebooks/          research walkthrough (generated by scripts/make_notebook.py)
reports/            saved study: daily P&L, trades, pairs, tables, RESULTS.md
tests/              offline unit tests on synthetic data
docs/images/        app screenshots
```

## Limitations

- **Survivorship bias in stocks.** The stock list is today's large caps, and
  Yahoo Finance drops delisted companies. Pairs that broke because one company
  failed or was taken over are missing, so real results were likely worse.
  ETFs, futures, FX and Treasuries are much less affected.
- **Prices are simplified.** Futures are Yahoo's continuous front-month series,
  which jump at rolls. FX returns leave out the interest-rate carry. Treasury
  returns come from constant-maturity par bonds, not traded bonds.
- **Daily closes.** Trades fill at the next close with no market impact.
- **Costs are assumptions.** They fit liquid instruments today and were higher
  in the early 2000s. The cost charts show how results move.
- **Small samples.** The scanner trades rarely outside stocks and ETFs; its
  futures result rests on a few repeated trades.
- **Many tests.** The deflated Sharpe ratio and the false-discovery control
  reduce luck; they don't remove it.
- **Not advice.** This is research code. Backtested results do not guarantee
  future performance.
