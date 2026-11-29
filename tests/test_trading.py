import numpy as np

from cpte.kalman import kalman_regression
from cpte.trading import Rule, beta_notional, desired_positions, simulate


def test_entry_exit_rules():
    z = np.array([0, 2.5, 1.0, 0.1, -0.1, -2.2, -1.0, 0.5])
    d = desired_positions(z, Rule(2.0, 0.0))
    assert d.tolist() == [0, -1, -1, -1, 0, 1, 1, 0]


def test_stop_loss_blocks_reentry_until_back_inside_band():
    z = np.array([2.5, 4.5, 3.0, 2.5, 1.5, 2.5])
    d = desired_positions(z, Rule(2.0, 0.0, stop_z=4.0))
    assert d.tolist() == [-1, 0, 0, 0, 0, -1]


def test_time_stop():
    z = np.array([2.5, 2.4, 2.3, 2.2, 2.1])
    d = desired_positions(z, Rule(2.0, 0.0, max_hold=2))
    assert d.tolist() == [-1, -1, 0, 0, 0]


def test_simulate_one_day_delay_and_pnl():
    ry = np.array([0, 0, 0.01, 0.02, 0, 0])
    rx = np.array([0, 0, 0.00, -0.01, 0, 0])
    d = np.array([1, 1, 1, 0, 0, 0])            # signal on day 0
    res = simulate(ry, rx, d, lambda k: (1.0, -1.0), delay=1)
    # position taken at the close of day 1, earns day 2 and day 3, closed at the close of day 4 (signal day 3)
    assert res.pnl[1] == 0
    assert np.isclose(res.pnl[2], 0.01)
    assert np.isclose(res.pnl[3], 1.01 * 0.02 + 1.0 * 0.01)
    assert res.tc_units[1] == 2 and res.tc_units[4] > 0
    assert len(res.trades) == 1


def test_flat_at_window_end():
    d = np.ones(5, dtype=np.int8)
    res = simulate(np.full(5, 0.01), np.zeros(5), d, lambda k: (1.0, -1.0), delay=1)
    assert res.held[-1] == 1 and res.short[-1] == 0 and len(res.trades) == 1


def test_beta_notional_gross_two():
    a, b = beta_notional(0.5)
    assert np.isclose(abs(a) + abs(b), 2) and np.isclose(-b / a, 0.5)


def test_kalman_tracks_constant_beta():
    rng = np.random.default_rng(2)
    x = np.cumsum(rng.normal(size=2000)) + 100
    y = 0.7 * x + 5 + rng.normal(size=2000) * 0.5
    kf = kalman_regression(y, x, delta=1e-8, ve=0.25, p0=10.0)
    assert abs(kf.beta[-200:].mean() - 0.7) < 0.05
    assert abs(np.std(kf.z[500:]) - 1) < 0.2   # forecast errors are well scaled
