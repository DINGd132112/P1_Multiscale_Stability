"""Correlation-based relationship estimators (R-P, R-S, R-PC).

All estimators return an **undirected** symmetric matrix with a zero diagonal.
Partial correlation is computed from the precision matrix (inverse covariance), standardised to
``[-1, 1]``; a shrinkage term keeps it defined when the window is rank-deficient (which happens for
short windows / many variables and must be reported rather than hidden).
"""
from __future__ import annotations

import numpy as np

from .base import RelationshipEstimator, RelationshipResult


def _safe_corr(X: np.ndarray) -> np.ndarray:
    C = np.corrcoef(X, rowvar=False)
    C = np.atleast_2d(np.asarray(C, dtype=np.float64))
    # a constant column yields nan; mark it as zero relationship and let the caller report it
    C = np.nan_to_num(C, nan=0.0)
    np.fill_diagonal(C, 0.0)
    return C


class PearsonCorrelation(RelationshipEstimator):
    name = "R-P"
    kind = "undirected"

    def fit(self, X_fit: np.ndarray) -> "PearsonCorrelation":
        self._check_X(X_fit)
        self._n_variables = X_fit.shape[1]
        return self

    def estimate(self, X: np.ndarray) -> RelationshipResult:
        X = self._check_X(X)
        names = self._names(X.shape[1])
        return RelationshipResult(matrix=_safe_corr(X), kind="undirected",
                                  target_names=names, source_names=names)


class SpearmanCorrelation(RelationshipEstimator):
    name = "R-S"
    kind = "undirected"

    def fit(self, X_fit: np.ndarray) -> "SpearmanCorrelation":
        self._check_X(X_fit)
        self._n_variables = X_fit.shape[1]
        return self

    @staticmethod
    def _rank_columns(X: np.ndarray) -> np.ndarray:
        from scipy.stats import rankdata

        return np.column_stack([rankdata(X[:, j]) for j in range(X.shape[1])])

    def estimate(self, X: np.ndarray) -> RelationshipResult:
        X = self._check_X(X)
        names = self._names(X.shape[1])
        return RelationshipResult(matrix=_safe_corr(self._rank_columns(X)), kind="undirected",
                                  target_names=names, source_names=names)


class PartialCorrelation(RelationshipEstimator):
    """Conditional dependence via the precision matrix.

    ``partial_corr(i, j) = -P[i, j] / sqrt(P[i, i] * P[j, j])``
    where ``P`` is the (shrunk) inverse covariance.  Units are a ``[-1, 1]`` partial correlation.
    """

    name = "R-PC"
    kind = "undirected"

    def __init__(self, variable_names=None, shrinkage: float = 1e-2) -> None:
        super().__init__(variable_names)
        if not 0.0 <= shrinkage < 1.0:
            raise ValueError("shrinkage must be in [0, 1)")
        self.shrinkage = float(shrinkage)

    def fit(self, X_fit: np.ndarray) -> "PartialCorrelation":
        X = self._check_X(X_fit)
        self._n_variables = X.shape[1]
        return self

    def clone(self) -> "PartialCorrelation":
        return type(self)(variable_names=list(self.variable_names), shrinkage=self.shrinkage)

    def estimate(self, X: np.ndarray) -> RelationshipResult:
        X = self._check_X(X)
        p = X.shape[1]
        names = self._names(p)
        C = np.cov(X, rowvar=False, bias=True)
        C = np.atleast_2d(np.asarray(C, dtype=np.float64))
        scale = float(np.mean(np.diag(C))) or 1.0
        C = C + self.shrinkage * scale * np.eye(p)
        try:
            P = np.linalg.inv(C)
        except np.linalg.LinAlgError:
            P = np.linalg.pinv(C)
        d = np.sqrt(np.abs(np.diag(P)))
        d[d == 0] = 1.0
        pc = -P / np.outer(d, d)
        pc = np.clip(np.nan_to_num(pc), -1.0, 1.0)
        np.fill_diagonal(pc, 0.0)
        pc = 0.5 * (pc + pc.T)  # numerically symmetric
        return RelationshipResult(
            matrix=pc, kind="undirected", target_names=names, source_names=names,
            extra={"shrinkage": self.shrinkage, "rank_deficient": bool(np.linalg.matrix_rank(C) < p)})


class WinsorizedPearson(RelationshipEstimator):
    """Robust Pearson: each variable winsorised at [q, 1-q] on the estimation window."""

    name = "R-WINS"
    kind = "undirected"

    def __init__(self, variable_names=None, tail: float = 0.01) -> None:
        super().__init__(variable_names)
        if not 0.0 <= tail < 0.5:
            raise ValueError("tail must be in [0, 0.5)")
        self.tail = float(tail)

    def fit(self, X_fit: np.ndarray) -> "WinsorizedPearson":
        X = self._check_X(X_fit)
        self._n_variables = X.shape[1]
        return self

    def clone(self) -> "WinsorizedPearson":
        return type(self)(variable_names=list(self.variable_names), tail=self.tail)

    def _winsorise(self, X: np.ndarray) -> np.ndarray:
        lo = np.quantile(X, self.tail, axis=0, method="linear")
        hi = np.quantile(X, 1.0 - self.tail, axis=0, method="linear")
        return np.clip(X, lo, hi)

    def estimate(self, X: np.ndarray) -> RelationshipResult:
        X = self._check_X(X)
        names = self._names(X.shape[1])
        return RelationshipResult(matrix=_safe_corr(self._winsorise(X)), kind="undirected",
                                  target_names=names, source_names=names)
