"""Relationship-estimator factory used by the PREREG-06 training pipeline."""
from __future__ import annotations

from typing import Dict

from ..relationships import (
    PearsonCorrelation,
    PartialCorrelation,
    RidgeVAR,
    SpearmanCorrelation,
    WinsorizedPearson,
)

FROZEN_ESTIMATORS = ("R-P", "R-S", "R-PC", "R-RIDGE", "R-WINS")


def build_estimator(name: str, lags: int = 4):
    if name == "R-P":
        return PearsonCorrelation()
    if name == "R-S":
        return SpearmanCorrelation()
    if name == "R-PC":
        return PartialCorrelation()
    if name == "R-WINS":
        return WinsorizedPearson()
    if name == "R-RIDGE":
        return RidgeVAR(lags=int(lags))
    raise ValueError(f"unknown relationship estimator {name!r}; expected one of {FROZEN_ESTIMATORS}")


def estimator_parameters(name: str, n_variables: int, lags: int = 4) -> Dict[str, object]:
    """Closed-form parameter/free-dof profile (no trainable parameters for correlations)."""
    p = int(n_variables)
    if name == "R-RIDGE":
        return {"kind": "directed_ridge_var", "parameter_count": p * p * int(lags) + p,
                "effective_dof_upper_bound": p * p * int(lags) + p,
                "lags": int(lags)}
    if name in ("R-P", "R-S", "R-WINS"):
        return {"kind": "undirected_correlation", "parameter_count": 0,
                "effective_dof": p * (p - 1) // 2}
    if name == "R-PC":
        return {"kind": "undirected_partial_correlation", "parameter_count": 0,
                "effective_dof": p * (p - 1) // 2}
    raise ValueError(name)
