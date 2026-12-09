"""Group A — marginal (single-variable) baselines.

A1 `ZScoreScorer` uses only each variable's Fit mean/std and aggregates across variables with a
nan-safe max.  A2 `UnivariateARScorer` predicts each variable from **its own lags only** with a
ridge model and standardises the residual with the Fit residual scale.

Both are label-free and leave the first ``lags`` rows as NaN (insufficient history), which the
evaluation layer drops.
"""
from __future__ import annotations

from typing import Optional

import numpy as np

from .base import ScoreProvider


def _lagged_own(X: np.ndarray, lags: int) -> np.ndarray:
    """Own-history design matrix: each variable uses ONLY its own lags.

    Columns are grouped by lag, ``p`` columns per lag; only the diagonal entry of each block
    (own variable) is filled, the other variables' entries are structural zeros.  This keeps the
    marginal A1/A2 models strictly marginal (no other-variable information), which is required by
    the three-layer anomaly definition.
    """
    n, p = X.shape
    rows = n - lags
    Z = np.zeros((rows, p * lags), dtype=np.float64)
    for lag in range(1, lags + 1):
        block = (lag - 1) * p
        block_rows = X[lags - lag: n - lag]
        for j in range(p):
            Z[:, block + j] = block_rows[:, j]
    return Z


class ZScoreScorer(ScoreProvider):
    name = "A1-zscore"
    level = "marginal"
    needs_window = 1

    def fit(self, X_fit: np.ndarray) -> "ZScoreScorer":
        X = self._check_X(X_fit)
        self._mu = X.mean(axis=0)
        sd = X.std(axis=0)
        sd[sd == 0] = 1.0
        self._sd = sd
        return self

    def score(self, X: np.ndarray) -> np.ndarray:
        X = self._check_X(X)
        z = np.abs((X - self._mu) / self._sd)
        return np.nanmax(z, axis=1)


class UnivariateARScorer(ScoreProvider):
    name = "A2-univar-ar"
    level = "marginal"

    def __init__(self, variable_names=None, lags: int = 16, alpha: float = 1.0) -> None:
        super().__init__(variable_names)
        self.lags = int(lags)
        self.alpha = float(alpha)
        self.needs_window = self.lags

    def fit(self, X_fit: np.ndarray) -> "UnivariateARScorer":
        X = self._check_X(X_fit)
        if X.shape[0] <= self.lags + 2:
            raise ValueError("Fit split too short for the requested lags")
        self._n_variables = X.shape[1]
        p = X.shape[1]
        coef = np.zeros((self.lags, p), dtype=np.float64)
        scales = np.ones(p, dtype=np.float64)
        for j in range(p):
            Zj = self._own_design(X, j)
            y = X[self.lags:, j]
            A = Zj.T @ Zj + self.alpha * np.eye(self.lags)
            c = np.linalg.solve(A, Zj.T @ y)
            resid = y - Zj @ c
            s = float(np.std(resid))
            coef[:, j] = c
            scales[j] = s if s > 0 else 1.0
        self._coef = coef
        self._residual_scale = scales
        return self

    def _own_design(self, X: np.ndarray, j: int) -> np.ndarray:
        rows = X.shape[0] - self.lags
        Z = np.empty((rows, self.lags), dtype=np.float64)
        for lag in range(1, self.lags + 1):
            Z[:, lag - 1] = X[self.lags - lag: X.shape[0] - lag, j]
        return Z

    def score(self, X: np.ndarray) -> np.ndarray:
        X = self._check_X(X)
        n = X.shape[0]
        out = np.full(n, np.nan, dtype=np.float64)
        if n <= self.lags:
            return out
        z = np.empty((n - self.lags, X.shape[1]), dtype=np.float64)
        for j in range(X.shape[1]):
            Zj = self._own_design(X, j)
            resid = X[self.lags:, j] - Zj @ self._coef[:, j]
            z[:, j] = np.abs(resid) / self._residual_scale[j]
        out[self.lags:] = np.nanmax(z, axis=1)
        return out
