"""Score-provider interface shared by groups A / B / C.

A scorer:
* is fitted on the **Fit** split only;
* maps a data matrix ``X`` (n_samples, n_variables) to a 1-D score series of the same length;
* never accepts labels and never sees the test split during fit.

``level`` is part of the contract (see `docs/PAPER1_RESEARCH_OBJECTIVES.md` §2):
``marginal`` = own history only, ``conditional`` = other variables + joint history,
``relational`` = distance between the estimated relationship structure and the Fit reference.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Optional

import numpy as np

LEVELS = ("marginal", "conditional", "relational")


class ScoreProvider(ABC):
    name: str = "base"
    level: str = "marginal"
    needs_window: int = 1

    def __init__(self, variable_names: Optional[list] = None) -> None:
        if self.level not in LEVELS:
            raise ValueError(f"level must be one of {LEVELS}, got {self.level!r}")
        self.variable_names = list(variable_names) if variable_names else []

    @abstractmethod
    def fit(self, X_fit: np.ndarray) -> "ScoreProvider":
        """Fit on the Fit split (no labels, no test data)."""

    @abstractmethod
    def score(self, X: np.ndarray) -> np.ndarray:
        """Return a 1-D score series aligned with the rows of ``X``."""

    # ------------------------------------------------------------------ helpers
    @staticmethod
    def _check_X(X: np.ndarray) -> np.ndarray:
        X = np.asarray(X, dtype=np.float64)
        if X.ndim != 2:
            raise ValueError(f"X must be 2-D (n_samples, n_variables), got {X.shape}")
        if not np.all(np.isfinite(X)):
            raise ValueError("X contains non-finite values")
        return X

    def describe(self) -> dict:
        return {"name": self.name, "level": self.level, "needs_window": self.needs_window,
                "n_variables": len(self.variable_names)}
