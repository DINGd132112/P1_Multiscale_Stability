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
        p = X.shape[1]
        d = p * self.lags
        n = X.shape[0]
        # The full lagged design is (n-lags, p*lags) and can exceed 7 GB for WADI.  Accumulate
        # the exact Gram matrix in time chunks instead (identical math, bounded memory).
        G = np.zeros((d, d), dtype=np.float64)
        R = np.zeros((d, p), dtype=np.float64)
        chunk = 16384
        rows_total = n - self.lags
        for start in range(0, rows_total, chunk):
            stop = min(rows_total, start + chunk)
            Zc = _lagged_all(X[start:stop + self.lags], self.lags)
            Yc = X[self.lags + start: self.lags + stop]
            G += Zc.T @ Zc
            R += Zc.T @ Yc
        A = G + self.alpha * np.eye(d)
        coef = np.linalg.solve(A, R)
        self._coef = np.asarray(coef, dtype=np.float64)
        # residual scale, also chunked
        sse = np.zeros(p, dtype=np.float64)
        for start in range(0, rows_total, chunk):
            stop = min(rows_total, start + chunk)
            Zc = _lagged_all(X[start:stop + self.lags], self.lags)
            Yc = X[self.lags + start: self.lags + stop]
            resid = Yc - Zc @ self._coef
            sse += (resid ** 2).sum(axis=0)
        scale = np.sqrt(sse / max(1, rows_total))
        self._scale = np.where(scale > 0, scale, 1.0)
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
