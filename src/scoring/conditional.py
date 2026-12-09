"""Group B1 — conditional-response scorer.

For every target variable ``j`` the model predicts ``x_t[j]`` from the stacked lagged values of
**all** variables (``x_{t-1..t-L}``).  The residual is standardised by its Fit residual scale; the
score is the nan-safe max over targets.  This is the conditional-response layer, not the relational
layer: it asks "is this variable's response unusual given the others", not "has the dependency
structure changed".
"""
from __future__ import annotations

import numpy as np

from .base import ScoreProvider


def _lagged_all(X: np.ndarray, lags: int) -> np.ndarray:
    n, p = X.shape
    rows = n - lags
    Z = np.empty((rows, p * lags), dtype=np.float64)
    for lag in range(1, lags + 1):
        Z[:, (lag - 1) * p: lag * p] = X[lags - lag: n - lag]
    return Z


class ConditionalResidualScorer(ScoreProvider):
    name = "B1-conditional-residual"
    level = "conditional"

    def __init__(self, variable_names=None, lags: int = 16, alpha: float = 1.0) -> None:
        super().__init__(variable_names)
        self.lags = int(lags)
        self.alpha = float(alpha)
        self.needs_window = self.lags

    def fit(self, X_fit: np.ndarray) -> "ConditionalResidualScorer":
        X = self._check_X(X_fit)
        if X.shape[0] <= self.lags + 2:
            raise ValueError("Fit split too short for the requested lags")
        self._n_variables = X.shape[1]
        Z = _lagged_all(X, self.lags)
        Y = X[self.lags:]
        coef = np.zeros((Z.shape[1], Y.shape[1]), dtype=np.float64)
        scale = np.zeros(Y.shape[1], dtype=np.float64)
        A = Z.T @ Z + self.alpha * np.eye(Z.shape[1])
        for j in range(Y.shape[1]):
            coef[:, j] = np.linalg.solve(A, Z.T @ Y[:, j])
            resid = Y[:, j] - Z @ coef[:, j]
            s = float(np.std(resid))
            scale[j] = s if s > 0 else 1.0
        self._coef = coef
        self._scale = scale
        return self

    def score(self, X: np.ndarray) -> np.ndarray:
        X = self._check_X(X)
        n = X.shape[0]
        out = np.full(n, np.nan, dtype=np.float64)
        if n <= self.lags:
            return out
        Z = _lagged_all(X, self.lags)
        resid = Z @ self._coef - X[self.lags:]
        out[self.lags:] = np.nanmax(np.abs(resid) / self._scale, axis=1)
        return out
