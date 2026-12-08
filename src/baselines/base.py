"""Unified baseline interface.

Contract
--------
Every baseline exposes

    fit(X_fit, X_val=None) -> self        # training uses ONLY the Fit block
    score(X) -> np.ndarray of shape (T,)  # continuous anomaly score, higher = more anomalous

Causality: ``score`` for row ``t`` may depend only on ``X[:t+1]`` (never on future rows).
Windowed models therefore left-pad with the first row and emit a score for every step.

``requires_training=False`` baselines are deterministic transforms of the Fit block
(they still fit statistics there).  Neural baselines implement ``state_dict``/``load_state_dict``.
"""
from __future__ import annotations

import pickle
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Dict, Optional

import numpy as np


class BaselineError(RuntimeError):
    pass


def get_torch_device(prefer: str = "cuda"):
    """Return a torch device; never silently downgrade a requested GPU to CPU."""
    import torch

    if prefer == "cpu":
        return torch.device("cpu")
    if not torch.cuda.is_available():
        raise BaselineError(
            "a GPU device was requested but CUDA is not available; "
            "refusing to silently fall back to CPU"
        )
    return torch.device(prefer)


def make_causal_windows(X: np.ndarray, window: int) -> np.ndarray:
    """Left-pad with the first row so every step t has a window ending at t."""
    X = np.asarray(X, dtype=np.float32)
    if X.ndim != 2:
        raise ValueError("X must be 2-D")
    if window <= 0:
        raise ValueError("window must be positive")
    if len(X) == 0:
        return np.zeros((0, window, X.shape[1]), dtype=np.float32)
    pad = np.repeat(X[:1], window - 1, axis=0) if window > 1 else X[:0]
    padded = np.concatenate([pad, X], axis=0)
    return np.stack([padded[i: i + window] for i in range(len(X))], axis=0)


def make_history_windows(X: np.ndarray, window: int) -> np.ndarray:
    """Entry ``t`` holds ``X[t-window : t]`` (strictly past), left-padded causally.

    Used by one-step-ahead predictors: the score at t depends only on x_{<t}.
    """
    X = np.asarray(X, dtype=np.float32)
    if X.ndim != 2:
        raise ValueError("X must be 2-D")
    if window <= 0:
        raise ValueError("window must be positive")
    T, d = X.shape
    if T == 0:
        return np.zeros((0, window, d), dtype=np.float32)
    ext = np.concatenate([np.repeat(X[:1], window, axis=0), X], axis=0)  # ext[window:] == X
    return np.stack([ext[t: t + window] for t in range(T)], axis=0)


class BaseBaseline(ABC):
    #: registry name
    name: str = "base"
    #: does fit() perform optimisation (True) or just estimate statistics (False)?
    requires_training: bool = True
    supports_gpu: bool = False
    #: score(t) uses only x_{<=t}
    online_capable: bool = True
    #: continuous score available (False => only binary decisions)
    continuous_score: bool = True

    def __init__(self, config: Optional[Dict] = None, device: str = "cpu", seed: int = 42) -> None:
        self.config: Dict = dict(config or {})
        self.device = device
        self.seed = int(seed)
        self.fitted = False

    # -- interface -----------------------------------------------------------
    @abstractmethod
    def fit(self, X_fit: np.ndarray, X_val: Optional[np.ndarray] = None) -> "BaseBaseline":
        raise NotImplementedError

    @abstractmethod
    def score(self, X: np.ndarray) -> np.ndarray:
        raise NotImplementedError

    # -- reproducibility -----------------------------------------------------
    def state(self) -> Dict:
        return {"name": self.name, "config": self.config, "seed": self.seed, "fitted": self.fitted}

    def save(self, path: Path) -> Path:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "wb") as fh:
            pickle.dump(self._save_payload(), fh)
        return path

    def load(self, path: Path) -> "BaseBaseline":
        with open(Path(path), "rb") as fh:
            payload = pickle.load(fh)
        self._load_payload(payload)
        self.fitted = True
        return self

    def _save_payload(self) -> Dict:
        raise NotImplementedError(f"{self.name} does not implement save()")

    def _load_payload(self, payload: Dict) -> None:
        raise NotImplementedError(f"{self.name} does not implement load()")

    def describe(self) -> Dict:
        return {
            "name": self.name,
            "requires_training": self.requires_training,
            "supports_gpu": self.supports_gpu,
            "online_capable": self.online_capable,
            "continuous_score": self.continuous_score,
            "device": self.device,
            "config": self.config,
        }

    # -- helpers -------------------------------------------------------------
    @staticmethod
    def _check_X(X: np.ndarray) -> np.ndarray:
        X = np.asarray(X, dtype=np.float32)
        if X.ndim != 2:
            raise ValueError(f"expected 2-D array, got shape {X.shape}")
        if not np.isfinite(X).all():
            raise ValueError("X contains non-finite values; preprocessing must run first")
        return X
