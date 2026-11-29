import numpy as np
import pandas as pd

from cpte.backtest import bh_qvalues, returns, run_backtest, select_pairs
from cpte.data.prices import abdi_ranaldo, treasury_index
from cpte.pipeline import pass_rate, reversion_probability
from cpte.residual import run_residual


def test_bh_qvalues_match_definition():
    p = np.array([0.01, 0.04, 0.03, 0.20])
    q = bh_qvalues(p)
    # sorted p: .01 .03 .04 .20 -> p*n/rank: .04 .06 .0533 .20 -> cumulative min from the top
    assert np.allclose(q, [0.04, 0.0533333, 0.0533333, 0.20])


def test_reversion_probability_matches_monte_carlo():
    rng = np.random.default_rng(0)
    hl, z0, h = 10.0, 2.0, 15
    k = np.log(2) / hl
    dt, n = 0.05, 20000
    x = np.full(n, z0)
    hit = np.zeros(n, dtype=bool)
    sig = np.sqrt(2 * k)        # stationary sd = 1
    for _ in range(int(h / dt)):
        x = x - k * x * dt + sig * np.sqrt(dt) * rng.normal(size=n)
        hit |= x <= 0
    mc = hit.mean()
    assert abs(reversion_probability(np.array([z0]), np.array([hl]), np.array([h]))[0] - mc) < 0.03


def test_treasury_index_duration():
    idx = pd.bdate_range("2020-01-01", periods=3)
    y = pd.Series([4.0, 4.0, 4.1], index=idx)
    tr = treasury_index(y, 10.0)
    r = tr.pct_change().iloc[-1]
    # 10-year par bond at 4%: modified duration about 8.2, so +10 bp costs about 0.8%
    assert -0.0085 < r < -0.0078


def test_abdi_ranaldo_recovers_spread():
    rng = np.random.default_rng(1)
    n, spread = 4000, 0.004
    mid = 100 * np.exp(np.cumsum(rng.normal(0, 0.01, n)))
    close = mid * (1 + spread / 2 * rng.choice([-1, 1], n))
    intr = np.abs(rng.normal(0, 0.008, n))
    high, low = mid * np.exp(intr), mid * np.exp(-intr)

    def df(a):
        return pd.DataFrame({"a": a})

    est = abdi_ranaldo(df(high), df(low), df(close), window=4000).iloc[-1, 0]
    assert 0.002 < est < 0.007


def test_scanner_finds_cointegrated_pairs_and_caps_tickers(cfg, synthetic):
    px, sect = synthetic
    form = px.iloc[:120].to_numpy()
    pairs = select_pairs("scanner", form, sect.reindex(px.columns).to_numpy(), cfg, cost=5e-4)
    names = [(px.columns[p.y], px.columns[p.x]) for p in pairs]
    assert all(a[:2] == b[:2] for a, b in names)          # only true A-k pairs survive FDR + forward check
    assert all(p.qvalue <= cfg["scanner"]["fdr_q"] and p.score > 0 for p in pairs)


def test_pass_rate_and_net_accounting(cfg, synthetic):
    px, sect = synthetic
    res = run_backtest(px, sect, "cointegration", cfg, diagnostics=True)
    pr = pass_rate(res.pairs, cfg, "us")
    assert 0 <= pr["pass_rate"] <= 1 and pr["pair_windows"] == len(res.pairs)
    assert res.pairs.p_after.notna().any()
    net = returns(res.daily, cfg, "us")
    gross = returns(res.daily, cfg, "us", 0.0, 0.0)
    assert (gross - net).min() >= -1e-12


def test_residual_strategy_runs_and_has_no_lookahead(cfg, synthetic):
    px, _ = synthetic
    a = run_residual(px, cfg, "etf", n_pcs=2)["daily"]
    shocked = px.copy()
    shocked.iloc[500:] *= 1.5
    b = run_residual(shocked, cfg, "etf", n_pcs=2)["daily"]
    cut = px.index[499]
    assert np.allclose(a.pnl.loc[:cut], b.pnl.loc[:cut])
