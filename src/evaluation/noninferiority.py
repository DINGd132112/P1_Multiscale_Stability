"""FPR non-inferiority as a one-sided paired block-bootstrap test (revision v1.3).

Point-estimate comparison (`delta <= margin`) is NOT a non-inferiority test.  This module
implements the preregistered test:

* compute FPR on normal test points only;
* pair the method and reference alarm sequences on the same test indices;
* resample **paired non-overlapping time blocks** with replacement (N1 bootstrap contract);
* recompute both FPRs and the four metric differences on every replicate;
* take the **one-sided 95% upper confidence bound** (alpha = 0.05, frozen before results);
* declare non-inferiority only if ``U_{0.95}(metric) <= margin``.

The non-inferiority margin itself remains the project owner's decision
(``margin=None`` -> ``BLOCKED_PENDING_OWNER_DECISION``); it must never be chosen from test results,
from a significance test, or by DeepSeek.

Metric definitions (all direction: smaller is better; non-inferiority means U <= margin):

* ``abs``        : ΔFPR = FPR_method − FPR_reference
* ``rel``        : (FPR_method + ε) / (FPR_reference + ε)
* ``burden``     : ΔFPR × 10,000  (extra false alarms per 10k normal steps)
* ``block_max``  : max_block FPR_method − max_block FPR_reference, recomputed inside every
                   bootstrap replicate (non-linear statistic)
"""
from __future__ import annotations

from typing import Dict, Optional, Sequence

import numpy as np

EPS = 1e-9
DEFAULT_ALPHA = 0.05
DEFAULT_N_REPS = 5000
DEFAULT_N_BLOCKS = 10
DEFAULT_SEED = 2026
MIN_VALID_REPS = 200
METRIC_KEYS = ("abs", "rel", "burden", "block_max")
STATUSES = ("PASS", "FAIL", "BLOCKED_PENDING_OWNER_DECISION", "NOT_IDENTIFIABLE")


# ------------------------------------------------------------------ point helpers
def delta_fpr(fpr_method: float, fpr_reference: float) -> float:
    return float(fpr_method) - float(fpr_reference)


def relative_ratio(fpr_method: float, fpr_reference: float) -> float:
    return float((fpr_method + EPS) / (fpr_reference + EPS))


def burden_per_10k(fpr: float) -> float:
    return float(fpr) * 10_000.0


def extra_burden_per_10k(fpr_method: float, fpr_reference: float) -> float:
    return float((fpr_method - fpr_reference) * 10_000.0)


# ------------------------------------------------------------------ block machinery
def _block_edges(n: int, n_blocks: int) -> np.ndarray:
    if n_blocks < 2:
        raise ValueError("n_blocks must be >= 2")
    return np.linspace(0, n, int(n_blocks) + 1).astype(int)


def _validate_binary(name: str, arr: np.ndarray) -> np.ndarray:
    a = np.asarray(arr)
    if a.ndim != 1:
        raise ValueError(f"{name} must be 1-D")
    if not np.isin(a, [0, 1]).all():
        raise ValueError(f"{name} must be binary 0/1")
    return a.astype(bool)


def _block_sums(mask: np.ndarray, edges: np.ndarray) -> np.ndarray:
    """Count True values inside each contiguous block."""
    n = mask.size
    idx = np.searchsorted(edges, np.arange(n), side="right") - 1
    idx = np.clip(idx, 0, len(edges) - 2)
    sums = np.zeros(len(edges) - 1, dtype=np.float64)
    np.add.at(sums, idx, mask.astype(np.float64))
    return sums


def _fpr_from_counts(alarm_count: np.ndarray, normal_count: np.ndarray) -> np.ndarray:
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(normal_count > 0, alarm_count / normal_count, np.nan)


def _metric_values(fpr_m: np.ndarray, fpr_r: np.ndarray) -> Dict[str, np.ndarray]:
    delta = fpr_m - fpr_r
    return {
        "abs": delta,
        "rel": (fpr_m + EPS) / (fpr_r + EPS),
        "burden": delta * 10_000.0,
    }


def paired_block_bootstrap_fpr(labels: np.ndarray, alarm_method: np.ndarray,
                               alarm_reference: np.ndarray, n_blocks: int = DEFAULT_N_BLOCKS,
                               n_reps: int = DEFAULT_N_REPS, seed: int = DEFAULT_SEED,
                               alpha: float = DEFAULT_ALPHA) -> Dict[str, object]:
    """Paired non-overlapping block bootstrap of FPR differences.

    Returns per-metric point estimates and one-sided upper bounds; the same sampled block indices
    are used for labels, method alarms and reference alarms.  ``block_max`` is recomputed inside
    each replicate from the resampled blocks (never from the original maximum).
    """
    y = _validate_binary("labels", labels)
    am = _validate_binary("alarm_method", alarm_method)
    ar = _validate_binary("alarm_reference", alarm_reference)
    if not (y.shape == am.shape == ar.shape):
        raise ValueError("labels and both alarm series must have identical shape")
    if not (0.0 < alpha < 0.5):
        raise ValueError("alpha must be in (0, 0.5)")
    normal = ~y
    n = y.size
    edges = _block_edges(n, n_blocks)
    normal_counts = _block_sums(normal, edges)
    if normal_counts.sum() == 0:
        return {"estimable": False, "reason": "no normal test points", "status": "NOT_IDENTIFIABLE"}
    alarm_m_counts = _block_sums(am & normal, edges)
    alarm_r_counts = _block_sums(ar & normal, edges)

    fpr_m_point = float(alarm_m_counts.sum() / normal_counts.sum())
    fpr_r_point = float(alarm_r_counts.sum() / normal_counts.sum())
    point = _metric_values(np.array([fpr_m_point]), np.array([fpr_r_point]))
    point = {k: float(v[0]) for k, v in point.items()}
    point["block_max"] = _block_max_delta(am, ar, normal, edges)

    rng = np.random.default_rng(int(seed))
    n_blocks_eff = len(normal_counts)
    sampled = np.empty((int(n_reps), 5), dtype=np.float64)  # abs, rel, burden, blockmax, blockmaxm
    valid = 0
    for r in range(int(n_reps)):
        choice = rng.integers(0, n_blocks_eff, n_blocks_eff)
        nc = normal_counts[choice].sum()
        if nc == 0:
            continue
        mc = alarm_m_counts[choice].sum()
        rc = alarm_r_counts[choice].sum()
        fpr_m = mc / nc
        fpr_r = rc / nc
        sampled[valid, 0] = fpr_m - fpr_r
        sampled[valid, 1] = (fpr_m + EPS) / (fpr_r + EPS)
        sampled[valid, 2] = (fpr_m - fpr_r) * 10_000.0
        # block-max: per resampled block occurrence, then max across occurrences
        nc_b = normal_counts[choice]
        with np.errstate(invalid="ignore", divide="ignore"):
            bm = np.where(nc_b > 0, alarm_m_counts[choice] / nc_b, np.nan)
            br = np.where(nc_b > 0, alarm_r_counts[choice] / nc_b, np.nan)
        if np.all(np.isnan(bm)):
            continue
        sampled[valid, 3] = np.nanmax(bm)
        sampled[valid, 4] = np.nanmax(br)
        valid += 1

    if valid < MIN_VALID_REPS:
        return {"estimable": False, "status": "NOT_IDENTIFIABLE",
                "reason": f"only {valid} valid bootstrap replicates (< {MIN_VALID_REPS})",
                "n_reps_requested": int(n_reps), "n_reps_effective": int(valid)}
    vals = sampled[:valid]
    upper = {
        "abs": float(np.quantile(vals[:, 0], 1.0 - alpha)),
        "rel": float(np.quantile(vals[:, 1], 1.0 - alpha)),
        "burden": float(np.quantile(vals[:, 2], 1.0 - alpha)),
        "block_max": float(np.quantile(vals[:, 3] - vals[:, 4], 1.0 - alpha)),
    }
    lower = {k: float(np.quantile(vals[:, i], alpha)) for i, k in enumerate(("abs", "rel", "burden"))}
    return {
        "estimable": True,
        "bootstrap_type": "paired_non_overlapping_block_bootstrap",
        "pairing": "identical block indices for labels and both alarm series",
        "alpha": float(alpha),
        "ci_type": f"one-sided {100 * (1 - alpha):.0f}% upper confidence bound",
        "n_blocks": int(n_blocks_eff),
        "n_reps_requested": int(n_reps),
        "n_reps_effective": int(valid),
        "fpr_method": fpr_m_point,
        "fpr_reference": fpr_r_point,
        "point": point,
        "upper": upper,
        "lower_descriptive": {**lower, "block_max": float(np.quantile(
            vals[:, 3] - vals[:, 4], alpha))},
    }


def _block_max_delta(alarm_m: np.ndarray, alarm_r: np.ndarray, normal: np.ndarray,
                     edges: np.ndarray) -> float:
    nc = _block_sums(normal, edges)
    m = _block_sums(alarm_m & normal, edges)
    r = _block_sums(alarm_r & normal, edges)
    with np.errstate(invalid="ignore", divide="ignore"):
        fpr_m = np.where(nc > 0, m / nc, np.nan)
        fpr_r = np.where(nc > 0, r / nc, np.nan)
    if np.all(np.isnan(fpr_m)):
        return float("nan")
    return float(np.nanmax(fpr_m) - np.nanmax(fpr_r))


# ------------------------------------------------------------------ decision
def evaluate_non_inferiority(labels: np.ndarray, alarm_method: np.ndarray,
                             alarm_reference: np.ndarray, margin: Optional[Dict[str, float]] = None,
                             n_blocks: int = DEFAULT_N_BLOCKS, n_reps: int = DEFAULT_N_REPS,
                             seed: int = DEFAULT_SEED, alpha: float = DEFAULT_ALPHA,
                             identifiability_ok: bool = True) -> Dict[str, object]:
    """Preregistered non-inferiority decision using one-sided upper bounds.

    Status precedence: ``margin=None`` -> BLOCKED; not identifiable -> NOT_IDENTIFIABLE;
    insufficient valid replicates -> NOT_IDENTIFIABLE; any configured metric U > margin -> FAIL;
    otherwise PASS.  Only configured metrics are tested; the caller may not switch to an easier
    metric after seeing results.
    """
    if margin is None:
        return {"status": "BLOCKED_PENDING_OWNER_DECISION", "non_inferior": None,
                "reason": "non-inferiority margin not frozen by the project owner",
                "margin": None}
    unknown = set(margin) - set(METRIC_KEYS)
    if unknown:
        raise ValueError(f"unknown non-inferiority metric keys: {sorted(unknown)}")
    if not identifiability_ok:
        return {"status": "NOT_IDENTIFIABLE", "non_inferior": None,
                "reason": "low-FPR operating point not identifiable",
                "margin": margin}
    boot = paired_block_bootstrap_fpr(labels, alarm_method, alarm_reference,
                                      n_blocks=n_blocks, n_reps=n_reps, seed=seed, alpha=alpha)
    if not boot.get("estimable", False):
        return {"status": "NOT_IDENTIFIABLE", "non_inferior": None,
                "reason": boot.get("reason", "bootstrap not estimable"),
                "margin": margin, "bootstrap": boot}
    checks = {}
    for key, bound in margin.items():
        upper = float(boot["upper"][key])
        checks[key] = {"upper": upper, "margin": float(bound),
                       "pass": bool(upper <= float(bound))}
    non_inferior = all(c["pass"] for c in checks.values())
    return {
        "status": "PASS" if non_inferior else "FAIL",
        "non_inferior": bool(non_inferior),
        "margin": margin,
        "checks": checks,
        "bootstrap": boot,
        "decision_basis": "one-sided 95% upper bound <= frozen margin for every configured metric",
    }


def classify_decision(ap_supported: bool, non_inferior: Optional[bool],
                      status: Optional[str] = None) -> Dict[str, str]:
    """AP + FPR joint decision matrix (A-E), including blocked/unidentifiable states."""
    if status in ("BLOCKED_PENDING_OWNER_DECISION", "NOT_IDENTIFIABLE") or non_inferior is None:
        return {"code": "E", "statement": ("FPR non-inferiority not adjudicable; overall decision "
                                           "must not be reported as PASS")}
    if not ap_supported and non_inferior is True:
        return {"code": "C", "statement": "FPR control improved only; H2 relational increment NOT supported"}
    if not ap_supported and non_inferior is False:
        return {"code": "D", "statement": "no AP improvement and FPR not non-inferior"}
    if ap_supported and non_inferior is True:
        return {"code": "A", "statement": "ranking gain within the frozen false-alarm constraint"}
    return {"code": "B", "statement": "ranking gain only; no practical detection claim (FPR cost)"}
