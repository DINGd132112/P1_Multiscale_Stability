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
    n, p = X.shape
    rows = n - lags
    Z = np.empty((rows, p * lags), dtype=np.float64)
    for lag in range(1, lags + 1):
        Z[:, (lag - 1) * p: lag * p] = X[lags - lag: n - lag]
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
        Z = _lagged_own(X, self.lags)
        Y = X[self.lags:]
        coef = np.zeros((Z.shape[1], Y.shape[1]), dtype=np.float64)
        residual_scale = np.zeros(Y.shape[1], dtype=np.float64)
        for j in range(Y.shape[1]):
            A = Z.T @ Z + self.alpha * np.eye(Z.shape[1])
            coef[:, j] = np.linalg.solve(A, Z.T @ Y[:, j])
            resid = Y[:, j] - Z @ coef[:, j]
            scale = float(np.std(resid))
            residual_scale[j] = scale if scale > 0 else 1.0
        self._coef = coef
        self._residual_scale = residual_scale
        return self

    def score(self, X: np.ndarray) -> np.ndarray:
        X = self._check_X(X)
        n = X.shape[0]
        out = np.full(n, np.nan, dtype=np.float64)
        if n <= self.lags:
            return out
        Z = _lagged_own(X, self.lags)
        resid = Z @ self._coef - X[self.lags:]
        z = np.abs(resid) / self._residual_scale
        out[self.lags:] = np.nanmax(z, axis=1)
        return out
