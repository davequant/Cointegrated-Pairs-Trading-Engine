"""Kalman-filter regression y_t = beta_t * x_t + alpha_t + e_t with random-walk states.

Follows the standard formulation popularised by Chan (2013, Algorithmic
Trading, ch. 3): state noise covariance delta / (1 - delta) * I, measurement
noise ``ve``. The trading signal is the one-step forecast error ``e`` scaled
by its predicted standard deviation ``sqrt(Q)``.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass
class KalmanResult:
    beta: np.ndarray   # hedge ratio, known at the close of each day (after the update)
    alpha: np.ndarray  # intercept
    e: np.ndarray      # one-step forecast error (uses the state up to the previous day)
    Q: np.ndarray      # its predicted variance

    @property
    def z(self) -> np.ndarray:
        return self.e / np.sqrt(self.Q)


def kalman_regression(y: np.ndarray, x: np.ndarray, delta: float = 1e-4, ve: float = 1e-3,
                      state0: tuple[float, float] = (0.0, 0.0), p0: float = 0.0) -> KalmanResult:
    """Filter the two-state regression. Written with explicit 2x2 algebra for speed."""
    n = len(y)
    w = delta / (1 - delta)
    b, a = float(state0[0]), float(state0[1])          # state (beta, alpha)
    p11, p12, p22 = float(p0), 0.0, float(p0)          # symmetric state covariance
    beta, alpha, e, Q = (np.empty(n) for _ in range(4))
    yv, xv = np.asarray(y, dtype=float), np.asarray(x, dtype=float)
    for t in range(n):
        r11, r12, r22 = p11 + w, p12, p22 + w          # predict: random-walk states
        xt = xv[t]
        f1 = r11 * xt + r12                            # R @ F with F = (x_t, 1)
        f2 = r12 * xt + r22
        q = xt * f1 + f2 + ve
        err = yv[t] - (b * xt + a)
        k1, k2 = f1 / q, f2 / q                        # Kalman gain
        b += k1 * err
        a += k2 * err
        p11, p12, p22 = r11 - k1 * f1, r12 - k1 * f2, r22 - k2 * f2
        e[t], Q[t], beta[t], alpha[t] = err, q, b, a
    return KalmanResult(beta, alpha, e, Q)
