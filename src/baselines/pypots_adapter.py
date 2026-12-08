"""PyPOTS adapter: reconstruction-based scoring from a PyPOTS imputation model.

Verified API facts (probed on pypots 1.5, see results/audit/w1_baseline_interface.json)
--------------------------------------------------------------------------------------------
* ``pypots.anomaly_detection.*`` wrappers accept ``fit({'X': ...})`` / ``predict({'X': ...})``
  but their ``predict`` returns **only a binary int32 decision array** (cannot be used for
  AUROC/AUPRC, which require a continuous score).
* The underlying ``pypots.imputation.*`` model (accessible and also usable directly) returns
  ``{'imputation', 'reconstruction'}``; the reconstruction error is a continuous score.

This adapter therefore uses the imputation model and scores by mean squared reconstruction
error.  Because a window reconstruction uses the whole window, the adapter is explicitly
marked ``online_capable = False`` — that limitation is reported, not hidden.
"""
from __future__ import annotations

from typing import Dict, Optional

import numpy as np

from ..common.seeding import set_global_seed
from .base import BaseBaseline, get_torch_device

DEFAULTS = {
    "model": "DLinear",
    "n_steps": 24,
    "epochs": 2,
    "batch_size": 32,
    "lr": 1e-3,
    "stride_ratio": 0.5,
    "model_kwargs": {},
}


class PyPOTSAdapter(BaseBaseline):
    name = "pypots"
    requires_training = True
    supports_gpu = True
    online_capable = False  # window reconstruction is not strictly online
    continuous_score = True

    def _cfg(self) -> Dict:
        return {**DEFAULTS, **self.config}

    def _build(self, d: int):
        cfg = self._cfg()
        import pypots.imputation as imp

        cls = getattr(imp, cfg["model"], None)
        if cls is None:
            raise ValueError(f"PyPOTS imputation model {cfg['model']!r} not found")
        kwargs = dict(
            n_steps=int(cfg["n_steps"]),
            n_features=int(d),
            epochs=int(cfg["epochs"]),
            batch_size=int(cfg["batch_size"]),
            device=str(self.device),
            verbose=False,
            saving_path=None,
            model_saving_strategy=None,
        )
        mk = dict(cfg.get("model_kwargs") or {})
        if cfg["model"] == "DLinear":
            mk.setdefault("moving_avg_window_size", 3)
            mk.setdefault("individual", True)
        lr = float(cfg["lr"])
        try:
            from pypots.optim import Adam

            kwargs["optimizer"] = Adam(lr=lr)
        except Exception:  # pragma: no cover - API differences across versions
            pass
        kwargs.update(mk)
        return cls(**kwargs)

    def fit(self, X_fit: np.ndarray, X_val: Optional[np.ndarray] = None) -> "PyPOTSAdapter":
        cfg = self._cfg()
        X = self._check_X(X_fit)
        set_global_seed(self.seed)
        self.device_ = get_torch_device(self.device)
        self.n_steps_ = int(cfg["n_steps"])
        self.d_ = X.shape[1]
        n = len(X) // self.n_steps_
        if n == 0:
            raise ValueError(f"not enough rows ({len(X)}) for n_steps={self.n_steps_}")
        windows = X[: n * self.n_steps_].reshape(n, self.n_steps_, self.d_)
        self.model_ = self._build(self.d_)
        self.model_.fit({"X": windows})
        self.fitted = True
        return self

    def _windows(self, X: np.ndarray):
        T, d = X.shape
        w = self.n_steps_
        stride = max(1, int(round(w * float(self._cfg()["stride_ratio"]))))
        starts = list(range(0, max(T - w + 1, 1), stride))
        if starts[-1] != T - w:
            starts.append(max(T - w, 0))
        starts = sorted(set(starts))
        ends = [s + w for s in starts]
        return np.stack([X[s:e] for s, e in zip(starts, ends)]), starts

    def score(self, X: np.ndarray) -> np.ndarray:
        if not self.fitted:
            raise RuntimeError("fit() must be called before score()")
        X = self._check_X(X)
        T = len(X)
        w = self.n_steps_
        n = len(X) // w
        if n == 0:
            raise ValueError(f"series shorter than n_steps={w}")
        # Score the full series on non-overlapping windows (one predict call), then
        # broadcast each window's per-step error onto its steps.
        windows = X[: n * w].reshape(n, w, self.d_)
        out = self.model_.predict({"X": windows})
        recon = np.asarray(out.get("reconstruction", out["imputation"]), dtype=np.float64)
        err = ((recon - windows.astype(np.float64)) ** 2).mean(axis=2)  # (n, w)
        scores = np.empty(T, dtype=np.float64)
        flat = err.reshape(-1)
        scores[: n * w] = flat
        if T > n * w:  # tail: reuse the last window's per-step error profile
            scores[n * w:] = flat[-w:][: T - n * w]
        return scores

    def _save_payload(self) -> Dict:
        import io

        import torch

        buf = io.BytesIO()
        torch.save(self.model_.model.state_dict(), buf)
        return {
            "class": type(self).__name__,
            "config": self.config,
            "seed": self.seed,
            "n_steps": self.n_steps_,
            "d": self.d_,
            "weights": buf.getvalue(),
        }

    def _load_payload(self, payload: Dict) -> None:
        import io

        import torch

        self.config = payload["config"]
        self.seed = payload["seed"]
        self.n_steps_ = payload["n_steps"]
        self.d_ = payload["d"]
        self.device_ = get_torch_device(self.device)
        self.model_ = self._build(self.d_)
        self.model_.model.load_state_dict(
            torch.load(io.BytesIO(payload["weights"]), map_location="cpu")
        )
