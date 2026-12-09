"""Multiscale false-alarm research utilities (PREREG-08 W5).

Exploratory protocol research: on **normal-only** score series it measures how the
point-level false-positive rate (FPR), the false-alarm *episode* rate (FAR) and their
uncertainty behave across physical time scales, and it audits three calibration arms
(fixed, rolling causal, regime-aware) without ever using Test labels.

Definitions
-----------
FPR             ``FP / (FP + TN)`` on sample points.
FAR(Delta)      independent false-alarm **episodes** per unit time; an episode is a maximal
                run of alarms, with runs separated by at most ``merge_gap`` steps merged
                (the frozen alarm-merging rule).  Consecutive alarm points are one episode,
                never several independent alarms.

Hard rules encoded here
-----------------------
* a physical time scale is only usable when the sampling interval is documented; otherwise
  the scale is ``NOT_IDENTIFIABLE`` (sample counts are never silently treated as time);
* every rolling/regime threshold uses strictly past scores (``t' < t``), with a frozen
  fallback while the window is not yet full; no future data and no anomaly absorption;
* regime-aware calibration requires real regime labels; without them it is
  ``NOT_IDENTIFIABLE`` and must not be fabricated;
* non-significance is never treated as evidence of non-inferiority.

The module is pure (numpy/scipy only, explicit inputs) so it is unit-testable and cannot
read the Test split by construction.
"""
from __future__ import annotations

import math
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np

#: candidate time scales from the PREREG-08 task book (seconds)
TIMESCALES_SECONDS: Dict[str, int] = {
    "T1_1min": 60,
    "T2_15min": 15 * 60,
    "T3_30min": 30 * 60,
    "T4_60min": 60 * 60,
    "T5_4h": 4 * 3600,
    "T6_12h": 12 * 3600,
    "T7_24h": 24 * 3600,
    "T8_48h": 48 * 3600,
    "T9_72h": 72 * 3600,
    "T10_1week": 7 * 24 * 3600,
    "T11_2weeks": 14 * 24 * 3600,
    "T12_1month": 30 * 24 * 3600,
    "T13_3months": 90 * 24 * 3600,
    "T14_6months": 180 * 24 * 3600,
}

ALARM_MERGE_GAP_STEPS = 5  # frozen event-evaluation merge gap


# --------------------------------------------------------------------- alarms / FPR
def alarm_episodes(flags: Sequence[bool], merge_gap: int = ALARM_MERGE_GAP_STEPS,
                   min_length: int = 1) -> List[Dict[str, int]]:
    """Maximal alarm runs, runs separated by <= ``merge_gap`` quiet steps merged."""
    a = np.asarray(flags, dtype=bool)
    if a.ndim != 1:
        raise ValueError("flags must be 1-D")
    if merge_gap < 0:
        raise ValueError("merge_gap must be >= 0")
    episodes: List[Dict[str, int]] = []
    n = int(a.size)
    i = 0
    while i < n:
        if not a[i]:
            i += 1
            continue
        start = i
        while i < n and a[i]:
            i += 1
        end = i - 1
        # merge a following run whose quiet gap is <= merge_gap
        while True:
            gap_end = end + 1
            quiet = 0
            while gap_end < n and not a[gap_end] and quiet <= merge_gap:
                quiet += 1
                gap_end += 1
            if quiet == 0 or quiet > merge_gap or gap_end >= n or not a[gap_end]:
                break
            run_end = gap_end
            while run_end < n and a[run_end]:
                run_end += 1
            end = run_end - 1
            i = run_end
        if end - start + 1 >= int(min_length):
            episodes.append({"start": int(start), "end": int(end),
                             "length": int(end - start + 1)})
    return episodes


def point_fpr(flags: Sequence[bool]) -> Optional[float]:
    a = np.asarray(flags, dtype=bool)
    if a.size == 0:
        return None
    return float(a.mean())


def block_fpr(flags: Sequence[bool], n_blocks: int = 10) -> Dict[str, object]:
    a = np.asarray(flags, dtype=bool)
    if a.size == 0:
        return {"n_blocks": 0, "fprs": [], "max": None, "min": None}
    edges = np.linspace(0, a.size, int(n_blocks) + 1).astype(int)
    fprs = [float(a[edges[i]:edges[i + 1]].mean())
            for i in range(int(n_blocks)) if edges[i + 1] > edges[i]]
    return {"n_blocks": len(fprs), "fprs": fprs,
            "max": max(fprs) if fprs else None, "min": min(fprs) if fprs else None}


def far_per_unit(episodes: Sequence[Dict[str, int]], n_steps: int,
                 sampling_seconds: Optional[float],
                 unit_seconds: float) -> Optional[float]:
    """False-alarm episodes per ``unit_seconds`` of physical time (None if unknown)."""
    if sampling_seconds is None or sampling_seconds <= 0:
        return None
    duration = float(n_steps) * float(sampling_seconds)
    if duration <= 0:
        return None
    return float(len(episodes)) * float(unit_seconds) / duration


def far_summary(episodes: Sequence[Dict[str, int]], n_steps: int,
                sampling_seconds: Optional[float]) -> Dict[str, object]:
    return {
        "n_episodes": len(episodes),
        "per_hour": far_per_unit(episodes, n_steps, sampling_seconds, 3600),
        "per_day": far_per_unit(episodes, n_steps, sampling_seconds, 24 * 3600),
        "per_week": far_per_unit(episodes, n_steps, sampling_seconds, 7 * 24 * 3600),
        "sampling_seconds": sampling_seconds,
        "normal_duration_seconds": (float(n_steps) * float(sampling_seconds)
                                    if sampling_seconds else None),
    }


def episode_stats(episodes: Sequence[Dict[str, int]], flags: Sequence[bool]) -> Dict[str, object]:
    a = np.asarray(flags, dtype=bool)
    lengths = [int(e["length"]) for e in episodes]
    n = int(a.size)
    in_episode = int(sum(lengths))
    return {
        "n_episodes": len(episodes),
        "durations": lengths,
        "mean_duration": float(np.mean(lengths)) if lengths else None,
        "max_duration": int(max(lengths)) if lengths else 0,
        "flagged_points": int(a.sum()),
        "flagged_points_inside_episodes": in_episode,
        "episode_coverage": (in_episode / float(a.sum())) if a.sum() else None,
        "flagged_fraction": float(a.mean()) if n else None,
        "clustering_index": (in_episode / float(len(lengths))) if lengths else None,
    }


# --------------------------------------------------------------------- uncertainty
def effective_sample_size(flags: Sequence[bool]) -> Optional[float]:
    """ESS for an autocorrelated binary series: n (1-rho)/(1+rho), lag-1 rho."""
    a = np.asarray(flags, dtype=np.float64)
    if a.size < 10:
        return None
    a = a - a.mean()
    denom = float(np.dot(a, a))
    if denom <= 0:
        return None
    rho = float(np.dot(a[:-1], a[1:]) / denom)
    rho = float(np.clip(rho, -0.999, 0.999))
    return float(a.size * (1.0 - rho) / (1.0 + rho))


def effective_tail_points(scores: Sequence[float], alpha: float) -> Dict[str, object]:
    s = np.asarray(scores, dtype=np.float64)
    s = s[np.isfinite(s)]
    if s.size == 0:
        return {"n": 0, "expected": None, "observed": None, "identifiable": False}
    threshold = float(np.quantile(s, 1.0 - alpha))
    observed = int(np.sum(s > threshold))
    expected = float(s.size * alpha)
    return {"n": int(s.size), "expected": expected, "observed": observed,
            "threshold": threshold, "identifiable": bool(expected >= 10)}


def fpr_upper_bound(k: int, n: int, confidence: float = 0.95) -> Optional[float]:
    """One-sided Clopper-Pearson upper bound for a binomial FPR."""
    if n <= 0 or k < 0 or k > n:
        return None
    try:
        from scipy.stats import beta
    except Exception:  # pragma: no cover
        return None
    if k == n:
        return 1.0
    return float(beta.ppf(confidence, k + 1, n - k))


def threshold_bootstrap_ci(scores: Sequence[float], alpha: float, n_boot: int = 5000,
                           seed: int = 2026,
                           block_len: int = 100) -> Dict[str, object]:
    """Block-bootstrap CI of the (1-alpha) threshold and the implied FPR upper bound."""
    s = np.asarray(scores, dtype=np.float64)
    s = s[np.isfinite(s)]
    if s.size < 10:
        return {"status": "NOT_IDENTIFIABLE", "reason": "fewer than 10 finite scores"}
    rng = np.random.default_rng(int(seed))
    n = s.size
    block_len = max(1, min(int(block_len), n))
    n_blocks = int(math.ceil(n / block_len))
    starts_max = max(1, n - block_len + 1)
    thresholds = np.empty(int(n_boot), dtype=np.float64)
    for b in range(int(n_boot)):
        starts = rng.integers(0, starts_max, size=n_blocks)
        sample = np.concatenate([s[st:st + block_len] for st in starts])[:n]
        thresholds[b] = np.quantile(sample, 1.0 - alpha)
    return {"status": "OK", "n_boot": int(n_boot), "block_len": int(block_len),
            "threshold": float(np.quantile(s, 1.0 - alpha)),
            "threshold_q025": float(np.quantile(thresholds, 0.025)),
            "threshold_q975": float(np.quantile(thresholds, 0.975))}


def threshold_drift(scores: Sequence[float], alpha: float = 0.01,
                    n_blocks: int = 10) -> Dict[str, object]:
    s = np.asarray(scores, dtype=np.float64)
    s = s[np.isfinite(s)]
    if s.size < int(n_blocks) * 2:
        return {"status": "NOT_IDENTIFIABLE"}
    edges = np.linspace(0, s.size, int(n_blocks) + 1).astype(int)
    thresholds = [float(np.quantile(s[edges[i]:edges[i + 1]], 1.0 - alpha))
                  for i in range(int(n_blocks)) if edges[i + 1] > edges[i]]
    if len(thresholds) < 2:
        return {"status": "NOT_IDENTIFIABLE"}
    x = np.arange(len(thresholds), dtype=np.float64)
    slope = float(np.polyfit(x, np.asarray(thresholds), 1)[0])
    return {"status": "OK", "thresholds": thresholds,
            "range": float(max(thresholds) - min(thresholds)),
            "relative_range": float((max(thresholds) - min(thresholds))
                                    / (abs(np.mean(thresholds)) + 1e-12)),
            "slope_per_block": slope}


# --------------------------------------------------------------------- time scales
def timescale_table(n_steps: int, sampling_seconds: Optional[float],
                    min_blocks: int = 4,
                    timescales: Optional[Dict[str, int]] = None) -> List[Dict[str, object]]:
    """Per-scale identifiability; physical scales are dropped when sampling is unknown."""
    timescales = timescales or TIMESCALES_SECONDS
    out = []
    duration = (float(n_steps) * float(sampling_seconds)
                if sampling_seconds is not None else None)
    for name, scale_s in timescales.items():
        entry: Dict[str, object] = {
            "timescale": name, "scale_seconds": int(scale_s),
            "status": "NOT_IDENTIFIABLE", "reason": None,
            "steps_per_scale": None, "n_blocks_available": None,
            "available_duration_seconds": duration,
        }
        if sampling_seconds is None or sampling_seconds <= 0:
            entry["reason"] = "documented sampling interval unavailable"
            out.append(entry)
            continue
        steps = float(scale_s) / float(sampling_seconds)
        entry["steps_per_scale"] = steps
        blocks = int(math.floor(n_steps / steps)) if steps > 0 else 0
        entry["n_blocks_available"] = blocks
        if steps < 1.0:
            entry["status"] = "NOT_IDENTIFIABLE"
            entry["reason"] = "time scale shorter than one sampling interval"
        elif blocks < int(min_blocks):
            entry["reason"] = f"only {blocks} independent blocks available (< {min_blocks})"
        else:
            entry["status"] = "IDENTIFIABLE"
        out.append(entry)
    return out


def multiscale_alarm_blocks(flags: Sequence[bool], steps: int) -> Dict[str, object]:
    """Aggregate point alarms to a physical block grid and count independent blocks.

    A block is alarm-positive when any point in it is flagged; consecutive alarm-positive
    blocks form one alarm episode **at that time scale**, so ``FAR(Delta)`` is genuinely a
    function of Delta (long scales merge nearby alarms, short scales separate them).
    """
    a = np.asarray(flags, dtype=bool)
    steps = max(1, int(steps))
    n = int(a.size)
    n_blocks = int(math.ceil(n / steps))
    block_flags = np.zeros(n_blocks, dtype=bool)
    for i in range(n_blocks):
        block_flags[i] = bool(a[i * steps:(i + 1) * steps].any())
    episodes = alarm_episodes(block_flags, merge_gap=0)
    return {"steps_per_block": steps, "n_blocks": n_blocks,
            "block_flags": block_flags, "n_alarm_blocks": int(block_flags.sum()),
            "n_episodes_at_scale": len(episodes),
            "episodes": episodes}


def select_timescale(table: Sequence[Dict[str, object]], n_steps: int,
                     alpha: float, observed_point_fpr: Optional[float] = None,
                     min_tail_points: float = 10.0, min_ess: float = 100.0,
                     min_steps_per_block: int = 10,
                     min_expected_alarms_per_block: float = 1.0) -> Dict[str, object]:
    """Research rule: smallest identifiable scale with a resolvable block-level FPR.

    A scale is only selectable when (i) it is identifiable, (ii) a block spans at least
    ``min_steps_per_block`` samples (so it is not a single point), (iii) there are at least
    10 blocks, (iv) the expected tail count is >= ``min_tail_points``, and (v) the expected
    number of alarms per block is >= 1, so the block FPR is not a degenerate 0/1 indicator.
    The rule never picks the scale with the lowest measured FPR.
    """
    candidate = None
    rejected = []
    for entry in table:
        if entry.get("status") != "IDENTIFIABLE":
            continue
        steps = float(entry.get("steps_per_scale") or 0)
        if steps < float(min_steps_per_block):
            rejected.append({"timescale": entry["timescale"],
                             "reason": f"block spans only {steps:g} samples"})
            continue
        blocks = int(n_steps // max(1.0, steps))
        if blocks < 10:
            rejected.append({"timescale": entry["timescale"],
                             "reason": f"only {blocks} blocks (<10)"})
            continue
        expected_tail = float(n_steps) * float(alpha)
        if expected_tail < float(min_tail_points):
            rejected.append({"timescale": entry["timescale"],
                             "reason": f"expected tail {expected_tail:.1f} < "
                                       f"{min_tail_points}"})
            continue
        if observed_point_fpr is not None:
            expected_alarms = steps * float(observed_point_fpr)
            if expected_alarms < float(min_expected_alarms_per_block):
                rejected.append({"timescale": entry["timescale"],
                                 "reason": f"expected alarms/block {expected_alarms:.2f} < "
                                           f"{min_expected_alarms_per_block}"})
                continue
        ess_floor = float(min(n_steps, blocks * steps))
        if ess_floor < float(min_ess):
            rejected.append({"timescale": entry["timescale"],
                             "reason": f"ESS floor {ess_floor:.0f} < {min_ess}"})
            continue
        candidate = entry
        break
    if candidate is None:
        return {"status": "NOT_IDENTIFIABLE",
                "reason": "no scale satisfies block resolution / tail / ESS identifiability",
                "alpha": alpha, "rejected": rejected}
    steps = float(candidate["steps_per_scale"])
    return {"status": "SELECTED", "timescale": candidate["timescale"],
            "scale_seconds": candidate["scale_seconds"],
            "steps_per_scale": steps,
            "n_blocks": int(n_steps // max(1.0, steps)),
            "expected_tail": float(n_steps) * float(alpha),
            "expected_alarms_per_block": (steps * float(observed_point_fpr)
                                          if observed_point_fpr is not None else None),
            "alpha": alpha,
            "selection_rule": "smallest identifiable scale whose block spans >= "
                              f"{min_steps_per_block} samples, has >=10 blocks, expected "
                              f"tail >= {min_tail_points} and expected alarms/block >= "
                              f"{min_expected_alarms_per_block}; never the lowest observed FPR",
            "rejected": rejected}


# --------------------------------------------------------------------- threshold arms
def fixed_threshold(calibration_scores: Sequence[float], alpha: float) -> Optional[float]:
    s = np.asarray(calibration_scores, dtype=np.float64)
    s = s[np.isfinite(s)]
    if s.size == 0:
        return None
    return float(np.quantile(s, 1.0 - alpha))


def causal_rolling_threshold(scores: Sequence[float], alpha: float, window: int,
                             min_history: Optional[int] = None,
                             fallback: Optional[float] = None) -> np.ndarray:
    """Threshold at ``t`` uses only scores strictly before ``t`` (offline replay, causal).

    While fewer than ``min_history`` past scores exist (default ``window``), the frozen
    ``fallback`` threshold is used.  No future value, and no score at ``t`` itself, ever
    enters the threshold for ``t``.
    """
    s = np.asarray(scores, dtype=np.float64)
    n = int(s.size)
    if window < 1:
        raise ValueError("window must be >= 1")
    min_history = int(min_history if min_history is not None else window)
    out = np.full(n, np.nan, dtype=np.float64)
    for t in range(n):
        lo = max(0, t - int(window))
        hist = s[lo:t]
        hist = hist[np.isfinite(hist)]
        if hist.size >= min_history:
            out[t] = float(np.quantile(hist, 1.0 - alpha))
        elif fallback is not None:
            out[t] = float(fallback)
        else:
            out[t] = float("nan")
    return out


def rolling_alarm_flags(scores: Sequence[float], thresholds: Sequence[float]) -> np.ndarray:
    s = np.asarray(scores, dtype=np.float64)
    th = np.asarray(thresholds, dtype=np.float64)
    if s.shape != th.shape:
        raise ValueError("scores and thresholds must have the same length")
    flags = np.zeros(s.size, dtype=bool)
    valid = np.isfinite(th) & np.isfinite(s)
    flags[valid] = s[valid] > th[valid]
    return flags


def regime_aware_status(regime_labels_available: bool) -> Dict[str, object]:
    if not regime_labels_available:
        return {"status": "NOT_IDENTIFIABLE",
                "reason": "no reliable operating-regime labels exist in the frozen data; a "
                          "regime classification must not be fabricated"}
    return {"status": "AVAILABLE",
            "note": "regime-aware calibration may only use historical normal regimes that "
                    "are already confirmed normal, with strictly causal updates"}
