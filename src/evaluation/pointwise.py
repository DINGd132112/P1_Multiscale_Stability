"""Point-level anomaly-detection metrics, implemented from their definitions.

Primary ranking metrics
-----------------------
AUROC
    ``P(s(x_anomaly) > s(x_normal))`` with ties counted as 0.5, computed by sorting.
AUPRC
    Reported two ways because the literature conflates them:
    * ``auprc_ap``  — average precision (step-wise, sklearn definition), the primary
      number;
    * ``auprc_trapz`` — trapezoidal area under the precision-recall curve.
    They only coincide in the limit of a dense, tie-free score.
"""
from __future__ import annotations

from typing import Dict

import numpy as np


def _binary_arrays(labels: np.ndarray, scores: np.ndarray):
    y = np.asarray(labels).astype(np.int8)
    s = np.asarray(scores, dtype=np.float64)
    if y.ndim != 1 or s.ndim != 1:
        raise ValueError("labels and scores must be 1-D")
    if len(y) != len(s):
        raise ValueError(f"length mismatch: {len(y)} labels vs {len(s)} scores")
    if not np.isin(y, [0, 1]).all():
        raise ValueError("labels must be binary 0/1")
    return y, s


def auroc(labels: np.ndarray, scores: np.ndarray) -> float:
    """Area under the ROC curve via the Mann-Whitney U statistic (tie-aware)."""
    y, s = _binary_arrays(labels, scores)
    n_pos = int(y.sum())
    n_neg = int(len(y) - n_pos)
    if n_pos == 0 or n_neg == 0:
        return float("nan")
    order = np.argsort(s, kind="mergesort")
    s_sorted = s[order]
    y_sorted = y[order]
    # average ranks (1-based) with ties
    ranks = np.empty(len(s), dtype=np.float64)
    i = 0
    while i < len(s):
        j = i
        while j + 1 < len(s) and s_sorted[j + 1] == s_sorted[i]:
            j += 1
        ranks[i: j + 1] = (i + j + 2) / 2.0
        i = j + 1
    # ranks are in sorted order; scatter back is unnecessary because we only need sum
    # of ranks of the positives, computed by summing the ranks of the positive entries.
    rank_sorted = np.empty(len(s), dtype=np.float64)
    rank_sorted[order] = ranks
    sum_pos_ranks = float(rank_sorted[y == 1].sum())
    u = sum_pos_ranks - n_pos * (n_pos + 1) / 2.0
    return float(u / (n_pos * n_neg))


def precision_recall_curve(labels: np.ndarray, scores: np.ndarray):
    """Precision/recall at every distinct threshold (descending), sklearn-compatible."""
    y, s = _binary_arrays(labels, scores)
    order = np.argsort(-s, kind="mergesort")
    y_sorted = y[order]
    s_sorted = s[order]
    tp = np.cumsum(y_sorted)
    fp = np.cumsum(1 - y_sorted)
    n_pos = int(y.sum())
    # keep only the last index of each distinct score block
    distinct = np.where(np.diff(s_sorted))[0]
    threshold_idx = np.r_[distinct, len(s_sorted) - 1]
    tp = tp[threshold_idx]
    fp = fp[threshold_idx]
    precision = tp / np.maximum(tp + fp, 1)
    recall = tp / max(n_pos, 1)
    thresholds = s_sorted[threshold_idx]
    # sklearn convention: prepend (precision=1, recall=0)
    precision = np.r_[1.0, precision]
    recall = np.r_[0.0, recall]
    return precision, recall, thresholds


def auprc_ap(labels: np.ndarray, scores: np.ndarray) -> float:
    """Average precision: sum (R_n - R_{n-1}) * P_n over the PR curve."""
    precision, recall, _ = precision_recall_curve(labels, scores)
    return float(np.sum(np.diff(recall) * precision[1:]))


def auprc_trapz(labels: np.ndarray, scores: np.ndarray) -> float:
    precision, recall, _ = precision_recall_curve(labels, scores)
    return float(np.trapezoid(precision, recall)) if hasattr(np, "trapezoid") else float(np.trapz(precision, recall))


def confusion(labels: np.ndarray, alarms: np.ndarray) -> Dict[str, int]:
    y = np.asarray(labels).astype(bool)
    a = np.asarray(alarms).astype(bool)
    if len(y) != len(a):
        raise ValueError("labels and alarms length mismatch")
    tp = int(np.logical_and(y, a).sum())
    fp = int(np.logical_and(~y, a).sum())
    fn = int(np.logical_and(y, ~a).sum())
    tn = int(np.logical_and(~y, ~a).sum())
    return {"tp": tp, "fp": fp, "fn": fn, "tn": tn}


def precision_recall_f1(labels: np.ndarray, alarms: np.ndarray) -> Dict[str, float]:
    c = confusion(labels, alarms)
    tp, fp, fn = c["tp"], c["fp"], c["fn"]
    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) else 0.0
    return {"precision": float(precision), "recall": float(recall), "f1": float(f1), **c}


def far_per_10k(labels: np.ndarray, alarms: np.ndarray) -> float:
    """False-alarm rate per 10,000 normal timesteps."""
    y = np.asarray(labels).astype(bool)
    a = np.asarray(alarms).astype(bool)
    n_normal = int((~y).sum())
    if n_normal == 0:
        return float("nan")
    return float(1e4 * np.logical_and(a, ~y).sum() / n_normal)


def ranking_metrics(labels: np.ndarray, scores: np.ndarray) -> Dict[str, float]:
    return {
        "auroc": auroc(labels, scores),
        "auprc_ap": auprc_ap(labels, scores),
        "auprc_trapz": auprc_trapz(labels, scores),
    }
