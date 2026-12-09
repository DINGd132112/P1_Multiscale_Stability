"""Negative controls for Paper 1 relationship experiments (D and E groups).

Each control is deterministic given a seed and returns the transformed data/reference plus a
metadata block describing **what is preserved and what is destroyed**.  The preregistration
requires this description, because a naive i.i.d. shuffle does *not* preserve marginal and
temporal structure.

Controls
--------
* ``fixed_margin_break_relation`` (D4) — each variable independently circularly shifted: marginal
  values and within-variable autocorrelation preserved, cross-variable time alignment destroyed.
* ``column_shuffle_within_blocks`` (D1) — per-variable row shuffling inside blocks: marginals
  preserved, both within-block temporal order and cross-variable alignment destroyed.
* ``wrong_edge_reference`` (D2) — use another dataset's reference structure.
* ``random_reference`` (E) — Erdos-Renyi graph with the same number of edges as the reference,
  weights sampled from the reference's non-zero weights (capacity/edge-count matched).
* ``rewired_reference`` (D5) — keep every edge count and weight magnitude, destroy placement.
* ``time_shift_variable`` (D3) — shift a single variable by a fixed number of steps.
"""
from __future__ import annotations

from typing import Dict, Optional, Tuple

import numpy as np


def _rng(seed: Optional[int]) -> np.random.Generator:
    return np.random.default_rng(seed)


def fixed_margin_break_relation(X: np.ndarray, min_shift: int, seed: Optional[int] = 2028
                                ) -> Tuple[np.ndarray, Dict[str, object]]:
    X = np.asarray(X, dtype=np.float64)
    if X.ndim != 2:
        raise ValueError("X must be 2-D")
    n, p = X.shape
    if min_shift < 1 or min_shift >= n // 2:
        raise ValueError("min_shift must be in [1, n//2)")
    rng = _rng(seed)
    out = np.empty_like(X)
    shifts = []
    for j in range(p):
        shift = int(rng.integers(min_shift, n - min_shift + 1))
        out[:, j] = np.roll(X[:, j], shift)
        shifts.append(shift)
    meta = {
        "control": "fixed_margin_break_relation",
        "preserved": ["per-variable marginal distribution", "per-variable autocorrelation",
                      "input dimension", "number of samples"],
        "destroyed": ["cross-variable contemporaneous alignment", "cross-variable lag alignment"],
        "shifts": shifts, "seed": seed,
        "note": "wrap-around circular shift; no padding or truncation",
    }
    return out, meta


def column_shuffle_within_blocks(X: np.ndarray, block_len: int, seed: Optional[int] = 2029
                                 ) -> Tuple[np.ndarray, Dict[str, object]]:
    X = np.asarray(X, dtype=np.float64)
    if X.ndim != 2:
        raise ValueError("X must be 2-D")
    if block_len < 2:
        raise ValueError("block_len must be >= 2")
    rng = _rng(seed)
    n, p = X.shape
    out = X.copy()
    for start in range(0, n - block_len + 1, block_len):
        stop = start + block_len
        for j in range(p):
            out[start:stop, j] = X[start:stop, j][rng.permutation(block_len)]
    meta = {
        "control": "column_shuffle_within_blocks",
        "preserved": ["per-variable marginal distribution (approx.)", "block boundaries"],
        "destroyed": ["within-block temporal order", "cross-variable alignment"],
        "block_len": block_len, "seed": seed,
        "note": "shuffling rows destroys autocorrelation within blocks; use circular shift when "
                "autocorrelation must be preserved",
    }
    return out, meta


def wrong_edge_reference(reference: np.ndarray, other_reference: np.ndarray) -> Tuple[np.ndarray, Dict[str, object]]:
    ref = np.asarray(reference, dtype=np.float64)
    other = np.asarray(other_reference, dtype=np.float64)
    if ref.shape != other.shape:
        raise ValueError("reference shapes must match")
    meta = {"control": "wrong_edge_reference",
            "preserved": ["edge count", "weight magnitude distribution"],
            "destroyed": ["dataset-specific relationship structure"],
            "note": "reference replaced by another dataset's reference"}
    return other.copy(), meta


def random_reference(reference: np.ndarray, seed: Optional[int] = 2030
                     ) -> Tuple[np.ndarray, Dict[str, object]]:
    ref = np.asarray(reference, dtype=np.float64)
    if ref.ndim != 2 or ref.shape[0] != ref.shape[1]:
        raise ValueError("reference must be square")
    p = ref.shape[0]
    rng = _rng(seed)
    iu = np.triu_indices(p, k=1)
    weights = ref[iu]
    n_edges = int(np.count_nonzero(np.abs(weights) > 0))
    out = np.zeros_like(ref)
    if n_edges == 0:
        return out, {"control": "random_reference", "n_edges": 0, "seed": seed}
    chosen = rng.choice(len(weights), size=n_edges, replace=False)
    sampled = rng.choice(np.abs(weights[np.abs(weights) > 0]), size=n_edges, replace=True)
    signs = rng.choice([-1.0, 1.0], size=n_edges)
    out[iu[0][chosen], iu[1][chosen]] = sampled * signs
    out = out + out.T
    meta = {"control": "random_reference", "n_edges": n_edges, "p": p, "seed": seed,
            "preserved": ["edge count", "weight magnitude distribution", "input dimension"],
            "destroyed": ["which variables are related", "relationship topology"]}
    return out, meta


def rewired_reference(reference: np.ndarray, seed: Optional[int] = 2031
                      ) -> Tuple[np.ndarray, Dict[str, object]]:
    ref = np.asarray(reference, dtype=np.float64)
    if ref.ndim != 2 or ref.shape[0] != ref.shape[1]:
        raise ValueError("reference must be square")
    p = ref.shape[0]
    rng = _rng(seed)
    iu = np.triu_indices(p, k=1)
    vals = ref[iu].copy()
    perm = rng.permutation(vals.size)
    out = np.zeros_like(ref)
    out[iu[0], iu[1]] = vals[perm]
    out = out + out.T
    meta = {"control": "rewired_reference", "seed": seed,
            "preserved": ["edge count", "weight multiset"],
            "destroyed": ["edge placement"]}
    return out, meta


def time_shift_variable(X: np.ndarray, variable: int, shift: int
                        ) -> Tuple[np.ndarray, Dict[str, object]]:
    X = np.asarray(X, dtype=np.float64)
    if X.ndim != 2:
        raise ValueError("X must be 2-D")
    if not 0 <= variable < X.shape[1]:
        raise ValueError("variable index out of range")
    out = X.copy()
    out[:, variable] = np.roll(X[:, variable], int(shift))
    meta = {"control": "time_shift_variable", "variable": int(variable), "shift": int(shift),
            "preserved": ["per-variable marginal distribution", "autocorrelation"],
            "destroyed": ["cross-variable lag alignment for one variable"]}
    return out, meta
