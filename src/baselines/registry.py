"""Baseline registry: name -> class, with config-driven construction."""
from __future__ import annotations

from typing import Dict, List, Optional

from .ae import AutoEncoderBaseline
from .base import BaseBaseline
from .graph_residual import GraphResidualBaseline
from .lstm_pred import LSTMPredictorBaseline
from .pypots_adapter import PyPOTSAdapter
from .statistical import StatisticalBaseline
from .var import VARBaseline

REGISTRY: Dict[str, type] = {
    "ae": AutoEncoderBaseline,
    "lstm_pred": LSTMPredictorBaseline,
    "var": VARBaseline,
    "statistical": StatisticalBaseline,
    "graph_residual": GraphResidualBaseline,
    "pypots": PyPOTSAdapter,
}

#: human-readable family grouping used by the baseline protocol
FAMILY = {
    "ae": "deep_learning_reconstruction",
    "lstm_pred": "deep_learning_forecasting",
    "var": "classical_statistical",
    "statistical": "classical_statistical",
    "graph_residual": "graph_anomaly_detection",
    "pypots": "pypots_imputation_reconstruction",
}


def list_baselines() -> List[str]:
    return sorted(REGISTRY)


def get_baseline_class(name: str) -> type:
    key = str(name).lower()
    if key not in REGISTRY:
        raise KeyError(f"unknown baseline {name!r}; known: {list_baselines()}")
    return REGISTRY[key]


def build_baseline(
    name: str,
    config: Optional[Dict] = None,
    device: str = "cuda",
    seed: int = 42,
) -> BaseBaseline:
    cls = get_baseline_class(name)
    model = cls(config=config or {}, device=device, seed=seed)
    # device is only meaningful for the neural families
    if not model.supports_gpu:
        model.device = "cpu"
    return model


def describe_registry() -> Dict[str, Dict]:
    out = {}
    for name, cls in REGISTRY.items():
        try:
            inst = cls()
            out[name] = {**inst.describe(), "family": FAMILY.get(name, "unknown")}
        except Exception as exc:  # pragma: no cover
            out[name] = {"error": repr(exc), "family": FAMILY.get(name, "unknown")}
    return out
