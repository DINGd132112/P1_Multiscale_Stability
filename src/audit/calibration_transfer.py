"""Calibration-transfer diagnostics (W1.7).

Pure, independently testable functions used to diagnose why a threshold calibrated on a
*historical normal* period does not deliver the requested false-positive rate on a later
test period.

Nothing here trains a model or touches test labels for any decision: labels are used only to
*measure* the realised false-positive rate, exactly as in the frozen evaluation protocol.
"""
from __future__ import annotations

from typing import Dict, Optional, Sequence

import numpy as np


# --------------------------------------------------------------------------- thresholds
def threshold_at_fpr(scores: np.ndarray, target_fpr: float, method: str = "linear") -> float:
    """Empirical ``1 - target_fpr`` quantile (the frozen P-CAL rule)."""
    s = np.asarray(scores, dtype=np.float64).reshape(-1)
    s = s[np.isfinite(s)]
    if s.size < 2:
        raise ValueError("need at least 2 finite calibration scores")
    if not (0.0 < target_fpr < 1.0):
        raise ValueError(f"target_fpr must be in (0,1), got {target_fpr}")
    return float(np.quantile(s, 1.0 - target_fpr, method=method))


def empirical_fpr(normal_scores: np.ndarray, threshold: float) -> Dict[str, float]:
    s = np.asarray(normal_scores, dtype=np.float64).reshape(-1)
    s = s[np.isfinite(s)]
    if s.size == 0:
        return {"fpr": float("nan"), "n_normal": 0, "n_alarms": 0}
    k = int((s >= threshold).sum())
    return {"fpr": float(k / s.size), "n_normal": int(s.size), "n_alarms": k}


def realized_fpr(labels: np.ndarray, scores: np.ndarray, threshold: float) -> Dict[str, float]:
    """FPR on the labelled test split's normal steps + overshoot versus the target."""
    y = np.asarray(labels).astype(bool)
    s = np.asarray(scores, dtype=np.float64)
    if y.shape != s.shape:
        raise ValueError("labels and scores must have equal length")
    normal = ~y
    n_normal = int(normal.sum())
    alarms = s >= threshold
    fp = int(np.logical_and(alarms, normal).sum())
    fpr = float(fp / n_normal) if n_normal else float("nan")
    return {
        "fpr": fpr,
        "n_normal": n_normal,
        "n_alarms_total": int(alarms.sum()),
        "fp_steps": fp,
        "tp_steps": int(np.logical_and(alarms, y).sum()),
    }


def fpr_overshoot(target_fpr: float, realized: float) -> float:
    """Multiplicative overshoot (realised / target), the quantity that fails in practice."""
    if target_fpr <= 0 or not np.isfinite(realized):
        return float("nan")
    return float(realized / target_fpr)


# --------------------------------------------------------------------------- serial dependence
def autocorrelation(x: np.ndarray, max_lag: int = 200) -> np.ndarray:
    """Unbiased-enough ACF via FFT (``acf[0] == 1``); returns lags 0..max_lag."""
    v = np.asarray(x, dtype=np.float64).reshape(-1)
    v = v[np.isfinite(v)]
    n = v.size
    if n < 3:
        return np.array([1.0])
    v = v - v.mean()
    fft = np.fft.rfft(v, n=2 * n)
    acov = np.fft.irfft(fft * np.conj(fft), n=2 * n)[:n]
    acov = acov / n
    if acov[0] <= 0:
        return np.array([1.0])
    acf = acov / acov[0]
    return acf[: min(max_lag + 1, n)]


def acf_cutoff(acf_values: np.ndarray, threshold: float = 1.0 / np.e) -> int:
    """First lag at which the ACF falls below ``threshold`` (1-based step count)."""
    a = np.asarray(acf_values, dtype=np.float64)
    for lag in range(1, a.size):
        if a[lag] < threshold:
            return int(lag)
    return int(a.size)


def effective_sample_size(x: np.ndarray, max_lag: int = 2000) -> Dict[str, float]:
    """ESS for a correlated series using the initial-positive-sequence estimator.

    ``ESS = n / (1 + 2 * sum_{k=1..K} rho_k)`` where the sum stops at the first non-positive
    autocorrelation (Geyer's initial positive sequence).  The estimator under-estimates for
    strongly non-stationary series; that is reported, not hidden.
    """
    v = np.asarray(x, dtype=np.float64).reshape(-1)
    v = v[np.isfinite(v)]
    n = v.size
    if n < 10:
        return {"n": float(n), "ess": float(n), "rho_sum": 0.0, "max_lag": 0.0}
    acf = autocorrelation(v, max_lag=min(max_lag, n - 2))
    rho_sum = 0.0
    k = 1
    while k < acf.size and acf[k] > 0:
        rho_sum += float(acf[k])
        k += 1
    denom = 1.0 + 2.0 * rho_sum
    ess = n / denom if denom > 0 else float(n)
    return {
        "n": float(n),
        "ess": float(ess),
        "ess_ratio": float(ess / n),
        "rho_sum": float(rho_sum),
        "max_lag": float(k - 1),
    }


def block_length_from_acf(x: np.ndarray, threshold: float = 1.0 / np.e,
                          clip: Sequence[int] = (10, 2000)) -> int:
    acf = autocorrelation(x, max_lag=int(clip[1]) + 1)
    lag = acf_cutoff(acf, threshold=threshold)
    return int(np.clip(max(lag, 1), clip[0], clip[1]))


def ess_batch_means(x: np.ndarray, n_batches: int = 20) -> Dict[str, float]:
    """Independent ESS estimator via batch means (does not use the ACF at all).

    ``n_eff = s^2 * k / Var(batch means)`` where ``k`` is the number of equal batches.
    For iid data this returns ~n; for a positive-correlated series it is < n.  Used as a
    cross-check of the initial-positive-sequence estimator.
    """
    v = np.asarray(x, dtype=np.float64).reshape(-1)
    v = v[np.isfinite(v)]
    n = v.size
    b = n // n_batches
    if n_batches < 2 or b < 5:
        return {"n": float(n), "ess": float("nan"), "ess_ratio": float("nan")}
    batches = v[: b * n_batches].reshape(n_batches, b)
    bm = batches.mean(axis=1)
    var_bm = float(bm.var(ddof=1))
    s2 = float(v.var(ddof=1))
    if var_bm <= 0 or s2 <= 0:
        return {"n": float(n), "ess": float(n), "ess_ratio": 1.0}
    ess = s2 * n_batches / var_bm
    ess = float(min(max(ess, 1.0), n))
    return {"n": float(n), "ess": ess, "ess_ratio": ess / n}


# --------------------------------------------------------------------------- block bootstrap
def _circular_blocks(n: int, block_length: int, rng: np.random.Generator) -> np.ndarray:
    """Indices of a circular block bootstrap resample of length ``n``."""
    n_blocks = int(np.ceil(n / block_length))
    starts = rng.integers(0, n, size=n_blocks)
    offsets = np.arange(block_length)
    idx = (starts[:, None] + offsets[None, :]) % n
    return idx.reshape(-1)[:n]


def block_bootstrap_quantile(scores: np.ndarray, target_fpr: float, n_reps: int = 1000,
                             block_length: Optional[int] = None,
                             seed: int = 20261209) -> Dict[str, float]:
    """Bootstrap distribution of the calibrated threshold, preserving serial dependence."""
    s = np.asarray(scores, dtype=np.float64).reshape(-1)
    s = s[np.isfinite(s)]
    n = s.size
    if n < 20:
        return {"n": float(n), "block_length": 0, "n_reps": 0}
    if block_length is None:
        block_length = block_length_from_acf(s)
    block_length = int(max(1, min(block_length, n)))
    rng = np.random.default_rng(seed)
    draws = np.empty(n_reps, dtype=np.float64)
    for i in range(n_reps):
        idx = _circular_blocks(n, block_length, rng)
        draws[i] = np.quantile(s[idx], 1.0 - target_fpr, method="linear")
    cent = threshold_at_fpr(s, target_fpr)
    return {
        "n": float(n),
        "block_length": float(block_length),
        "n_reps": int(n_reps),
        "threshold": cent,
        "ci_low": float(np.quantile(draws, 0.025)),
        "ci_high": float(np.quantile(draws, 0.975)),
        "std": float(draws.std()),
        "p05": float(np.quantile(draws, 0.05)),
        "p95": float(np.quantile(draws, 0.95)),
        "rel_std": float(draws.std() / cent) if cent != 0 else float("nan"),
    }


def quantile_from_blocks(scores: np.ndarray, target_fpr: float, n_blocks: int = 10) -> Dict[str, object]:
    """Threshold estimated independently on contiguous calibration blocks.

    A large spread means the calibration segment itself is non-stationary: the single tail
    quantile is an unstable summary of the normal distribution.
    """
    s = np.asarray(scores, dtype=np.float64).reshape(-1)
    s = s[np.isfinite(s)]
    n = s.size
    if n < n_blocks * 10:
        n_blocks = max(2, n // 10)
    edges = np.linspace(0, n, n_blocks + 1).astype(int)
    vals = []
    for a, b in zip(edges[:-1], edges[1:]):
        seg = s[a:b]
        if seg.size >= 5:
            vals.append(threshold_at_fpr(seg, target_fpr))
    vals = np.asarray(vals, dtype=np.float64)
    if vals.size == 0:
        return {"n_blocks": 0}
    return {
        "n_blocks": int(vals.size),
        "thresholds": vals.tolist(),
        "median": float(np.median(vals)),
        "min": float(vals.min()),
        "max": float(vals.max()),
        "relative_range": float((vals.max() - vals.min()) / abs(np.median(vals)))
        if np.median(vals) != 0 else float("nan"),
        "cv": float(vals.std() / abs(vals.mean())) if vals.mean() != 0 else float("nan"),
    }


# --------------------------------------------------------------------------- tail shape
def hill_tail_index(x: np.ndarray, tail_fraction: float = 0.05) -> Dict[str, float]:
    """Hill estimator of the upper-tail index ``gamma`` (Pareto tail ``alpha = 1/gamma``).

    Only interpretable for regularly-varying (heavy) tails. For a light tail such as a
    Gaussian or an exponential the estimator is strongly downward-biased and decreasing in
    the threshold, so a *small* value here is evidence against, not for, a Pareto tail.
    """
    v = np.asarray(x, dtype=np.float64).reshape(-1)
    v = v[np.isfinite(v)]
    v = v[v > 0]
    n = v.size
    if n < 50:
        return {"hill_index": float("nan"), "n_tail": 0}
    k = max(5, int(tail_fraction * n))
    k = min(k, n - 1)
    v = np.sort(v)
    if v[-k - 1] <= 0:
        return {"hill_index": float("nan"), "n_tail": 0}
    gamma = float(np.mean(np.log(v[-k:])) - np.log(v[-k - 1]))
    return {"hill_index": gamma, "n_tail": int(k),
            "tail_alpha": float(1.0 / gamma) if gamma > 0 else float("inf")}


def tail_concentration(normal_scores: np.ndarray, threshold: float,
                       rel_window: float = 0.05) -> Dict[str, float]:
    """Local density of normal scores at the threshold.

    A high density means a small threshold error produces a large FPR error:
    ``dFPR/dthreshold ~ -density``.
    """
    s = np.asarray(normal_scores, dtype=np.float64)
    s = s[np.isfinite(s)]
    if s.size < 100:
        return {"density": float("nan"), "sensitivity": float("nan")}
    lo = threshold * (1.0 - rel_window)
    hi = threshold * (1.0 + rel_window)
    if hi <= lo:
        return {"density": float("nan"), "sensitivity": float("nan")}
    frac = float(((s >= lo) & (s <= hi)).sum() / s.size)
    density = frac / (hi - lo)
    return {
        "window": [float(lo), float(hi)],
        "density": float(density),
        "sensitivity_dFPR_per_unit": float(density),
    }


# --------------------------------------------------------------------------- distribution shift
def ks_two_sample(a: np.ndarray, b: np.ndarray) -> Dict[str, float]:
    """Two-sample Kolmogorov-Smirnov statistic (no scipy dependency)."""
    x = np.sort(np.asarray(a, dtype=np.float64)[np.isfinite(a)])
    y = np.sort(np.asarray(b, dtype=np.float64)[np.isfinite(b)])
    if x.size == 0 or y.size == 0:
        return {"ks": float("nan"), "n_a": 0, "n_b": 0}
    grid = np.concatenate([x, y])
    cdf_x = np.searchsorted(x, grid, side="right") / x.size
    cdf_y = np.searchsorted(y, grid, side="right") / y.size
    return {
        "ks": float(np.max(np.abs(cdf_x - cdf_y))),
        "n_a": int(x.size),
        "n_b": int(y.size),
        "median_a": float(np.median(x)),
        "median_b": float(np.median(y)),
    }


def standardized_mean_shift(reference: np.ndarray, other: np.ndarray) -> Dict[str, float]:
    """Mean shift of ``other`` relative to ``reference`` in reference-sigma units."""
    r = np.asarray(reference, dtype=np.float64)
    o = np.asarray(other, dtype=np.float64)
    r = r[np.isfinite(r)]
    o = o[np.isfinite(o)]
    if r.size < 2 or o.size < 2:
        return {"shift_sigma": float("nan")}
    sd = r.std()
    sd = sd if sd > 0 else 1.0
    return {
        "ref_mean": float(r.mean()), "other_mean": float(o.mean()),
        "shift_sigma": float((o.mean() - r.mean()) / sd),
        "ref_std": float(r.std()), "other_std": float(o.std()),
    }


def quantile_shift(reference: np.ndarray, other: np.ndarray,
                   probs: Sequence[float] = (0.5, 0.9, 0.99, 0.999)) -> Dict[str, Dict[str, float]]:
    r = np.asarray(reference, dtype=np.float64)
    o = np.asarray(other, dtype=np.float64)
    r = r[np.isfinite(r)]
    o = o[np.isfinite(o)]
    out = {}
    if r.size < 10 or o.size < 10:
        return out
    for p in probs:
        qr = float(np.quantile(r, p))
        qo = float(np.quantile(o, p))
        out[f"q{p:g}"] = {
            "reference": qr, "other": qo,
            "abs_diff": qo - qr,
            "rel_diff": (qo - qr) / abs(qr) if qr != 0 else float("nan"),
        }
    return out


def threshold_quantile_position(reference_scores: np.ndarray, threshold: float) -> float:
    """Which quantile of the reference distribution the threshold sits at (1 - empirical FPR)."""
    s = np.asarray(reference_scores, dtype=np.float64)
    s = s[np.isfinite(s)]
    if s.size == 0:
        return float("nan")
    return float((s < threshold).mean())


# --------------------------------------------------------------------------- receiver-side transfer
def transfer_report(calib_scores: np.ndarray, test_scores: np.ndarray, y_test: np.ndarray,
                    target_fpr: float) -> Dict[str, object]:
    """Full transfer diagnosis at one target FPR for one (detector, dataset, seed).

    Labels are used **only** to isolate the test-normal steps for measurement; no threshold,
    score or model decision is derived from them.
    """
    y = np.asarray(y_test).astype(bool)
    calib = np.asarray(calib_scores, dtype=np.float64)
    test = np.asarray(test_scores, dtype=np.float64)
    test_normal = test[~y]

    thr = threshold_at_fpr(calib, target_fpr)
    cal_res = empirical_fpr(calib, thr)
    test_res = realized_fpr(y, test, thr)

    ess = effective_sample_size(calib)
    blk = block_length_from_acf(calib)
    boot = block_bootstrap_quantile(calib, target_fpr, block_length=blk)
    blocks = quantile_from_blocks(calib, target_fpr, n_blocks=10)

    ks = ks_two_sample(calib, test_normal)
    shift = standardized_mean_shift(calib, test_normal)
    qshift = quantile_shift(calib, test_normal)
    pos = threshold_quantile_position(test_normal, thr)
    concentration = tail_concentration(test_normal, thr)
    tail = hill_tail_index(test_normal)

    # threshold that *would* have delivered the target on the observed test-normal scores
    oracle_thr = threshold_at_fpr(test_normal, target_fpr)
    oracle_fpr = empirical_fpr(test_normal, oracle_thr)["fpr"]

    return {
        "target_fpr": float(target_fpr),
        "threshold": thr,
        "calibration_fpr": cal_res["fpr"],
        "test_fpr": test_res["fpr"],
        "fpr_overshoot": fpr_overshoot(target_fpr, test_res["fpr"]),
        "n_calibration": int(calib.size),
        "ess_calibration": ess,
        "block_length": blk,
        "bootstrap": boot,
        "calibration_block_stability": blocks,
        "test_normal_quantile_of_threshold": pos,
        "threshold_units_vs_testnormal_minus_oracle": float(thr - oracle_thr),
        "oracle_threshold": float(oracle_thr),
        "oracle_fpr": float(oracle_fpr),
        "ks_calib_vs_testnormal": ks,
        "mean_shift_sigma": shift,
        "quantile_shift": qshift,
        "tail_concentration": concentration,
        "hill_test_normal": tail,
    }


def explain_gap(rep: Dict[str, object]) -> Dict[str, float]:
    """Split the FPR gap into 'score distribution shift' and 'threshold estimation noise'.

    * shift component: how far the calibrated threshold sits below the quantile that would
      have delivered the target on the observed test-normal distribution, converted to FPR;
    * noise component: the bootstrap standard deviation of the calibrated threshold converted
      to FPR through the local density (first-order propagation).
    """
    target = float(rep["target_fpr"])
    realized = float(rep["test_fpr"])
    gap = realized - target
    shift_fpr = realized - float(rep["oracle_fpr"])
    density = float(rep["tail_concentration"].get("density", float("nan")))
    boot_std = float(rep["bootstrap"].get("std", float("nan")))
    noise_fpr = abs(density * boot_std) if np.isfinite(density) and np.isfinite(boot_std) else float("nan")
    return {
        "fpr_gap": float(gap),
        "shift_component_fpr": float(shift_fpr),
        "shift_fraction": float(shift_fpr / gap) if gap > 0 else float("nan"),
        "threshold_noise_fpr": float(noise_fpr),
        "noise_fraction": float(noise_fpr / gap) if gap > 0 else float("nan"),
        "unexplained_fpr": float(gap - shift_fpr - noise_fpr) if np.isfinite(noise_fpr) else float("nan"),
    }
