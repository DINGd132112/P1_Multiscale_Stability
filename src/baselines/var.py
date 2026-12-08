"""Vector-autoregression (VAR) residual baseline — a classical statistical model.

Fits ``x_t ~ A_1 x_{t-1} + ... + A_p x_{t-p} + c`` by ridge regression on the Fit block and
scores each step by the whitened residual energy.  Deterministic: no seed variance.
"""
from __future__ import annotations

from typing import Dict, Optional

import numpy as np

from .base import BaseBaseline

DEFAULTS = {"lags": 5, "rcond": 1e-6, "whiten": True, "score_cap": 1e6}


class VARBaseline(BaseBaseline):
    name = "var"
    requires_training = False  # least-squares fit, not stochastic optimisation
    supports_gpu = False
    online_capable = True

    def _cfg(self) -> Dict:
        return {**DEFAULTS, **self.config}

    @staticmethod
    def _design(X: np.ndarray, p: int) -> np.ndarray:
        T, d = X.shape
        pad = np.repeat(X[:1], p, axis=0)
        padded = np.concatenate([pad, X], axis=0)  # padded[p:] == X
        cols = []
        for lag in range(1, p + 1):
            cols.append(padded[p - lag: p - lag + T])
        cols.append(np.ones((T, 1)))
        return np.concatenate(cols, axis=1)

    def fit(self, X_fit: np.ndarray, X_val: Optional[np.ndarray] = None) -> "VARBaseline":
        cfg = self._cfg()
        X = self._check_X(X_fit).astype(np.float64)
        p = int(cfg["lags"])
        Z = self._design(X, p)
        Y = X
        d = X.shape[1]
        # Truncated-SVD least squares: the lagged design is often near-collinear (many
        # near-constant channels), and a naive normal-equation solve produces numerically
        # explosive coefficients and unrealistic scores.
        B, _, rank, _ = np.linalg.lstsq(Z, Y, rcond=float(cfg["rcond"]))
        resid = Y - Z @ B
        sigma = resid.std(axis=0)
        sigma = np.where(sigma > 0, sigma, 1.0)
        self.B_ = B
        self.p_ = p
        self.sigma_ = sigma
        self.whiten_ = bool(cfg["whiten"])
        self.d_ = d
        self.rank_ = int(rank)
        self.fitted = True
        return self

    def score(self, X: np.ndarray) -> np.ndarray:
        if not self.fitted:
            raise RuntimeError("fit() must be called before score()")
        X = self._check_X(X).astype(np.float64)
        Z = self._design(X, self.p_)
        resid = X - Z @ self.B_
        if self.whiten_:
            resid = resid / self.sigma_
        # bound pathological scores caused by extreme out-of-support regressors
        cap = float(self.config.get("score_cap", 1e6))
        return np.minimum((resid ** 2).mean(axis=1), cap)

    def _save_payload(self) -> Dict:
        return {"class": type(self).__name__, "config": self.config, "B": self.B_,
                "p": self.p_, "sigma": self.sigma_, "whiten": self.whiten_}

    def _load_payload(self, payload: Dict) -> None:
        self.config = payload["config"]
        self.B_ = payload["B"]
        self.p_ = payload["p"]
        self.sigma_ = payload["sigma"]
        self.whiten_ = payload["whiten"]
