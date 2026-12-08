"""Static correlation-graph residual detector (graph anomaly detection baseline).

Method
------
1. Estimate the absolute-correlation matrix on the Fit block only.
2. Build a sparse graph: each node keeps its ``top_k`` strongest neighbours (self excluded);
   edge weights are normalised correlation magnitudes.
3. Predict each variable from its graph neighbourhood, ``x_hat_j = sum_k a_jk x_k``.
4. Score the step by the mean standardised squared residual
   ``mean_j (x_j - x_hat_j)^2 / var_j``, with ``var_j`` measured on the Fit block.

This is the static-graph variant of GDN-style detectors; dynamic/learned graphs are out of
scope for W1 (see docs/BASELINE_PROTOCOL.md).  Deterministic, strictly causal at step level.
"""
from __future__ import annotations

from typing import Dict, Optional

import numpy as np

from .base import BaseBaseline

DEFAULTS = {"top_k": 5, "var_floor": 1e-8}


class GraphResidualBaseline(BaseBaseline):
    name = "graph_residual"
    requires_training = False
    supports_gpu = False
    online_capable = True

    def _cfg(self) -> Dict:
        return {**DEFAULTS, **self.config}

    def fit(self, X_fit: np.ndarray, X_val: Optional[np.ndarray] = None) -> "GraphResidualBaseline":
        cfg = self._cfg()
        X = self._check_X(X_fit).astype(np.float64)
        d = X.shape[1]
        std = X.std(axis=0)
        std = np.where(std > 0, std, 1.0)
        Z = X / std
        C = np.corrcoef(Z, rowvar=False)
        C = np.nan_to_num(C, nan=0.0)
        np.fill_diagonal(C, 0.0)
        absC = np.abs(C)
        k = int(cfg["top_k"])
        A = np.zeros_like(absC)
        for j in range(d):
            idx = np.argsort(-absC[j])[:k]
            A[j, idx] = absC[j, idx]
        row_sum = A.sum(axis=1, keepdims=True)
        A = np.divide(A, np.where(row_sum > 0, row_sum, 1.0))
        Xhat = A @ X.T  # (d, T)
        resid = X.T - Xhat
        var = resid.var(axis=1)
        var = np.where(var > float(cfg["var_floor"]), var, 1.0)
        self.A_ = A
        self.var_ = var
        self.corr_ = C
        self.d_ = d
        self.mean_ = X.mean(axis=0)
        self.fitted = True
        return self

    def score(self, X: np.ndarray) -> np.ndarray:
        if not self.fitted:
            raise RuntimeError("fit() must be called before score()")
        X = self._check_X(X).astype(np.float64)
        Xhat = self.A_ @ X.T
        resid = X.T - Xhat
        return ((resid ** 2) / self.var_[:, None]).mean(axis=0)

    def graph_summary(self) -> Dict:
        n_edges = int((self.A_ > 0).sum())
        return {
            "n_nodes": int(self.d_),
            "n_edges": n_edges,
            "top_k": int(self._cfg()["top_k"]),
            "mean_edge_weight": float(self.A_[self.A_ > 0].mean()) if n_edges else 0.0,
        }

    def _save_payload(self) -> Dict:
        return {"class": type(self).__name__, "config": self.config, "A": self.A_,
                "var": self.var_, "corr": self.corr_, "mean": self.mean_}

    def _load_payload(self, payload: Dict) -> None:
        self.config = payload["config"]
        self.A_ = payload["A"]
        self.var_ = payload["var"]
        self.corr_ = payload["corr"]
        self.mean_ = payload["mean"]
        self.d_ = int(self.A_.shape[0])
