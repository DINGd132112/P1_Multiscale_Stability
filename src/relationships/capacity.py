"""Capacity audit utilities (revision v1.2).

Four distinct concepts are reported separately, never merged into one "capacity" number:

1. **parameter count** — trainable parameters (many B2 estimators have none);
2. **effective degrees of freedom** — statistical complexity of the estimator;
3. **compute budget** — relationship-estimation count / window / CPU-GPU time;
4. **input information** — variables, history window, observations.

The audit produces analytic counts only; wall-clock numbers require authorised experiments and are
marked ``PENDING_AUTHORISED_EXPERIMENT``.
"""
from __future__ import annotations

from typing import Dict, Optional

import numpy as np


def a2_parameter_count(n_variables: int, lags: int) -> int:
    """Univariate ridge AR per variable: ``lags`` coefficients per variable (closed form)."""
    return int(n_variables) * int(lags)


def ridge_var_parameter_count(n_variables: int, lags: int) -> int:
    """Ridge VAR: ``p * p * lags`` coefficients + ``p`` residual scales (closed form)."""
    return int(n_variables) * int(n_variables) * int(lags) + int(n_variables)


def estimator_parameter_count(estimator_type: str, n_variables: int, lags: int = 16) -> Optional[int]:
    t = estimator_type.lower()
    if t in ("pearson", "spearman", "partial_correlation", "winsorized_pearson"):
        return 0  # closed-form estimator, no trainable parameters
    if t == "ridge_var":
        return ridge_var_parameter_count(n_variables, lags)
    return None


def effective_dof(estimator_type: str, n_variables: int, lags: int = 16) -> Optional[int]:
    """Estimator-specific effective degrees of freedom (documented convention).

    * correlation-type estimators: ``p(p-1)/2`` estimated correlations;
    * ridge-VAR: coefficient count (regularisation reduces effective dof; the value is an upper
      bound and is reported as such).
    """
    t = estimator_type.lower()
    p = int(n_variables)
    if t in ("pearson", "spearman", "partial_correlation", "winsorized_pearson"):
        return p * (p - 1) // 2
    if t == "ridge_var":
        return ridge_var_parameter_count(p, lags)
    return None


def relationship_estimation_count(n_windows: int, n_variables: int) -> int:
    """Number of relationship matrices estimated (equal for B2 and the D/E controls)."""
    return int(n_windows)


def input_information(n_variables: int, window: int, n_observations: int) -> Dict[str, int]:
    return {"n_variables": int(n_variables), "window_steps": int(window),
            "n_observations": int(n_observations)}


def capacity_profile(estimator_type: str, n_variables: int, n_windows: int,
                     window: int, n_observations: int, lags: int = 16) -> Dict[str, object]:
    return {
        "estimator_type": estimator_type,
        "parameter_count": estimator_parameter_count(estimator_type, n_variables, lags),
        "effective_dof": effective_dof(estimator_type, n_variables, lags),
        "compute_proxy": relationship_estimation_count(n_windows, n_variables),
        "input_information": input_information(n_variables, window, n_observations),
        "wall_clock": "PENDING_AUTHORISED_EXPERIMENT",
    }


def match_capacity(b2_type: str, n_variables: int, lags: int = 16) -> Dict[str, object]:
    """Capacity-matching verdict for A_cap against a B2 estimator type."""
    p = int(n_variables)
    b2_params = estimator_parameter_count(b2_type, p, lags)
    a2_params = a2_parameter_count(p, lags)
    if b2_params is None:
        return {"verdict": "NOT_IDENTIFIABLE", "reason": f"unknown estimator {b2_type!r}"}
    if b2_params == 0:
        return {
            "verdict": "MATCHED_BY_DOF_AND_COMPUTE_ONLY",
            "b2_parameter_count": 0,
            "a2_parameter_count": a2_params,
            "b2_effective_dof": effective_dof(b2_type, p, lags),
            "a2_effective_dof": a2_params,
            "reason": ("closed-form relationship estimator has no trainable parameters; A_cap "
                       "matches effective degrees of freedom, relationship-estimation count and "
                       "input information only"),
            "cannot_exclude": ["estimator-family differences", "statistical-freedom differences"],
        }
    matched = abs(b2_params - a2_params) <= max(1, int(0.10 * b2_params))
    return {
        "verdict": "PARAMETER_MATCH_POSSIBLE" if not matched else "A2_ALREADY_MATCHED",
        "b2_parameter_count": b2_params, "a2_parameter_count": a2_params,
        "tolerance": "10% of B2 parameter count",
        "requires": "widen A2 (lags/features) to fall inside the tolerance" if not matched else "none",
    }


def dof_ratio(a_cap_dof: Optional[int], b2_dof: Optional[int]) -> Optional[float]:
    if not a_cap_dof or not b2_dof:
        return None
    return float(a_cap_dof) / float(b2_dof)
