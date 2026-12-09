"""Mandatory diagnostics for Paper 1 (inherited from the W1.7 findings and the errata).

All functions are label-free except the time-block FPR helper, which takes a normal-mask for the
*diagnostic only*; the mask must never be used to select scores, thresholds or models.

Diagnostics
-----------
* ``eff_sample_size``      — ESS of a score series (initial-positive-sequence / ACF integral).
* ``effective_tail_points``— ``alpha * ESS`` at a target FPR.
* ``identifiability_flag`` — preregistered rule ``alpha * ESS >= 10``.
* ``time_block_fpr``       — FPR over equal-width contiguous test blocks (row order).
* ``threshold_gap_over_se``— ``(q99(test-normal) - threshold) / bootstrap SE``.
* ``score_q99_ratio``      — ``q99(test-normal) / q99(calibration)``.
"""
from __future__ import annotations

from typing import Dict, List, Optional

import numpy as np


def _acf(x: np.ndarray, max_lag: Optional[int] = None) -> np.ndarray:
    x = np.asarray(x, dtype=np.float64)
    x = x - x.mean()
    n = x.size
    denom = float(np.dot(x, x))
    if denom == 0.0:
        return np.array([1.0])
    max_lag = max_lag or min(n - 1, 2000)
    acf = np.empty(max_lag + 1, dtype=np.float64)
    for lag in range(max_lag + 1):
        acf[lag] = float(np.dot(x[:n - lag], x[lag:]) / denom)
    return acf


def ess_ips(values: np.ndarray, max_lag: Optional[int] = None) -> float:
    """Initial-positive-sequence ESS: ``n / (1 + 2*sum_{k>=1} rho_k)`` truncated at the first
    non-positive autocorrelation."""
    x = np.asarray(values, dtype=np.float64)
    x = x[np.isfinite(x)]
    n = x.size
    if n < 4:
        return float(n)
    acf = _acf(x, max_lag)
    total = 0.0
    for k in range(1, acf.size):
        if acf[k] <= 0:
            break
        total += acf[k]
    ess = n / (1.0 + 2.0 * total)
    return float(np.clip(ess, 1.0, float(n)))


def effective_tail_points(target_fpr: float, ess: float) -> float:
    return float(target_fpr) * float(ess)


def identifiability_flag(target_fpr: float, ess: float, min_points: float = 10.0) -> bool:
    return bool(effective_tail_points(target_fpr, ess) >= min_points)


def time_block_fpr(normal_mask: np.ndarray, alarm: np.ndarray, n_blocks: int = 10) -> Dict[str, object]:
    """FPR in each equal-width contiguous block of the test split (row order, label-free boundaries)."""
    normal = np.asarray(normal_mask).astype(bool)
    alarm = np.asarray(alarm).astype(bool)
    if normal.shape != alarm.shape:
        raise ValueError("normal_mask and alarm must have the same shape")
    n = normal.size
    edges = np.linspace(0, n, int(n_blocks) + 1).astype(int)
    out: List[Optional[float]] = []
    for i in range(int(n_blocks)):
        a, b = edges[i], edges[i + 1]
        if b <= a:
            out.append(None)
            continue
        nb = normal[a:b]
        if nb.sum() == 0:
            out.append(None)
            continue
        out.append(float(alarm[a:b][nb].mean()))
    finite = [v for v in out if v is not None]
    return {"n_blocks": int(n_blocks), "per_block": out,
            "mean": float(np.mean(finite)) if finite else float("nan"),
            "max": float(np.max(finite)) if finite else float("nan"),
            "block_edges": edges.tolist()}


def bootstrap_threshold_ci(calib_scores: np.ndarray, target_fpr: float,
                           n_boot: int = 2000, seed: int = 2026) -> Dict[str, float]:
    s = np.asarray(calib_scores, dtype=np.float64)
    s = s[np.isfinite(s)]
    rng = np.random.default_rng(seed)
    ths = np.empty(int(n_boot), dtype=np.float64)
    for i in range(int(n_boot)):
        sample = s[rng.integers(0, s.size, s.size)]
        ths[i] = float(np.quantile(sample, 1.0 - target_fpr, method="linear"))
    return {"threshold": float(np.quantile(s, 1.0 - target_fpr, method="linear")),
            "ci_low": float(np.quantile(ths, 0.025)),
            "ci_high": float(np.quantile(ths, 0.975)),
            "se": float(np.std(ths, ddof=1))}


def threshold_gap_over_se(test_normal_scores: np.ndarray, threshold: float,
                          target_fpr: float, n_boot: int = 2000, seed: int = 2026) -> Dict[str, float]:
    """``(q99(test-normal) - threshold) / bootstrap SE`` using the calibration threshold SE."""
    tn = np.asarray(test_normal_scores, dtype=np.float64)
    tn = tn[np.isfinite(tn)]
    q99 = float(np.quantile(tn, 0.99, method="linear"))
    # SE of the *test* q99 by block bootstrap is the relevant scale for the gap; use moving blocks
    rng = np.random.default_rng(seed)
    n = tn.size
    block = max(1, int(np.sqrt(n)))
    boots = np.empty(int(n_boot), dtype=np.float64)
    nb = int(np.ceil(n / block))
    for i in range(int(n_boot)):
        starts = rng.integers(0, n - block, nb)
        sample = np.concatenate([tn[s:s + block] for s in starts])[:n]
        boots[i] = float(np.quantile(sample, 0.99, method="linear"))
    se = float(np.std(boots, ddof=1))
    return {"q99_test_normal": q99, "threshold": float(threshold),
            "gap": float(q99 - threshold),
            "se": se, "gap_over_se": float((q99 - threshold) / se) if se > 0 else float("inf")}


def score_q99_ratio(calib_scores: np.ndarray, test_normal_scores: np.ndarray) -> float:
    c = np.asarray(calib_scores, dtype=np.float64)
    t = np.asarray(test_normal_scores, dtype=np.float64)
    c, t = c[np.isfinite(c)], t[np.isfinite(t)]
    qc = float(np.quantile(c, 0.99, method="linear"))
    qt = float(np.quantile(t, 0.99, method="linear"))
    if abs(qc) < 1e-12:
        return float("nan")
    return float(qt / qc)
