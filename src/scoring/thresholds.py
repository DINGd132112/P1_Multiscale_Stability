"""Threshold calibration and the mandatory diagnostics for Paper 1.

Important protocol note
-----------------------
The preregistered quantile method is **linear** (`numpy.quantile(..., method="linear")`), matching
the 430 completed baseline runs.  The legacy P1 module `src/evaluation/calibration.py` uses
`method="higher"` for the P1 60/20/20 protocol; the two must not be mixed.  Paper 1 code uses
`threshold_at_fpr_linear` exclusively (see `docs/PROVENANCE_SPEC.md` and the preregistration §10).
"""
from __future__ import annotations

from typing import Dict, Iterable

import numpy as np


def threshold_at_fpr_linear(calib_scores: np.ndarray, target_fpr: float) -> float:
    s = np.asarray(calib_scores, dtype=np.float64)
    s = s[np.isfinite(s)]
    if s.size == 0:
        raise ValueError("no finite calibration scores")
    if not (0.0 < target_fpr < 1.0):
        raise ValueError(f"target_fpr must be in (0, 1), got {target_fpr}")
    return float(np.quantile(s, 1.0 - target_fpr, method="linear"))


def realised_fpr(scores: np.ndarray, threshold: float) -> float:
    s = np.asarray(scores, dtype=np.float64)
    s = s[np.isfinite(s)]
    if s.size == 0:
        return float("nan")
    return float((s >= threshold).mean())


def calibrate_bundle(calib_scores: np.ndarray, targets: Iterable[float]) -> Dict[str, Dict[str, float]]:
    out: Dict[str, Dict[str, float]] = {}
    for t in targets:
        t = float(t)
        out[f"fpr_{t:g}"] = {"target_fpr": t,
                             "threshold": threshold_at_fpr_linear(calib_scores, t)}
    return out
