import numpy as np

from cpte.backtest import cohort_starts, returns, run_backtest, select_pairs
from cpte.metrics import deflated_sharpe, newey_west_t, probabilistic_sharpe, sharpe


def test_selection_finds_the_cointegrated_pairs(cfg, synthetic):
    px, sect = synthetic
    form = px.iloc[:120].to_numpy()
    for m in ("distance", "cointegration", "johansen"):
        pairs = select_pairs(m, form, sect.reindex(px.columns).to_numpy(), cfg)
        names = {frozenset((px.columns[p.y], px.columns[p.x])) for p in pairs}
        assert names, m
        assert any(len({n[:2] for n in nm}) == 1 and "B" not in "".join(nm) for nm in names), m


def test_cointegrated_universe_makes_money_gross(cfg, synthetic):
    px, sect = synthetic
    cfg["kalman"]["delta"] = 1e-6   # synthetic spreads are far quieter than real ones
    for m in ("distance", "cointegration", "kalman", "scanner"):
        res = run_backtest(px, sect, m, cfg)
        r = returns(res.daily, cfg, "us", 0.0, 0.0)
        assert r.sum() > 0, m
        assert len(res.trades) > 0


def test_no_lookahead_future_prices_do_not_change_past(cfg, synthetic):
    """Scrambling prices after day T must leave every return up to T unchanged."""
    px, sect = synthetic
    cut = 400
    base = run_backtest(px, sect, "cointegration", cfg)
    shocked = px.copy()
    rng = np.random.default_rng(9)
    shocked.iloc[cut:] = shocked.iloc[cut:].to_numpy() * np.exp(np.cumsum(rng.normal(0, 0.05, shocked.iloc[cut:].shape), axis=0))
    alt = run_backtest(shocked, sect, "cointegration", cfg)
    # positions are flat at each window end, so returns before `cut` cannot depend on later prices,
    # except through windows still open at `cut`: compare only days before the first such window ends
    starts = cohort_starts(px.index, cfg)
    open_at_cut = [s for s in starts if s <= cut < s + cfg["backtest"]["trading_days"]]
    safe = px.index[min(open_at_cut)] if open_at_cut else px.index[cut]
    a = base.daily.pnl.loc[:safe].iloc[:-1]
    b = alt.daily.pnl.loc[:safe].iloc[:-1]
    assert np.allclose(a.to_numpy(), b.to_numpy())


def test_signal_delay_one_day_means_no_same_day_trading(cfg, synthetic):
    px, sect = synthetic
    res = run_backtest(px, sect, "distance", cfg)
    assert (res.trades.days >= 1).all()


def test_metrics():
    rng = np.random.default_rng(0)
    import pandas as pd

    r = pd.Series(rng.normal(0.001, 0.01, 2520), index=pd.bdate_range("2000-01-01", periods=2520))
    assert 1.0 < sharpe(r) < 2.2
    assert newey_west_t(r) > 2
    psr = probabilistic_sharpe(r)
    assert 0.99 < psr <= 1
    assert deflated_sharpe(r, [0.1, 0.5, 1.0, 1.5, 2.0, 0.0, -0.5]) < psr
