"""Causal preprocessing: forward-fill imputation and train-only standardisation.

Every transform is *fitted on the Fit block only* and then applied unchanged to Val,
Calib and Test.  Imputation is causal (each step only uses the past), so the online
constraint ``score(t) depends on x_{<=t}`` is preserved.

Nothing here is allowed to look at test labels or test statistics.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, Optional

import numpy as np


class CausalImputer:
    """Forward-fill along time, then fill leading gaps with the *training* median.

    A trailing/leading NaN run stays filled with the training median rather than a future
    value, so no future information leaks backwards.
    """

    def __init__(self, fill_value: Optional[np.ndarray] = None) -> None:
        self.fill_value = fill_value
        self.fitted_ = fill_value is not None

    def fit(self, X: np.ndarray) -> "CausalImputer":
        X = np.asarray(X, dtype=np.float64)
        with np.errstate(invalid="ignore"):
            med = np.nanmedian(X, axis=0)
        med = np.where(np.isfinite(med), med, 0.0)
        self.fill_value = med.astype(np.float64)
        self.fitted_ = True
        return self

    def transform(self, X: np.ndarray) -> np.ndarray:
        if not self.fitted_:
            raise RuntimeError("CausalImputer.transform called before fit")
        X = np.array(X, dtype=np.float64, copy=True)
        if X.ndim != 2:
            raise ValueError("expected 2-D array")
        if np.isposinf(X).any() or np.isneginf(X).any():
            # Inf is never silently imputed: it must be resolved by the data audit first.
            raise ValueError("non-finite (Inf) values found; raw data must be audited")
        ffilled = _forward_fill(X)
        missing = ~np.isfinite(ffilled)
        if missing.any():
            ffilled[missing] = np.take(self.fill_value, np.where(missing)[1])
        return ffilled

    def to_dict(self) -> Dict[str, object]:
        return {"method": "causal_ffill_then_train_median",
                "fill_value": None if self.fill_value is None else self.fill_value.tolist()}

    @classmethod
    def from_dict(cls, d: Dict[str, object]) -> "CausalImputer":
        fv = d.get("fill_value")
        return cls(None if fv is None else np.asarray(fv, dtype=np.float64))


def _forward_fill(X: np.ndarray) -> np.ndarray:
    """Vectorised forward fill along axis 0.

    Leading NaNs (before the first valid value of a column) remain NaN and are filled by
    the caller with the training median, so no future value ever propagates backwards.
    """
    mask = np.isnan(X)
    idx = np.where(~mask, np.arange(mask.shape[0])[:, None], 0)
    np.maximum.accumulate(idx, axis=0, out=idx)
    return np.take_along_axis(X, idx, axis=0)


class Standardizer:
    """Column-wise z-score with a scale floor; fitted on the Fit block only."""

    def __init__(self, mean: Optional[np.ndarray] = None, scale: Optional[np.ndarray] = None,
                 eps: float = 1e-8) -> None:
        self.mean = mean
        self.scale = scale
        self.eps = eps
        self.fitted_ = mean is not None and scale is not None

    def fit(self, X: np.ndarray) -> "Standardizer":
        X = np.asarray(X, dtype=np.float64)
        mean = X.mean(axis=0)
        std = X.std(axis=0)
        scale = np.where(std > self.eps, std, 1.0)
        self.mean, self.scale = mean, scale
        self.constant_columns_ = np.where(std <= self.eps)[0].tolist()
        self.fitted_ = True
        return self

    def transform(self, X: np.ndarray) -> np.ndarray:
        if not self.fitted_:
            raise RuntimeError("Standardizer.transform called before fit")
        return (np.asarray(X, dtype=np.float64) - self.mean) / self.scale

    def inverse_transform(self, X: np.ndarray) -> np.ndarray:
        return np.asarray(X, dtype=np.float64) * self.scale + self.mean

    def to_dict(self) -> Dict[str, object]:
        return {
            "method": "zscore_train_only",
            "mean": None if self.mean is None else self.mean.tolist(),
            "scale": None if self.scale is None else self.scale.tolist(),
            "eps_scale_floor": self.eps,
            "constant_columns": getattr(self, "constant_columns_", []),
        }

    @classmethod
    def from_dict(cls, d: Dict[str, object]) -> "Standardizer":
        mean = d.get("mean")
        scale = d.get("scale")
        obj = cls(None if mean is None else np.asarray(mean, dtype=np.float64),
                  None if scale is None else np.asarray(scale, dtype=np.float64),
                  eps=float(d.get("eps_scale_floor", 1e-8)))
        if obj.fitted_:
            obj.constant_columns_ = list(d.get("constant_columns", []))
        return obj


class Preprocessor:
    """Causal imputer + train-only standardiser, serialisable to JSON."""

    def __init__(self) -> None:
        self.imputer = CausalImputer()
        self.standardizer = Standardizer()

    def fit(self, X_fit: np.ndarray) -> "Preprocessor":
        self.imputer.fit(X_fit)
        self.standardizer.fit(self.imputer.transform(X_fit))
        return self

    def transform(self, X: np.ndarray) -> np.ndarray:
        return self.standardizer.transform(self.imputer.transform(X)).astype(np.float32)

    def to_dict(self) -> Dict[str, object]:
        return {"imputer": self.imputer.to_dict(), "standardizer": self.standardizer.to_dict()}

    @classmethod
    def from_dict(cls, d: Dict[str, object]) -> "Preprocessor":
        obj = cls()
        obj.imputer = CausalImputer.from_dict(d["imputer"])
        obj.standardizer = Standardizer.from_dict(d["standardizer"])
        return obj

    def save(self, path: Path) -> None:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(self.to_dict(), indent=2), encoding="utf-8")

    @classmethod
    def load(cls, path: Path) -> "Preprocessor":
        return cls.from_dict(json.loads(Path(path).read_text(encoding="utf-8")))
