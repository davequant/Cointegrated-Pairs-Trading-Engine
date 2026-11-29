"""Single-pair replication of a published example: Chan (2013) EWA/EWC Kalman pair.

Reproduces the accounting of the book's example: dollar positions
``units * (-beta * EWA, EWC)`` rebalanced daily with the filtered hedge
ratio, P&L on yesterday's positions, return = P&L / gross exposure. Entry
when the forecast error leaves +/- sqrt(Q), exit when it crosses zero.
Run gross (as published) and net of our cost assumption.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from .config import Config
from .kalman import kalman_regression
from .metrics import summary


def chan_kalman(px: pd.DataFrame, y: str, x: str, delta: float = 1e-4, ve: float = 1e-3,
                entry: float = 1.0, exit_: float = 0.0, cost_bps: float = 0.0) -> pd.DataFrame:
    """Daily returns of the Chan EWA/EWC Kalman strategy on price levels."""
    d = px[[x, y]].dropna()
    kf = kalman_regression(d[y].to_numpy(), d[x].to_numpy(), delta=delta, ve=ve)
    e, sq = kf.e, np.sqrt(kf.Q)
    n = len(d)
    units = np.zeros(n)
    u = 0.0
    for t in range(n):
        if u == 0:
            if e[t] < -entry * sq[t]:
                u = 1.0
            elif e[t] > entry * sq[t]:
                u = -1.0
        elif (u == 1 and e[t] > -exit_ * sq[t]) or (u == -1 and e[t] < exit_ * sq[t]):
            u = 0.0
        units[t] = u
    pos = np.column_stack([-kf.beta * units * d[x].to_numpy(), units * d[y].to_numpy()])
    ret_legs = d[[x, y]].pct_change().fillna(0).to_numpy()
    lag = np.vstack([np.zeros((1, 2)), pos[:-1]])
    pnl = (lag * ret_legs).sum(1)
    gross = np.abs(lag).sum(1)
    # traded notional: change in dollar positions beyond the passive drift
    drift = lag * (1 + ret_legs)
    traded = np.abs(pos - drift).sum(1)
    with np.errstate(invalid="ignore", divide="ignore"):
        r = np.where(gross > 0, pnl / gross, 0.0)
        c = np.where(gross > 0, cost_bps / 1e4 * traded / gross, 0.0)
    return pd.DataFrame({"gross": r, "net": r - c, "beta": kf.beta, "z": kf.z, "units": units},
                        index=d.index)


def run_chan(cfg: Config, etf_prices: pd.DataFrame) -> dict:
    rc = cfg["replication"]
    cost = rc["chan_cost_bps"]
    out = {}
    for label, start, end in (("published window", rc["chan_start"], rc["chan_end"]),
                              ("after publication", rc["chan_end"], None)):
        px = etf_prices.loc[start:end]
        df = chan_kalman(px, rc["chan_y"], rc["chan_x"], cost_bps=cost)
        out[label] = {"gross": summary(df.gross), "net": summary(df.net), "start": str(df.index[0].date()),
                      "end": str(df.index[-1].date()), "series": df}
    return out
