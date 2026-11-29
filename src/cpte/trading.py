"""Trading rules and the per-pair trade simulator.

Timing convention (no look-ahead): the signal z[k] uses prices up to the close
of trading day k. With ``delay=1`` the position is taken at the close of day
k+1 ("wait one day", Gatev et al. 2006) and earns returns from day k+2 on.
Every position is flat by the last day of the trading window.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np


@dataclass(frozen=True)
class Rule:
    entry_z: float = 2.0
    exit_z: float = 0.0
    stop_z: float = np.inf      # close if the spread diverges beyond this
    max_hold: float = np.inf    # close after this many days (time stop)
    delay: int = 1


def desired_positions(z: np.ndarray, rule: Rule, allowed: np.ndarray | None = None) -> np.ndarray:
    """Position in the spread wanted at each close: +1 long spread, -1 short, 0 flat.

    Long spread means long the dependent leg, short the hedge leg; it opens when
    z < -entry and closes once z >= -exit. After a stop-loss or time stop the
    pair may only re-open once |z| has come back inside the entry band.
    """
    n = len(z)
    d = np.zeros(n, dtype=np.int8)
    pos, held, blocked = 0, 0, False
    for k in range(n):
        zk = z[k]
        if not np.isfinite(zk):
            d[k] = pos
            continue
        if pos == 0:
            if blocked and abs(zk) < rule.entry_z:
                blocked = False
            ok = allowed is None or allowed[k]
            if not blocked and ok:
                if zk > rule.entry_z:
                    pos, held = -1, 0
                elif zk < -rule.entry_z:
                    pos, held = 1, 0
        else:
            held += 1
            converged = (pos == 1 and zk >= -rule.exit_z) or (pos == -1 and zk <= rule.exit_z)
            stopped = abs(zk) > rule.stop_z or held >= rule.max_hold
            if converged or stopped:
                pos, blocked = 0, bool(stopped and not converged)
        d[k] = pos
    return d


@dataclass
class SlotResult:
    pnl: np.ndarray        # gross P&L per $1 of slot capital, per day
    tc_units: np.ndarray   # notional traded per day (multiply by a flat cost rate)
    tc_cost: np.ndarray    # cost per day under the per-leg cost model (c_y, c_x)
    short: np.ndarray      # short notional held overnight (for borrow fees)
    held: np.ndarray       # 1 if the slot held or traded a position during the day
    trades: list = field(default_factory=list)  # (open, close, side, gross, tc_units, tc_cost, short_days)


def simulate(r_y: np.ndarray, r_x: np.ndarray, d: np.ndarray, notional, delay: int = 1,
             c_y: np.ndarray | None = None, c_x: np.ndarray | None = None) -> SlotResult:
    """Simulate one pair slot over a trading window.

    ``notional(k)`` gives the (dependent, hedge) dollar weights of one unit of
    long spread for a signal taken at day k. Weights drift with prices while a
    trade is open (buy and hold), as in GGR. ``c_y``/``c_x`` are optional cost
    rates per leg per side for each day.
    """
    n = len(d)
    c_y = np.zeros(n) if c_y is None else c_y
    c_x = np.zeros(n) if c_x is None else c_x
    h = np.zeros(n, dtype=np.int8)
    if delay:
        h[delay:] = d[:-delay]
    else:
        h[:] = d
    h[-1] = 0
    pnl, tcu, tcc, short, held = (np.zeros(n) for _ in range(5))
    w = np.zeros(2)
    cur, t_open = 0, -1
    trades = []
    acc = np.zeros(4)  # gross, tc_units, tc_cost, short notional-days of the open trade
    for k in range(n):
        if cur:
            pnl[k] = w[0] * r_y[k] + w[1] * r_x[k]
            acc[0] += pnl[k]
            w = w * (1 + np.array([r_y[k], r_x[k]]))
            held[k] = 1
        if h[k] != cur:
            if cur:  # close the open trade
                u, c = np.abs(w).sum(), abs(w[0]) * c_y[k] + abs(w[1]) * c_x[k]
                tcu[k] += u
                tcc[k] += c
                acc[1:3] += (u, c)
                trades.append((t_open, k, cur, *acc))
                w[:] = 0
            if h[k]:  # open a new one, sized on the signal day
                ny, nx = notional(k - delay)
                w = h[k] * np.array([ny, nx], dtype=float)
                u, c = np.abs(w).sum(), abs(w[0]) * c_y[k] + abs(w[1]) * c_x[k]
                tcu[k] += u
                tcc[k] += c
                t_open = k
                acc[:] = (0.0, u, c, 0.0)
            cur = h[k]
        if cur:
            short[k] = -w[w < 0].sum()
            acc[3] += short[k]
        if tcu[k] > 0:
            held[k] = 1   # a slot that trades today counts as employed capital today
    return SlotResult(pnl, tcu, tcc, short, held, trades)


def beta_notional(beta: float) -> tuple[float, float]:
    """Dollar weights for a log-price hedge ratio, scaled to $2 gross like GGR's $1 long / $1 short."""
    s = 2.0 / (1.0 + abs(beta))
    return s, -s * beta
