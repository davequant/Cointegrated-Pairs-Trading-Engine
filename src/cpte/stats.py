"""Pair statistics: distance (SSD), Engle-Granger and Johansen tests, half-life.

The Engle-Granger test is vectorised across all candidate pairs: one OLS
hedge regression and one augmented Dickey-Fuller regression per pair, solved
with closed-form 2x2 normal equations. It matches
``statsmodels.tsa.stattools.coint(y, x, maxlag=1, autolag=None)`` (checked in
the tests) but runs about a thousand pairs in milliseconds.
"""

from __future__ import annotations

import warnings

import numpy as np
from statsmodels.tsa.adfvalues import mackinnonp

# MacKinnon (1994/2010) p-values for N=2 with constant, tabulated once and interpolated:
# exact to ~1e-6 and thousands of times faster than calling mackinnonp per pair.
_T_GRID = np.linspace(-12.0, 4.0, 3201)
_P_GRID = np.array([mackinnonp(t, regression="c", N=2) for t in _T_GRID])


def _mackinnon(t: np.ndarray) -> np.ndarray:
    return np.interp(t, _T_GRID, _P_GRID)


def all_pairs(groups: np.ndarray, same_group: bool = True) -> tuple[np.ndarray, np.ndarray]:
    """Index arrays (i, j), i < j, of candidate pairs; optionally within the same group only."""
    n = len(groups)
    i, j = np.triu_indices(n, k=1)
    if same_group:
        keep = groups[i] == groups[j]
        i, j = i[keep], j[keep]
    return i, j


def ssd(norm_prices: np.ndarray, i: np.ndarray, j: np.ndarray) -> np.ndarray:
    """Sum of squared differences between normalised price paths (columns i and j)."""
    sq = (norm_prices ** 2).sum(axis=0)
    gram = norm_prices.T @ norm_prices
    return sq[i] + sq[j] - 2 * gram[i, j]


def ols_hedge(y: np.ndarray, x: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Column-wise OLS of y on [1, x]; returns (alpha, beta). y, x are (T, m)."""
    xm, ym = x.mean(0), y.mean(0)
    dx = x - xm
    beta = (dx * (y - ym)).sum(0) / (dx ** 2).sum(0)
    return ym - beta * xm, beta


def adf_t(e: np.ndarray, lags: int = 1) -> np.ndarray:
    """ADF t-statistic (no constant, `lags` augmentation terms) for each column of e."""
    de = np.diff(e, axis=0)
    y = de[lags:]
    cols = [e[lags:-1]] + [de[lags - k: -k] for k in range(1, lags + 1)]
    X = np.stack(cols, axis=-1)  # (n, m, k)
    XtX = np.einsum("nmk,nml->mkl", X, X)
    Xty = np.einsum("nmk,nm->mk", X, y)
    coef = np.linalg.solve(XtX, Xty[..., None])[..., 0]
    resid = y - np.einsum("nmk,mk->nm", X, coef)
    dof = y.shape[0] - X.shape[-1]
    s2 = (resid ** 2).sum(0) / dof
    var0 = s2 * np.linalg.inv(XtX)[:, 0, 0]
    return coef[:, 0] / np.sqrt(var0)


def engle_granger(logp: np.ndarray, i: np.ndarray, j: np.ndarray, lags: int = 1) -> dict:
    """Engle-Granger test in both directions for pairs (i, j) of log-price columns.

    Returns, per pair, the direction with the lower p-value: ``flip`` is True when
    j is the dependent variable. ``alpha``/``beta`` are the hedge regression of the
    dependent on the independent leg, ``sigma`` the residual standard deviation.
    """
    out = {}
    for name, (a, b) in (("ij", (i, j)), ("ji", (j, i))):
        y, x = logp[:, a], logp[:, b]
        alpha, beta = ols_hedge(y, x)
        e = y - alpha - beta * x
        t = adf_t(e, lags)
        out[name] = (alpha, beta, e.std(0, ddof=1), t, _mackinnon(t))
    flip = out["ji"][4] < out["ij"][4]
    res = {k: np.where(flip, out["ji"][n], out["ij"][n])
           for n, k in enumerate(("alpha", "beta", "sigma", "tstat", "pvalue"))}
    res["flip"] = flip
    return res


def johansen(y: np.ndarray, x: np.ndarray, level: float = 0.05) -> tuple[bool, float, float]:
    """Johansen trace test (constant, one lagged difference) for one pair.

    Returns (cointegrated at `level`, beta, trace statistic) where the
    cointegrating vector is normalised to (1, -beta).
    """
    from statsmodels.tsa.vector_ar.vecm import coint_johansen

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        r = coint_johansen(np.column_stack([y, x]), det_order=0, k_ar_diff=1)
    col = {0.10: 0, 0.05: 1, 0.01: 2}[level]
    v = np.real(r.evec[:, 0])
    lr = float(np.real(r.lr1[0]))
    return bool(lr > r.cvt[0, col]), float(-v[1] / v[0]), lr


def half_life(spread: np.ndarray) -> np.ndarray:
    """Mean-reversion half-life in days from an AR(1) fit, per column (inf if not mean-reverting)."""
    s = np.atleast_2d(spread.T).T
    lag, d = s[:-1], np.diff(s, axis=0)
    lm, dm = lag.mean(0), d.mean(0)
    b = ((lag - lm) * (d - dm)).sum(0) / ((lag - lm) ** 2).sum(0)
    with np.errstate(divide="ignore", invalid="ignore"):
        hl = np.where((b < 0) & (b > -1), -np.log(2) / np.log1p(b), np.inf)
    return hl
