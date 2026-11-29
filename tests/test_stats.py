import numpy as np
from statsmodels.tsa.stattools import coint

from cpte import stats


def test_engle_granger_matches_statsmodels():
    rng = np.random.default_rng(3)
    n = 252
    x = np.cumsum(rng.normal(size=(n, 4)), axis=0) + 100
    y = x[:, [0]] * 0.8 + rng.normal(size=(n, 1)) * 2
    logp = np.log(np.column_stack([y, x]))
    i, j = np.array([0, 0, 1]), np.array([1, 2, 2])
    res = stats.engle_granger(logp, i, j)
    for k in range(3):
        a, b = (j[k], i[k]) if res["flip"][k] else (i[k], j[k])
        t, p, _ = coint(logp[:, a], logp[:, b], maxlag=1, autolag=None)
        assert np.isclose(res["tstat"][k], t, rtol=1e-6)
        assert np.isclose(res["pvalue"][k], p, atol=1e-5)
    assert res["pvalue"][0] < 0.01   # the cointegrated pair is found


def test_ssd_matches_brute_force():
    rng = np.random.default_rng(1)
    p = rng.lognormal(size=(50, 5))
    i, j = stats.all_pairs(np.zeros(5), same_group=True)
    d = stats.ssd(p, i, j)
    brute = [((p[:, a] - p[:, b]) ** 2).sum() for a, b in zip(i, j)]
    assert np.allclose(d, brute)


def test_all_pairs_respects_groups():
    i, j = stats.all_pairs(np.array(["a", "a", "b", "b", "b"]))
    assert len(i) == 1 + 3
    assert all(g in ((0, 1), (2, 3), (2, 4), (3, 4)) for g in zip(i, j))


def test_half_life_of_ar1():
    rng = np.random.default_rng(0)
    phi, s = 0.9, np.zeros(20000)
    for t in range(1, len(s)):
        s[t] = phi * s[t - 1] + rng.normal()
    assert abs(stats.half_life(s)[0] - np.log(2) / -np.log(phi)) < 0.6
    assert np.isinf(stats.half_life(np.cumsum(np.ones(100)))[0])


def test_johansen_detects_cointegration():
    rng = np.random.default_rng(5)
    x = np.cumsum(rng.normal(size=500))
    y = 1.5 * x + rng.normal(size=500)
    ok, beta, _ = stats.johansen(y, x)
    assert ok and abs(beta - 1.5) < 0.1
    ok2, _, _ = stats.johansen(np.cumsum(rng.normal(size=500)), x)
    assert not ok2
