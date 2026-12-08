"""Unified evaluation bundle: one function produces every reported metric.

The same output schema is used by smoke tests, full experiments and the independent
recomputation entry point, so numbers are directly comparable and auditable.
"""
from __future__ import annotations

from typing import Dict, Iterable, Optional

import numpy as np

from . import calibration, events, pointwise


def evaluate_scores(
    labels: np.ndarray,
    scores: np.ndarray,
    calib_scores: Optional[np.ndarray] = None,
    threshold: Optional[float] = None,
    target_fpr: float = 0.01,
    merge_gap: int = 0,
) -> Dict[str, object]:
    """Full metric bundle for one (labels, scores) pair.

    Exactly one of ``calib_scores`` (threshol decalibrated from calibration scores) or
    ``threshold`` (explicit) must be given.
    """
    labels = np.asarray(labels).astype(np.int8)
    scores = np.asarray(scores, dtype=np.float64)
    if len(labels) != len(scores):
        raise ValueError(f"length mismatch: {len(labels)} labels vs {len(scores)} scores")

    out: Dict[str, object] = {
        "n_steps": int(len(labels)),
        "n_positive": int(labels.sum()),
        "anomaly_rate": float(labels.mean()) if len(labels) else float("nan"),
        "merge_gap": int(merge_gap),
    }
    out.update(pointwise.ranking_metrics(labels, scores))

    if threshold is None:
        if calib_scores is None:
            raise ValueError("provide either calib_scores or threshold")
        thr = calibration.threshold_at_fpr(calib_scores, target_fpr)
        out["threshold_source"] = "calibration_split"
        out["target_fpr"] = float(target_fpr)
        out["realized_calibration_fpr"] = calibration.realized_fpr(calib_scores, thr)
    else:
        thr = float(threshold)
        out["threshold_source"] = "explicit"
    out["threshold"] = float(thr)

    alarms = calibration.apply_threshold(scores, thr)
    out.update(pointwise.precision_recall_f1(labels, alarms))
    out.update(events.event_detection(labels, alarms, merge_gap=merge_gap))
    fa = events.false_alarm_stats(labels, alarms, merge_gap=merge_gap)
    out.update(fa)
    out["far_per_10k_normal"] = pointwise.far_per_10k(labels, alarms)
    out["anomaly_step_coverage"] = events.event_coverage_overlap(labels, alarms)
    return out


def evaluate_at_fprs(
    labels: np.ndarray,
    scores: np.ndarray,
    calib_scores: np.ndarray,
    fprs: Iterable[float] = (0.001, 0.005, 0.01, 0.02, 0.05),
    merge_gap: int = 0,
) -> Dict[str, Dict[str, object]]:
    """Metric bundle at several target calibration FPRs (the operating-point sweep)."""
    return {
        f"fpr_{f:g}": evaluate_scores(
            labels, scores, calib_scores=calib_scores, target_fpr=f, merge_gap=merge_gap
        )
        for f in fprs
    }


#: Machine-readable key order used by every table writer, so columns never drift.
RESULT_COLUMNS = [
    "dataset", "baseline", "seed", "split", "target_fpr", "threshold",
    "auroc", "auprc_ap", "auprc_trapz",
    "precision", "recall", "f1",
    "event_recall", "n_events", "n_detected",
    "mean_first_detection_delay", "median_first_detection_delay",
    "far_per_10k_normal", "fp_steps", "n_alarm_events", "fp_alarm_events",
    "realized_calibration_fpr", "n_steps", "n_positive", "anomaly_rate",
]


def flatten_result(dataset: str, baseline: str, seed: Optional[int], res: Dict[str, object]) -> Dict[str, object]:
    row = {"dataset": dataset, "baseline": baseline, "seed": seed, "split": "final_test"}
    for col in RESULT_COLUMNS:
        if col in res:
            row[col] = res[col]
    return row
