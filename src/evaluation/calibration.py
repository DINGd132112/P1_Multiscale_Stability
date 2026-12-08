"""Threshold calibration on the *calibration* split only.

Protocol
--------
* The calibration split is the tail of the official training split and carries no labels;
  it is assumed to be normal operation (see docs/DATA_PROTOCOL.md §4, documented risk).
* A target false-positive rate ``fpr`` maps to the threshold ``q_{1-fpr}`` of the
  calibration scores, computed with the ``higher`` quantile method so that the realised
  calibration FPR is never *below* the target by construction when possible.
* The same threshold is then applied unchanged to the final test split.
"""
from __future__ import annotations

from typing import Dict, Iterable

import numpy as np


def threshold_at_fpr(calib_scores: np.ndarray, target_fpr: float) -> float:
    s = np.asarray(calib_scores, dtype=np.float64)
    s = s[np.isfinite(s)]
    if s.size == 0:
        raise ValueError("no finite calibration scores")
    if not (0.0 < target_fpr < 1.0):
        raise ValueError(f"target_fpr must be in (0, 1), got {target_fpr}")
    return float(np.quantile(s, 1.0 - target_fpr, method="higher"))


def realized_fpr(scores: np.ndarray, threshold: float) -> float:
    s = np.asarray(scores, dtype=np.float64)
    s = s[np.isfinite(s)]
    if s.size == 0:
        return float("nan")
    return float((s >= threshold).mean())


def calibrate(calib_scores: np.ndarray, targets: Iterable[float]) -> Dict[str, Dict[str, float]]:
    return {
        f"fpr_{t:g}": {
            "target_fpr": float(t),
            "threshold": threshold_at_fpr(calib_scores, t),
            "realized_calibration_fpr": realized_fpr(calib_scores, threshold_at_fpr(calib_scores, t)),
        }
        for t in targets
    }


def apply_threshold(scores: np.ndarray, threshold: float) -> np.ndarray:
    return (np.asarray(scores, dtype=np.float64) >= threshold).astype(np.int8)
