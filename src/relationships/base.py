"""Relationship-estimator interface shared by RQ1 (stability) and group B (relational score).

Every estimator must:
* be fitted on the **Fit** split only;
* return a relationship matrix plus its kind (undirected / directed-by-target);
* never read labels or the test split.

The interface is deliberately tiny so that estimators are interchangeable in the preregistered
ablation (R-PC / R-RIDGE / R-S).
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Dict, List, Optional

import numpy as np


@dataclass
class RelationshipResult:
    """A relationship estimate.

    Attributes
    ----------
    matrix:
        Square ``(n_variables, n_variables)`` matrix of edge weights.
        Undirected estimators must return a symmetric matrix with a zero diagonal.
        Directed estimators return ``adj[target, source]`` (row = target, column = source).
    kind:
        ``"undirected"`` or ``"directed"``.
    target_names / source_names:
        Variable names in matrix order.
    extra:
        Estimator-specific artefacts (e.g. residual covariance, sparsity mask).
    """

    matrix: np.ndarray
    kind: str
    target_names: List[str] = field(default_factory=list)
    source_names: List[str] = field(default_factory=list)
    extra: Dict[str, object] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.matrix = np.asarray(self.matrix, dtype=np.float64)
        if self.matrix.ndim != 2 or self.matrix.shape[0] != self.matrix.shape[1]:
            raise ValueError(f"relationship matrix must be square, got {self.matrix.shape}")
        if self.kind not in ("undirected", "directed"):
            raise ValueError(f"kind must be 'undirected' or 'directed', got {self.kind!r}")
        if self.kind == "undirected" and not np.allclose(self.matrix, self.matrix.T, atol=1e-10):
            raise ValueError("undirected relationship matrix must be symmetric")
        if not np.all(np.isfinite(self.matrix)):
            raise ValueError("relationship matrix contains non-finite values")

    @property
    def n_variables(self) -> int:
        return int(self.matrix.shape[0])

    def edges(self) -> Dict[tuple, float]:
        """Edge list ``(target, source) -> weight``; only the upper triangle for undirected."""
        out: Dict[tuple, float] = {}
        n = self.n_variables
        for i in range(n):
            for j in range(n):
                if i == j:
                    continue
                if self.kind == "undirected" and j < i:
                    continue
                out[(i, j)] = float(self.matrix[i, j])
        return out


class RelationshipEstimator(ABC):
    """Fit-on-Fit, estimate-on-any-window estimator."""

    name: str = "base"
    kind: str = "undirected"

    def __init__(self, variable_names: Optional[List[str]] = None) -> None:
        self.variable_names = list(variable_names) if variable_names else []

    @abstractmethod
    def fit(self, X_fit: np.ndarray) -> "RelationshipEstimator":
        """Fit on the Fit split (``X_fit`` shape ``(n_samples, n_variables)``)."""

    @abstractmethod
    def estimate(self, X: np.ndarray) -> RelationshipResult:
        """Estimate the relationship structure from a window of data."""

    def clone(self) -> "RelationshipEstimator":
        """Fresh estimator with the same hyper-parameters (used for per-block estimation)."""
        return type(self)(variable_names=list(self.variable_names))

    # ------------------------------------------------------------------ helpers
    def _names(self, n: int) -> List[str]:
        if len(self.variable_names) == n:
            return self.variable_names
        return [f"x{i}" for i in range(n)]

    @staticmethod
    def _check_X(X: np.ndarray) -> np.ndarray:
        X = np.asarray(X, dtype=np.float64)
        if X.ndim != 2:
            raise ValueError(f"X must be 2-D (n_samples, n_variables), got {X.shape}")
        if X.shape[0] < 3:
            raise ValueError("need at least 3 samples to estimate relationships")
        if not np.all(np.isfinite(X)):
            raise ValueError("X contains non-finite values")
        return X
