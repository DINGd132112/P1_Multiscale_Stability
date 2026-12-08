"""Traditional statistical detection: robust z-score / EWMA control chart.

Two operating modes (``method``):
* ``zscore``  — robust standardisation by the Fit median and IQR, score = mean z^2;
* ``ewma``    — exponentially weighted moving average of the robust z (causal recursion),
                score = mean of the squared smoothed z.

Both are deterministic (no seed variance) and strictly causal.
"""
from __future__ import annotations

from typing import Dict, Optional

import numpy as np

from .base import BaseBaseline

DEFAULTS = {"method": "ewma", "ewma_lambda": 0.2, "scale_floor": 1e-8}


class StatisticalBaseline(BaseBaseline):
    name = "statistical"
    requires_training = False
    supports_gpu = False
    online_capable = True

    def _cfg(self) -> Dict:
        return {**DEFAULTS, **self.config}

    def fit(self, X_fit: np.ndarray, X_val: Optional[np.ndarray] = None) -> "StatisticalBaseline":
        cfg = self._cfg()
        X = self._check_X(X_fit).astype(np.float64)
        med = np.median(X, axis=0)
        q1 = np.percentile(X, 25, axis=0)
        q3 = np.percentile(X, 75, axis=0)
        iqr = q3 - q1
        scale = iqr / 1.349
        fallback = X.std(axis=0)
        scale = np.where(scale > float(cfg["scale_floor"]), scale, fallback)
        scale = np.where(scale > float(cfg["scale_floor"]), scale, 1.0)
        self.median_ = med
        self.scale_ = scale
        self.method_ = str(cfg["method"])
        self.lam_ = float(cfg["ewma_lambda"])
        if not (0.0 < self.lam_ < 1.0):
            raise ValueError("ewma_lambda must be in (0, 1)")
        self.fitted = True
        return self

    def _z(self, X: np.ndarray) -> np.ndarray:
        return (X - self.median_) / self.scale_

    def score(self, X: np.ndarray) -> np.ndarray:
        if not self.fitted:
            raise RuntimeError("fit() must be called before score()")
        X = self._check_X(X).astype(np.float64)
        z = self._z(X)
        if self.method_ == "ewma":
            from scipy.signal import lfilter

            # e_t = (1-lam) z_t + lam e_{t-1}  — causal, zero initial state
            e = lfilter([1.0 - self.lam_], [1.0, -self.lam_], z, axis=0)
            return (e ** 2).mean(axis=1)
        if self.method_ == "zscore":
            return (z ** 2).mean(axis=1)
        raise ValueError(f"unknown method {self.method_}")

    def _save_payload(self) -> Dict:
        return {"class": type(self).__name__, "config": self.config, "median": self.median_,
                "scale": self.scale_, "method": self.method_, "lam": self.lam_}

    def _load_payload(self, payload: Dict) -> None:
        self.config = payload["config"]
        self.median_ = payload["median"]
        self.scale_ = payload["scale"]
        self.method_ = payload["method"]
        self.lam_ = payload["lam"]
