"""Group B2 — relational (structure-distance) scorer.

The scorer estimates the relationship structure in a causal trailing window and measures its
distance to the **Fit reference structure** estimated once on the Fit split.  It never reads
marginal scores or conditional residuals, so its evidence is structurally independent of groups A
and B1.

Distances (all in [0, inf); ``frobenius`` and ``topk_l1`` are normalised by the reference norm):

* ``frobenius``   — ``||A_t - A_ref||_F / (||A_ref||_F + eps)``
* ``topk_l1``     — L1 distance over the k largest reference edges / sum of their |weights|
* ``jaccard``     — ``1 - Jaccard(top-k edges of A_t, top-k edges of A_ref)``
"""
from __future__ import annotations

from typing import Optional

import numpy as np

from ..relationships.base import RelationshipEstimator
from ..relationships.stability import jaccard_topk, topk_edges
from .base import ScoreProvider


def _distance(A: np.ndarray, B: np.ndarray, metric: str, k: int) -> float:
    A = np.asarray(A, dtype=np.float64)
    B = np.asarray(B, dtype=np.float64)
    if metric == "frobenius":
        denom = float(np.linalg.norm(B)) or 1.0
        return float(np.linalg.norm(A - B) / denom)
    if metric == "topk_l1":
        idx = topk_edges(B, k)
        if not idx:
            return 0.0
        vals = [abs(float(A[i, j] - B[i, j])) for (i, j) in idx]
        denom = sum(abs(float(B[i, j])) for (i, j) in idx) or 1.0
        return float(sum(vals) / denom)
    if metric == "jaccard":
        return float(1.0 - jaccard_topk(A, B, k))
    raise ValueError(f"unknown relational metric {metric!r}")


class RelationalStructureScorer(ScoreProvider):
    name = "B2-relational-structure"
    level = "relational"

    def __init__(self, estimator: RelationshipEstimator, window: int = 128,
                 metric: str = "frobenius", k_edges: Optional[int] = None,
                 variable_names=None) -> None:
        super().__init__(variable_names or estimator.variable_names)
        if window < 3:
            raise ValueError("window must be >= 3")
        self.estimator = estimator
        self.window = int(window)
        self.metric = metric
        self.k_edges = int(k_edges) if k_edges else max(1, int(0.1 * window))
        self.needs_window = self.window
        self._reference = None

    def fit(self, X_fit: np.ndarray) -> "RelationalStructureScorer":
        X = self._check_X(X_fit)
        self.estimator.fit(X)
        ref = self.estimator.estimate(X)
        self._reference = ref.matrix.copy()
        self._kind = ref.kind
        return self

    def score(self, X: np.ndarray) -> np.ndarray:
        X = self._check_X(X)
        n = X.shape[0]
        out = np.full(n, np.nan, dtype=np.float64)
        if self._reference is None:
            raise RuntimeError("fit() must be called before score()")
        for t in range(self.window - 1, n):
            seg = X[t - self.window + 1: t + 1]
            est = self.estimator.clone()
            try:
                est.fit(seg)
                mat = est.estimate(seg).matrix
            except Exception:
                continue
            out[t] = _distance(mat, self._reference, self.metric, self.k_edges)
        return out
