"""Frozen statistical machinery for Paper 1 hypothesis testing.

Implements exactly the preregistered plan:

* **paired block bootstrap** (5000 reps, per-dataset frozen block length) of the difference in the
  primary metric (AUPRC-AP) between two score series evaluated on the same labels;
* percentile 95% CI, explicitly labelled *unadjusted*;
* bootstrap p-value against a centred null;
* **Holm** correction within a comparison family over the five datasets;
* **Cliff's delta** over seed-level paired differences;
* **win/tie/loss** counts.

The module is label-aware only in evaluation functions; it never selects a method, threshold or
feature.  For large test splits the 5000-rep loop is expensive by design (exact protocol); the
formal experiment driver may parallelise it, but must not change the number of reps.
"""
from __future__ import annotations

from typing import Dict, List, Optional, Sequence

import numpy as np

from src.evaluation.pointwise import auprc_ap


def win_tie_loss(diffs: Sequence[float], tol: float = 1e-12) -> Dict[str, int]:
    d = np.asarray(diffs, dtype=np.float64)
    wins = int(np.sum(d > tol))
    losses = int(np.sum(d < -tol))
    ties = int(d.size - wins - losses)
    return {"win": wins, "tie": ties, "loss": losses}


def cliffs_delta_one_sample(diffs: Sequence[float], tol: float = 1e-12) -> float:
    """Cliff's delta of paired differences against zero: (n_pos - n_neg) / n."""
    d = np.asarray(diffs, dtype=np.float64)
    if d.size == 0:
        return float("nan")
    pos = np.sum(d > tol)
    neg = np.sum(d < -tol)
    return float((pos - neg) / d.size)


def cliffs_delta(x: Sequence[float], y: Sequence[float]) -> Dict[str, object]:
    """Cliff's delta between two independent samples, plus the conventional magnitude label."""
    a = np.asarray(x, dtype=np.float64)
    b = np.asarray(y, dtype=np.float64)
    if a.size == 0 or b.size == 0:
        return {"delta": float("nan"), "magnitude": "undefined", "n_a": int(a.size), "n_b": int(b.size)}
    # P(a > b) - P(a < b), computed with broadcasting for small samples
    gt = (a[:, None] > b[None, :]).mean()
    lt = (a[:, None] < b[None, :]).mean()
    delta = float(gt - lt)
    mag = ("negligible" if abs(delta) < 0.147 else "small" if abs(delta) < 0.33
           else "medium" if abs(delta) < 0.474 else "large")
    return {"delta": delta, "magnitude": mag, "n_a": int(a.size), "n_b": int(b.size)}


def holm(p_values: Dict[str, float]) -> Dict[str, float]:
    """Holm step-down adjustment; returns adjusted p-values keyed like the input."""
    items = sorted(p_values.items(), key=lambda kv: kv[1])
    m = len(items)
    adjusted: Dict[str, float] = {}
    running_max = 0.0
    for rank, (key, p) in enumerate(items):
        adj = min(1.0, (m - rank) * float(p))
        running_max = max(running_max, adj)
        adjusted[key] = running_max
    return adjusted


def _block_indices(n: int, block_len: int) -> np.ndarray:
    """Contiguous block index array ``(n_blocks, block_len)`` (last block truncated in length)."""
    if block_len < 1:
        raise ValueError("block_len must be >= 1")
    n_blocks = int(np.ceil(n / block_len))
    return np.array_split(np.arange(n), n_blocks)


def bootstrap_contract() -> Dict[str, object]:
    """Exact identity of the bootstrap implemented here (revision v1.2, N1).

    Type: **paired non-overlapping block bootstrap**.  Blocks are contiguous, non-overlapping
    partitions of the test series (last block may be shorter); blocks are drawn with replacement;
    the *same* block indices are applied to labels, score series A and score series B; a
    resampled sample with only one label class is invalid and discarded; ``n_reps`` is the number
    of target draws and the number of effective (valid) draws is reported separately.
    """
    return {
        "bootstrap_type": "paired_non_overlapping_block_bootstrap",
        "block_construction": "contiguous non-overlapping blocks; last block may be shorter",
        "resampling": "blocks drawn with replacement",
        "pairing": "identical block indices for labels and both score series",
        "invalid_sample_policy": "discarded when the resampled labels contain one class only",
        "n_reps_semantics": "target draws; effective draws reported separately",
        "ci": "95% percentile, unadjusted",
        "not_supported": ["moving block bootstrap", "independent (unpaired) resampling",
                          "precision or delay confidence intervals from event bootstrap"],
    }


def paired_block_bootstrap_delta(labels: np.ndarray, scores_a: np.ndarray, scores_b: np.ndarray,
                                 block_len: int, n_reps: int = 5000, seed: int = 2026,
                                 metric_fn=auprc_ap) -> Dict[str, object]:
    """Paired block bootstrap of ``metric(b) - metric(a)`` on identical labels.

    Returns the point estimate, unadjusted percentile CI, bootstrap p-value (centred null),
    number of blocks, target draws and effective draws (see :func:`bootstrap_contract`).
    """
    y = np.asarray(labels).astype(np.int8)
    a = np.asarray(scores_a, dtype=np.float64)
    b = np.asarray(scores_b, dtype=np.float64)
    if y.shape != a.shape or y.shape != b.shape:
        raise ValueError("labels and both score series must have identical shape")
    if y.ndim != 1:
        raise ValueError("arrays must be 1-D")
    point = float(metric_fn(y, b) - metric_fn(y, a))
    blocks = _block_indices(y.size, block_len)
    rng = np.random.default_rng(seed)
    deltas = np.empty(int(n_reps), dtype=np.float64)
    for r in range(int(n_reps)):
        choice = rng.integers(0, len(blocks), len(blocks))
        idx = np.concatenate([blocks[c] for c in choice])
        yy = y[idx]
        if yy.sum() == 0 or yy.sum() == yy.size:
            deltas[r] = np.nan
            continue
        deltas[r] = float(metric_fn(yy, b[idx]) - metric_fn(yy, a[idx]))
    vals = deltas[np.isfinite(deltas)]
    n_invalid = int(np.sum(~np.isfinite(deltas)))
    if vals.size == 0:
        return {"point": point, "ci_low": float("nan"), "ci_high": float("nan"),
                "p_value": float("nan"), "n_blocks": len(blocks), "n_reps": int(n_reps),
                "n_effective_reps": 0, "n_invalid_reps": n_invalid,
                "bootstrap_type": "paired_non_overlapping_block_bootstrap",
                "estimable": False}
    centred = vals - vals.mean()
    p_value = float((1 + np.sum(np.abs(centred) >= abs(point))) / (1 + vals.size))
    return {
        "point": point,
        "ci_low": float(np.quantile(vals, 0.025)),
        "ci_high": float(np.quantile(vals, 0.975)),
        "p_value": p_value,
        "p_value_null": "centred bootstrap null",
        "ci_label": "unadjusted",
        "n_blocks": len(blocks),
        "n_reps": int(n_reps),
        "n_effective_reps": int(vals.size),
        "n_invalid_reps": n_invalid,
        "bootstrap_type": "paired_non_overlapping_block_bootstrap",
        "estimable": True,
    }


def paired_seed_bootstrap_mean(diffs: Sequence[float], n_reps: int = 5000,
                               seed: int = 2026) -> Dict[str, float]:
    """Bootstrap CI/p-value for the mean of paired seed-level differences."""
    d = np.asarray(diffs, dtype=np.float64)
    d = d[np.isfinite(d)]
    if d.size == 0:
        return {"point": float("nan"), "ci_low": float("nan"), "ci_high": float("nan"),
                "p_value": float("nan")}
    rng = np.random.default_rng(seed)
    vals = d[rng.integers(0, d.size, (int(n_reps), d.size))].mean(axis=1)
    point = float(d.mean())
    centred = vals - vals.mean()
    p = float((1 + np.sum(np.abs(centred) >= abs(point))) / (1 + vals.size))
    return {"point": point, "ci_low": float(np.quantile(vals, 0.025)),
            "ci_high": float(np.quantile(vals, 0.975)), "p_value": p,
            "n_pairs": int(d.size), "ci_label": "unadjusted"}


def family_holm_summary(per_dataset: Dict[str, Dict[str, object]]) -> Dict[str, object]:
    pvals = {k: float(v.get("p_value", 1.0)) for k, v in per_dataset.items()
             if v.get("estimable", True) and np.isfinite(float(v.get("p_value", np.nan)))}
    adjusted = holm(pvals) if pvals else {}
    supported = [k for k, p in adjusted.items()
                 if p < 0.05 and float(per_dataset[k].get("point", 0.0)) > 0]
    return {"adjusted_p": adjusted, "n_supported_datasets": len(supported),
            "supported_datasets": sorted(supported),
            "threshold": "Holm-adjusted p < 0.05 and point delta > 0"}


# ------------------------------------------------------------------ D/E seed aggregation (v1.3)
SEED_AGGREGATION_ORDER = "per_seed_delta_then_mean"


def aggregate_seed_ap_deltas(ap_reference: float,
                             ap_seeds: Sequence[float]) -> Dict[str, object]:
    """Frozen D/E aggregation: compute AP difference per seed first, then average.

    ``Delta_s = AP(reference) - AP(D_s)``; ``Delta = mean_s(Delta_s)``.  Averaging the raw score
    series first and computing one AP is explicitly forbidden (AP is non-linear).
    """
    ref = float(ap_reference)
    seeds = [float(a) for a in ap_seeds]
    if not seeds:
        raise ValueError("at least one seed AP is required")
    deltas = [ref - a for a in seeds]
    return {
        "aggregation_order": SEED_AGGREGATION_ORDER,
        "ap_reference": ref,
        "ap_seeds": seeds,
        "per_seed_deltas": deltas,
        "mean_delta": float(np.mean(deltas)),
        "seed_stability_range": float(max(deltas) - min(deltas)),
        "n_seeds": len(seeds),
        "n_statistical_units": 1,
        "note": ("seeds quantify random-control stability only; they are not independent "
                 "statistical samples and do not increase n"),
    }


def paired_block_bootstrap_seed_aggregated_delta(labels: np.ndarray, scores_reference: np.ndarray,
                                                 scores_seeds: Sequence[np.ndarray],
                                                 block_len: int, n_reps: int = 5000,
                                                 seed: int = 2026,
                                                 metric_fn=auprc_ap) -> Dict[str, object]:
    """Paired block bootstrap of the seed-averaged AP difference.

    Every replicate draws one set of paired block indices and applies it to the labels, the
    reference score series and **all** seed score series; the per-seed AP differences are computed
    on the replicate and then averaged (never average scores and compute one AP).
    """
    y = np.asarray(labels).astype(np.int8)
    ref = np.asarray(scores_reference, dtype=np.float64)
    seed_scores = [np.asarray(s, dtype=np.float64) for s in scores_seeds]
    if ref.shape != y.shape or y.ndim != 1:
        raise ValueError("labels and reference scores must be 1-D with identical shape")
    if not seed_scores:
        raise ValueError("at least one seed score series is required")
    for s in seed_scores:
        if s.shape != y.shape:
            raise ValueError("all seed score series must have the same shape as labels")
    ap_ref = float(metric_fn(y, ref))
    ap_seeds = [float(metric_fn(y, s)) for s in seed_scores]
    point = aggregate_seed_ap_deltas(ap_ref, ap_seeds)

    blocks = _block_indices(y.size, block_len)
    rng = np.random.default_rng(seed)
    vals = np.empty(int(n_reps), dtype=np.float64)
    valid = 0
    for _r in range(int(n_reps)):
        choice = rng.integers(0, len(blocks), len(blocks))
        idx = np.concatenate([blocks[c] for c in choice])
        yy = y[idx]
        if yy.sum() == 0 or yy.sum() == yy.size:
            continue
        ap_ref_b = float(metric_fn(yy, ref[idx]))
        deltas = [ap_ref_b - float(metric_fn(yy, s[idx])) for s in seed_scores]
        vals[valid] = float(np.mean(deltas))
        valid += 1
    if valid == 0:
        return {**point, "estimable": False, "n_reps_requested": int(n_reps),
                "n_reps_effective": 0, "n_reps_failed": int(n_reps)}
    v = vals[:valid]
    return {
        **point,
        "estimable": True,
        "bootstrap_type": "paired_non_overlapping_block_bootstrap",
        "pairing": "identical block indices for labels, reference and all seed series",
        "ci_label": "unadjusted",
        "ci_low": float(np.quantile(v, 0.025)),
        "ci_high": float(np.quantile(v, 0.975)),
        "bootstrap_mean": float(v.mean()),
        "bootstrap_median": float(np.median(v)),
        "n_reps_requested": int(n_reps),
        "n_reps_effective": int(valid),
        "n_reps_failed": int(n_reps) - int(valid),
        "n_statistical_units": 1,
    }


# ------------------------------------------------------------------ D/E exact seed set (v1.3)
REQUIRED_SEEDS = (42, 43, 44, 45, 46)


class IncompleteSeedSetError(ValueError):
    """Raised when the D/E control does not contain exactly the five preregistered seeds."""


def validate_seed_set(seeds) -> list:
    """Validate an exact {42,43,44,45,46} seed set (no missing, duplicate or extra seed)."""
    values = list(seeds)
    try:
        ints = [int(s) for s in values]
    except (TypeError, ValueError) as exc:
        raise IncompleteSeedSetError(f"seeds must be integers: {values!r}") from exc
    if len(ints) != len(set(ints)):
        raise IncompleteSeedSetError(f"duplicate seeds: {ints!r}")
    if set(ints) != set(REQUIRED_SEEDS):
        missing = sorted(set(REQUIRED_SEEDS) - set(ints))
        extra = sorted(set(ints) - set(REQUIRED_SEEDS))
        raise IncompleteSeedSetError(
            f"INCOMPLETE_SEED_SET: required {list(REQUIRED_SEEDS)}, missing={missing}, "
            f"extra={extra}")
    return list(REQUIRED_SEEDS)


def aggregate_seed_ap_deltas_by_seed(ap_reference: float,
                                     ap_by_seed: Dict[int, float]) -> Dict[str, object]:
    """FORMAL D/E aggregation: exact five-seed mapping, per-seed delta then mean."""
    if not isinstance(ap_by_seed, dict):
        raise IncompleteSeedSetError("ap_by_seed must be a mapping seed -> AP")
    order = validate_seed_set(list(ap_by_seed.keys()))
    out = aggregate_seed_ap_deltas(ap_reference, [ap_by_seed[s] for s in order])
    out["seeds"] = order
    out["seed_set_validated"] = True
    return out


def paired_block_bootstrap_seed_aggregated_delta_by_seed(
        labels: np.ndarray, scores_reference: np.ndarray,
        scores_by_seed: Dict[int, np.ndarray], block_len: int, n_reps: int = 5000,
        seed: int = 2026, metric_fn=auprc_ap) -> Dict[str, object]:
    """FORMAL D/E bootstrap: exact five-seed mapping; same paired block indices for all."""
    if not isinstance(scores_by_seed, dict):
        raise IncompleteSeedSetError("scores_by_seed must be a mapping seed -> score array")
    order = validate_seed_set(list(scores_by_seed.keys()))
    out = paired_block_bootstrap_seed_aggregated_delta(
        labels, scores_reference, [scores_by_seed[s] for s in order],
        block_len=block_len, n_reps=n_reps, seed=seed, metric_fn=metric_fn)
    out["seeds"] = order
    out["seed_set_validated"] = True
    return out


# ------------------------------------------------------------------ effect size (v1.3)
def paired_effect_summary(dataset_diffs: Dict[str, float],
                          tie_tolerance: float = 1e-12) -> Dict[str, object]:
    """Effect-size summary at the **dataset** level.

    Cliff's delta is only defined for genuinely independent paired observations on both sides.
    For the deterministic H2 comparison there is one paired delta per dataset, so a per-dataset
    Cliff's delta would collapse to {-1, 0, +1} and is reported as ``NOT_ESTIMABLE``.  Bootstrap
    replicates are not independent observations and are never used as Cliff's delta samples.
    """
    keys = sorted(dataset_diffs)
    diffs = [float(dataset_diffs[k]) for k in keys]
    if not diffs:
        return {"status": "NOT_ESTIMABLE", "reason": "no dataset differences"}
    wins = sum(1 for d in diffs if d > tie_tolerance)
    losses = sum(1 for d in diffs if d < -tie_tolerance)
    ties = len(diffs) - wins - losses
    positive = sum(1 for d in diffs if d > 0)
    return {
        "cliffs_delta": None,
        "cliffs_delta_status": "NOT_ESTIMABLE",
        "cliffs_delta_reason": ("one paired difference per dataset; bootstrap replicates and seeds "
                                "are not independent observations"),
        "per_dataset_delta_ap": dict(zip(keys, diffs)),
        "median_delta_ap": float(np.median(diffs)),
        "min_delta_ap": float(np.min(diffs)),
        "max_delta_ap": float(np.max(diffs)),
        "win_tie_loss": {"win": wins, "tie": ties, "loss": losses},
        "n_datasets": len(diffs),
        "direction_consistency": {"positive": positive, "total": len(diffs),
                                  "fraction_positive": positive / len(diffs)},
        "tie_tolerance": float(tie_tolerance),
        "note": ("primary effect evidence is the paired block-bootstrap CI per dataset plus "
                 "direction consistency across datasets; Cliff's delta is not used"),
    }
