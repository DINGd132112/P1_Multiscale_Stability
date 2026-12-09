"""Group C — label-free rank fusion of two score series.

The fusion rule is frozen in the preregistration: the rank mapping is estimated on the
**Calibration** score distribution (normal only) and then applied unchanged to test scores.
No weight is ever learned from labels or from test data.
"""
from __future__ import annotations

import numpy as np


class RankFusion:
    """``0.5 * P(calib_A <= a) + 0.5 * P(calib_B <= b)`` with the calibration ECDF frozen at fit time."""

    name = "C-rank-fusion"
    level = "fusion"

    def __init__(self, weight_a: float = 0.5) -> None:
        if not 0.0 <= weight_a <= 1.0:
            raise ValueError("weight_a must be in [0, 1]")
        self.weight_a = float(weight_a)
        self._sorted_a = None
        self._sorted_b = None

    def fit(self, calib_scores_a: np.ndarray, calib_scores_b: np.ndarray) -> "RankFusion":
        a = np.asarray(calib_scores_a, dtype=np.float64)
        b = np.asarray(calib_scores_b, dtype=np.float64)
        a = a[np.isfinite(a)]
        b = b[np.isfinite(b)]
        if a.size == 0 or b.size == 0:
            raise ValueError("calibration score series must contain finite values")
        self._sorted_a = np.sort(a)
        self._sorted_b = np.sort(b)
        return self

    @staticmethod
    def _ecdf(sorted_values: np.ndarray, values: np.ndarray) -> np.ndarray:
        # P(calib <= v) including ties, in [0, 1]
        idx = np.searchsorted(sorted_values, values, side="right")
        return idx / float(sorted_values.size)

    def score(self, scores_a: np.ndarray, scores_b: np.ndarray) -> np.ndarray:
        if self._sorted_a is None or self._sorted_b is None:
            raise RuntimeError("fit() must be called before score()")
        a = np.asarray(scores_a, dtype=np.float64)
        b = np.asarray(scores_b, dtype=np.float64)
        if a.shape != b.shape:
            raise ValueError("score series must have the same shape")
        finite = np.isfinite(a) & np.isfinite(b)
        out = np.full(a.shape, np.nan, dtype=np.float64)
        out[finite] = (self.weight_a * self._ecdf(self._sorted_a, a[finite])
                       + (1.0 - self.weight_a) * self._ecdf(self._sorted_b, b[finite]))
        return out
