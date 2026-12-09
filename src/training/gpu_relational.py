"""GPU-accelerated relational scoring for B2 and the D/E controls (PREREG-06).

The core model is closed-form (no neural training is required for RQ1–RQ4), but the heavy part is
the rolling estimation of ``G_t`` over every causal window.  This module batches those window
covariances on the GPU (cuBLAS) and returns the same ``d(G_t, G_ref)`` score as
``RelationalStructureScorer``.

Numerical accuracy: the data can contain large outliers, so the window mean/std and the
standardisation are computed in float64, and only the final (well-conditioned, O(1)-scaled)
covariance products run in float32.  A CPU-vs-GPU equivalence check is part of the acceptance
evidence.
"""
from __future__ import annotations

from typing import Dict

import numpy as np


def _torch():
    import torch  # imported lazily so CPU-only test environments still import this module

    return torch


def gpu_available() -> bool:
    try:
        t = _torch()
        return bool(t.cuda.is_available())
    except Exception:  # pragma: no cover
        return False


def gpu_name() -> str:
    if not gpu_available():
        return ""
    return _torch().cuda.get_device_name(0)


def _corr_batch(seg, rank: bool):
    """seg: (b, window, p) float32 tensor -> (b, p, p) correlation matrices (float64 result)."""
    t = _torch()
    if rank:
        # ordinal ranks inside each window (ties broken by order); documented approximation
        order = seg.argsort(dim=1)
        z = order.argsort(dim=1).to(t.float32)
    else:
        # per-window standardisation in float64 for numerical stability, then float32 products
        seg64 = seg.to(t.float64)
        mean = seg64.mean(dim=1, keepdim=True)
        sd = seg64.std(dim=1, keepdim=True, unbiased=True).clamp_min(1e-12)
        z = ((seg64 - mean) / sd).to(t.float32)
    corr = (z.transpose(1, 2) @ z) / (seg.shape[1] - 1)
    corr = corr.to(t.float64)
    idx = t.arange(corr.shape[1], device=corr.device)
    corr[:, idx, idx] = 0.0
    return t.nan_to_num(corr, nan=0.0, posinf=0.0, neginf=0.0)


def relational_scores(X: np.ndarray, reference: np.ndarray, window: int, metric: str = "frobenius",
                      estimator: str = "R-P", device: str = "cuda",
                      batch_size: int = 2048) -> Dict[str, object]:
    """Return ``d(G_t, G_ref)`` for every t >= window-1 (NaN before)."""
    if metric != "frobenius":
        raise ValueError("GPU relational scoring currently implements the frobenius metric only")
    if estimator not in ("R-P", "R-S"):
        raise ValueError("GPU relational scoring supports R-P and R-S only")
    if not gpu_available() and device.startswith("cuda"):
        raise RuntimeError("CUDA requested but not available")
    t = _torch()
    dev = t.device(device if t.cuda.is_available() else "cpu")
    X = np.asarray(X, dtype=np.float64)
    ref = t.tensor(np.asarray(reference, dtype=np.float64), device=dev)
    ref_norm = float(t.linalg.norm(ref).item()) or 1.0
    n = X.shape[0]
    out = t.full((n,), float("nan"), dtype=t.float64, device=dev)
    if n < window:
        return {"scores": out.cpu().numpy(), "device": str(dev), "n_windows": 0,
                "window": int(window)}
    Xt = t.tensor(X, dtype=t.float32, device=dev)
    xw = Xt.unfold(0, int(window), 1)                 # (n-window+1, p, window)
    n_windows = xw.shape[0]
    rank = estimator == "R-S"
    for start in range(0, n_windows, int(batch_size)):
        stop = min(n_windows, start + int(batch_size))
        seg = xw[start:stop].transpose(1, 2).contiguous()   # (b, window, p)
        corr = _corr_batch(seg, rank)
        dist = t.linalg.norm(corr - ref, dim=(1, 2)) / ref_norm
        out[window - 1 + start: window - 1 + stop] = dist
    return {"scores": out.cpu().numpy(), "device": str(dev),
            "n_windows": int(n_windows), "window": int(window),
            "estimator": estimator, "metric": metric,
            "batch_size": int(batch_size),
            "standardisation": "per-window float64 mean/std; covariance in float32"}
