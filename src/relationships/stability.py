"""RQ1 relationship stability (v1.3.0, PREREG-05 Acceptance Patch).

* formal H1 uses ten contiguous, non-overlapping Fit blocks with floor boundaries;
* the stability statistic is the mean pairwise rank agreement of the relationship matrices over the
  upper triangle (undirected) or all off-diagonal entries (directed);
* the null preserves each variable's autocorrelation/marginal distribution but destroys
  cross-variable temporal alignment: every variable is **independently circularly shifted**, then the
  same block pipeline is run.  This is the preregistered permutation null for H1.
"""
from __future__ import annotations

from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np

from .base import RelationshipEstimator, RelationshipResult


def h1_block_edges(n: int, k: int = 10) -> List[int]:
    """H1 partition edges: ``edges_i = floor(i * n / k)``, ``i = 0..k`` (revision v1.2).

    The edges uniquely determine block lengths; the ``n mod k`` remainder rows are distributed
    across blocks by the floor formula and are **not** all assigned to the last block.
    """
    if n <= 0:
        raise ValueError("n must be positive")
    if k < 2:
        raise ValueError("k must be >= 2")
    return [int(np.floor(i * n / k)) for i in range(k + 1)]


def h1_partition(n: int, k: int = 10) -> Dict[str, object]:
    """H1 block partition with exact integer-boundary semantics (see YAML v1.2)."""
    edges = h1_block_edges(n, k)
    blocks = [(edges[i], edges[i + 1]) for i in range(k)]
    lengths = [b - a for a, b in blocks]
    return {
        "n": int(n), "k": int(k), "edges": edges, "blocks": blocks, "lengths": lengths,
        "first_start": edges[0], "last_stop": edges[-1],
        "covers_all_rows": edges[0] == 0 and edges[-1] == n,
        "contiguous": all(blocks[i][1] == blocks[i + 1][0] for i in range(k - 1)),
        "non_overlapping": all(b > a for a, b in blocks),
        "total_length": int(sum(lengths)),
        "mean_length": float(sum(lengths) / k),
    }


def h1_identifiability(n: int, min_mean_len: int = 500, max_mean_len: int = 80000,
                       min_block_rows: int = 3, k: int = 10) -> Dict[str, object]:
    """Preregistered H1 identifiability check (revision v1.2)."""
    part = h1_partition(n, k)
    lengths = part["lengths"]
    mean_len = float(part["mean_length"])
    reasons = []
    if mean_len < min_mean_len or mean_len > max_mean_len:
        reasons.append(f"mean block length {mean_len:.1f} outside [{min_mean_len}, {max_mean_len}]")
    if any(v < min_block_rows for v in lengths):
        reasons.append(f"a block has fewer than {min_block_rows} rows")
    if not part["covers_all_rows"] or not part["contiguous"] or not part["non_overlapping"]:
        reasons.append("partition does not cover all rows exactly once")
    return {"identifiable": not reasons, "reasons": reasons,
            "mean_length": mean_len, "lengths": lengths, "edges": part["edges"]}


def block_slices(n: int, k: int = 10, min_len: int = 500, max_len: int = 20000,
                 mode: str = "h1") -> List[Tuple[int, int]]:
    """Contiguous non-overlapping blocks.

    ``mode="h1"`` (default, revision v1.2): exactly ``k`` blocks from the integer-boundary formula
    ``edges_i = floor(i*n/k)``; all rows are covered and the remainder is distributed by the
    formula.  ``mode="clip"`` keeps the legacy clip-based behaviour for sensitivity analyses only.
    """
    if n <= 0:
        raise ValueError("n must be positive")
    if k < 2:
        raise ValueError("need at least 2 blocks")
    if mode == "h1":
        if n < k:
            return [(0, n)]
        part = h1_partition(n, k)
        return [(a, b) for a, b in part["blocks"]]
    if mode != "clip":
        raise ValueError(f"unknown block mode {mode!r}")
    block_len = int(np.clip(round(n / k), min_len, max_len))
    if block_len * 2 > n:
        block_len = max(3, n // 2)
    blocks = []
    start = 0
    while start + block_len <= n and len(blocks) < k:
        blocks.append((start, start + block_len))
        start += block_len
    return blocks


def _offdiag_values(M: np.ndarray, kind: str) -> np.ndarray:
    n = M.shape[0]
    if kind == "undirected":
        idx = np.triu_indices(n, k=1)
        return np.asarray(M[idx], dtype=np.float64)
    mask = ~np.eye(n, dtype=bool)
    return np.asarray(M[mask], dtype=np.float64)


def upper_tri_spearman(A: np.ndarray, B: np.ndarray, kind: str = "undirected") -> float:
    """Spearman rank correlation between the off-diagonal edges of two matrices."""
    from scipy.stats import rankdata

    a = _offdiag_values(np.asarray(A, dtype=np.float64), kind)
    b = _offdiag_values(np.asarray(B, dtype=np.float64), kind)
    if a.size != b.size or a.size < 2:
        return float("nan")
    ra, rb = rankdata(a), rankdata(b)
    if np.std(ra) == 0 or np.std(rb) == 0:
        return float("nan")
    return float(np.corrcoef(ra, rb)[0, 1])


def topk_edges(M: np.ndarray, k: int, kind: str = "undirected") -> set:
    """Indices (i, j) of the ``k`` largest absolute edges."""
    n = M.shape[0]
    cand = []
    for i in range(n):
        for j in range(n):
            if i == j:
                continue
            if kind == "undirected" and j < i:
                continue
            cand.append((abs(float(M[i, j])), i, j))
    cand.sort(reverse=True)
    return {(i, j) for _, i, j in cand[:max(0, int(k))]}


def jaccard_topk(A: np.ndarray, B: np.ndarray, k: int, kind: str = "undirected") -> float:
    sa, sb = topk_edges(A, k, kind), topk_edges(B, k, kind)
    union = sa | sb
    if not union:
        return 1.0
    return len(sa & sb) / len(union)


def relative_weight_variation(matrices: Sequence[np.ndarray], kind: str = "undirected") -> float:
    """Mean over edges of ``std_across_blocks / |mean_across_blocks|`` (nan-safe)."""
    values = np.vstack([_offdiag_values(np.asarray(M, dtype=np.float64), kind) for M in matrices])
    mean = values.mean(axis=0)
    std = values.std(axis=0, ddof=1) if values.shape[0] > 1 else np.zeros_like(mean)
    denom = np.abs(mean)
    safe = denom > 1e-12
    if not np.any(safe):
        return float("nan")
    return float(np.mean(std[safe] / denom[safe]))


def _mean_pairwise_stability(mats: Sequence[np.ndarray], kind: str, k_top: Optional[int]) -> dict:
    pairs = []
    jac = []
    for i in range(len(mats)):
        for j in range(i + 1, len(mats)):
            pairs.append(upper_tri_spearman(mats[i], mats[j], kind))
            if k_top is not None:
                jac.append(jaccard_topk(mats[i], mats[j], k_top, kind))
    vals = [v for v in pairs if np.isfinite(v)]
    jvals = [v for v in jac if np.isfinite(v)]
    return {
        "mean_spearman": float(np.mean(vals)) if vals else float("nan"),
        "mean_jaccard_topk": float(np.mean(jvals)) if jvals else None,
        "n_pairs": len(vals),
    }


def _estimate_blocks(X: np.ndarray, estimator: RelationshipEstimator,
                     slices: Sequence[Tuple[int, int]]) -> List[np.ndarray]:
    mats = []
    for (a, b) in slices:
        seg = X[a:b]
        if seg.shape[0] < 3:
            mats.append(np.zeros((X.shape[1], X.shape[1])))
            continue
        est = estimator.clone()
        est.fit(seg)
        mats.append(est.estimate(seg).matrix)
    return mats


# ------------------------------------------------------------------ frozen H1 protocol parameters
# These constants MUST equal configs/protocol/paper1_prereg_v1.yaml (checked by tests and by
# validate_protocol.py); they are the only default used by the H1 entry points.
PROTOCOL_H1_N_PERMUTATIONS = 5000
PROTOCOL_H1_SEED = 2027


def h1_shift_range(n_fit: int, block_len: int) -> Tuple[int, int]:
    """Frozen circular-shift range ``[block_len, n_fit - block_len]`` (inclusive)."""
    if block_len < 1:
        raise ValueError("block_len must be >= 1")
    if n_fit <= 2 * block_len:
        raise ValueError(
            f"NOT_IDENTIFIABLE: n_fit={n_fit} <= 2*block_len={2 * block_len}; the circular-shift "
            "null is undefined under the frozen H1 protocol (no alternative range is allowed)")
    return int(block_len), int(n_fit - block_len)


def h1_block_len(n_fit: int, k_blocks: int = 10) -> int:
    """Average H1 block length from the frozen integer-boundary partition."""
    part = h1_partition(n_fit, k_blocks)
    return max(1, int(round(float(part["mean_length"]))))


def stability_report(X_fit: np.ndarray, estimator: RelationshipEstimator, k_blocks: int = 10,
                     min_len: int = 500, max_len: int = 80000, kind: Optional[str] = None,
                     k_top: Optional[int] = None) -> Dict[str, object]:
    """Observed block stability under the frozen H1 partition + identifiability status."""
    X = np.asarray(X_fit, dtype=np.float64)
    if X.ndim != 2:
        raise ValueError("X_fit must be 2-D")
    slices = block_slices(X.shape[0], k_blocks)
    if len(slices) < 2:
        raise ValueError("not enough blocks")
    kind = kind or estimator.kind
    n_edges = X.shape[1] * (X.shape[1] - 1) // 2 if kind == "undirected" else X.shape[1] * (X.shape[1] - 1)
    if n_edges < 2:
        raise ValueError(
            "relationship stability needs at least 2 off-diagonal edges (>= 3 variables for an "
            "undirected estimator); a 2-variable stability statistic is undefined")
    ident = h1_identifiability(X.shape[0], min_len, max_len, k=k_blocks)
    mats = _estimate_blocks(X, estimator, slices)
    observed = _mean_pairwise_stability(mats, kind, k_top)
    observed["weight_variation"] = relative_weight_variation(mats, kind)
    observed["blocks"] = [list(s) for s in slices]
    observed["block_len"] = slices[0][1] - slices[0][0]
    observed["n_variables"] = int(X.shape[1])
    return {"observed": observed, "null": None, "slices": slices, "identifiability": ident,
            "block_len": h1_block_len(X.shape[0], k_blocks)}


def h1_shift_table(n_fit: int, n_variables: int, block_len: Optional[int] = None,
                   n_permutations: int = PROTOCOL_H1_N_PERMUTATIONS,
                   seed: int = PROTOCOL_H1_SEED,
                   k_blocks: int = 10) -> np.ndarray:
    """Reproduce the frozen circular-shift table as an explicit ``(n_perm, p)`` array.

    The draw order is identical to :func:`circular_shift_null` (permutation-major,
    variable-minor), so ``h1_shift_table(...)[0]`` equals the recorded
    ``shifts_first_rep``.  Exposing the table lets every H1 run persist a shift-table hash
    without changing the frozen statistic.
    """
    n = int(n_fit)
    p = int(n_variables)
    if n <= 0 or p <= 0:
        raise ValueError("n_fit and n_variables must be positive")
    if block_len is None:
        block_len = h1_block_len(n, k_blocks)
    shift_min, shift_max = h1_shift_range(n, int(block_len))
    generator = np.random.default_rng(int(seed))
    table = np.empty((int(n_permutations), p), dtype=np.int64)
    for i in range(int(n_permutations)):
        for j in range(p):
            table[i, j] = generator.integers(shift_min, shift_max + 1)
    return table


def circular_shift_null(X_fit: np.ndarray, estimator: RelationshipEstimator,
                        block_len: Optional[int] = None,
                        n_permutations: int = PROTOCOL_H1_N_PERMUTATIONS,
                        seed: int = PROTOCOL_H1_SEED, k_blocks: int = 10,
                        kind: Optional[str] = None, k_top: Optional[int] = None,
                        rng: Optional[np.random.Generator] = None) -> Dict[str, object]:
    """H1 null distribution under the frozen independent circular-shift protocol.

    Each variable is shifted independently by ``u_j ~ UniformInteger[block_len, n_fit-block_len]``
    (both bounds inclusive; equivalent to ``rng.integers(block_len, n_fit-block_len+1)``), then the
    *same* H1 block partition and relationship estimation pipeline is rerun.  ``n_permutations``
    and ``seed`` default to the values frozen in the protocol (5000 / 2027).
    """
    X = np.asarray(X_fit, dtype=np.float64)
    if X.ndim != 2:
        raise ValueError("X_fit must be 2-D")
    n, p = X.shape
    if block_len is None:
        block_len = h1_block_len(n, k_blocks)
    shift_min, shift_max = h1_shift_range(n, int(block_len))
    if int(n_permutations) < 1:
        raise ValueError("n_permutations must be >= 1")
    generator = rng if rng is not None else np.random.default_rng(int(seed))
    slices = block_slices(n, k_blocks)
    kind = kind or estimator.kind
    null = []
    failures = []
    shifts_first_rep = None
    for permutation in range(1, int(n_permutations) + 1):
        Xs = np.empty_like(X)
        shifts = []
        for j in range(p):
            shift = int(generator.integers(shift_min, shift_max + 1))
            shifts.append(shift)
            Xs[:, j] = np.roll(X[:, j], shift)
        if permutation == 1:
            shifts_first_rep = shifts
        try:
            mats = _estimate_blocks(Xs, estimator, slices)
            statistic = _mean_pairwise_stability(mats, kind, k_top)["mean_spearman"]
        except Exception as exc:
            failures.append({"permutation": permutation, "reason": type(exc).__name__,
                             "message": str(exc)})
            continue
        if np.isfinite(statistic):
            null.append(statistic)
        else:
            failures.append({"permutation": permutation, "reason": "NON_FINITE_STATISTIC",
                             "message": "mean_spearman is not finite"})
    null_arr = np.asarray(null, dtype=np.float64)
    return {
        "n_permutations_requested": int(n_permutations),
        "n_permutations_effective": int(null_arr.size),
        "n_permutations_failed": len(failures),
        "permutation_failures": failures,
        "seed": int(seed),
        "block_len": int(block_len),
        "shift_min": int(shift_min),
        "shift_max": int(shift_max),
        "shift_distribution": "uniform_integer_inclusive",
        "mean": float(null_arr.mean()) if null_arr.size else float("nan"),
        "q95": float(np.quantile(null_arr, 0.95)) if null_arr.size else float("nan"),
        "observed_quantile": None,
        "values": null_arr.tolist(),
        "shifts_first_rep": shifts_first_rep,
    }


def _assert_formal_h1_protocol() -> Tuple[int, int, int, int, int]:
    """Read and validate the frozen H1 partition and permutation settings."""
    from src.protocol import get, load_protocol  # local import avoids a circular dependency

    doc = load_protocol(verify=True)
    partition = get(doc, "data.window_definition.rq1_block_partition")
    shift = get(doc, "data.window_definition.rq1_circular_shift")
    settings = (partition["n_blocks"], partition["mean_block_len_min"],
                partition["mean_block_len_max"], shift["n_permutations"], shift["random_seed"])
    expected = (10, 500, 80000, PROTOCOL_H1_N_PERMUTATIONS, PROTOCOL_H1_SEED)
    if (any(type(value) is not int for value in settings) or settings != expected
            or partition["min_block_rows"] != 3
            or shift["p_value_denominator"] != PROTOCOL_H1_N_PERMUTATIONS + 1
            or shift["all_permutations_required"] is not True):
        raise RuntimeError("protocol/YAML mismatch for the frozen H1 settings")
    return settings


def _evaluate_stability_impl(X_fit: np.ndarray, estimator: RelationshipEstimator,
                             block_len: Optional[int], n_permutations: int, k_blocks: int,
                             min_len: int, max_len: int, k_top: Optional[int], seed: int,
                             strict_denominator: bool) -> Dict[str, object]:
    X = np.asarray(X_fit, dtype=np.float64)
    rep = stability_report(X, estimator, k_blocks, min_len, max_len, k_top=k_top)
    protocol_meta = {"n_permutations_requested": int(n_permutations), "seed": int(seed),
                     "strict_denominator": bool(strict_denominator)}
    if not rep["identifiability"]["identifiable"]:
        return {**protocol_meta, "status": "NOT_IDENTIFIABLE", "identifiable": False,
                "reasons": rep["identifiability"]["reasons"], "observed": None, "null": None,
                "empirical_p": None, "cliffs_delta_descriptive": None}
    obs = float(rep["observed"]["mean_spearman"])
    if strict_denominator and not np.isfinite(obs):
        return {**protocol_meta, "status": "NOT_IDENTIFIABLE", "identifiable": False,
                "reasons": ["observed mean_spearman is not finite"], "observed": rep["observed"],
                "null": None, "empirical_p": None, "cliffs_delta_descriptive": None}
    null = circular_shift_null(X, estimator, block_len=block_len,
                               n_permutations=n_permutations, seed=seed, k_blocks=k_blocks,
                               k_top=k_top)
    protocol_meta.update({
        "n_permutations_effective": null["n_permutations_effective"],
        "n_permutations_failed": null["n_permutations_failed"],
        "permutation_failures": null["permutation_failures"],
        "block_len": null["block_len"], "shift_min": null["shift_min"],
        "shift_max": null["shift_max"],
        "shift_distribution": null["shift_distribution"],
    })
    n_failed = int(null["n_permutations_failed"])
    n_requested = int(null["n_permutations_requested"])
    n_effective = int(null["n_permutations_effective"])

    if strict_denominator:
        # P0-1 (PREREG-05): the frozen H1 test requires all requested permutations to be valid.
        # Any failed permutation makes the dataset NOT_IDENTIFIABLE; the p-value denominator is the
        # fixed preregistered count (5000 + 1 = 5001), never the effective count.
        required = PROTOCOL_H1_N_PERMUTATIONS
        if n_requested != required or n_effective != required or n_failed != 0:
            return {**protocol_meta, "status": "NOT_IDENTIFIABLE", "identifiable": False,
                    "reasons": [f"permutation failures: requested={n_requested}, "
                                f"effective={n_effective}, failed={n_failed}; the frozen H1 "
                                f"protocol requires {required} valid permutations"],
                    "observed": rep["observed"], "null": {k: v for k, v in null.items()
                                                          if k != "values"},
                    "empirical_p": None, "cliffs_delta_descriptive": None}
        denominator = required + 1
    else:
        denominator = n_effective + 1

    vals = np.asarray(null["values"], dtype=np.float64)
    p_value = float((1 + np.sum(vals >= obs)) / denominator) if vals.size else None
    greater = float(np.mean(vals < obs)) if vals.size else float("nan")
    less = float(np.mean(vals > obs)) if vals.size else float("nan")
    cliff = greater - less
    return {
        **protocol_meta,
        "status": "OK",
        "identifiable": True,
        "observed": rep["observed"],
        "null": {k: v for k, v in null.items() if k != "values"},
        "empirical_p": p_value,
        "p_value_denominator": int(denominator),
        "cliffs_delta_descriptive": cliff if strict_denominator else None,
        "cliffs_delta_note": ("descriptive only: computed from the permutation null distribution, "
                              "not from independent replicates"),
        "slices": rep["slices"],
    }


def evaluate_stability(X_fit: np.ndarray, estimator: RelationshipEstimator) -> Dict[str, object]:
    """Formal H1 entry with partition and permutation settings from the validated protocol.

    Any permutation failure makes the result NOT_IDENTIFIABLE; the p-value denominator is fixed at
    5001.  Unit tests requiring fewer permutations must use
    :func:`evaluate_stability_testonly`, which can never be reached from this formal entry.
    """
    k_blocks, min_len, max_len, n_perm, seed = _assert_formal_h1_protocol()
    return _evaluate_stability_impl(X_fit, estimator, None, n_perm, k_blocks,
                                    min_len, max_len, None, seed, strict_denominator=True)


def evaluate_stability_testonly(X_fit: np.ndarray, estimator: RelationshipEstimator,
                                n_permutations: int, seed: int = PROTOCOL_H1_SEED,
                                block_len: Optional[int] = None, k_blocks: int = 10,
                                min_len: int = 500, max_len: int = 80000,
                                k_top: Optional[int] = None) -> Dict[str, object]:
    """TEST-ONLY path with a custom permutation count; never a formal result."""
    if n_permutations < 1:
        raise ValueError("n_permutations must be >= 1")
    return _evaluate_stability_impl(X_fit, estimator, block_len, int(n_permutations), k_blocks,
                                    min_len, max_len, k_top, int(seed),
                                    strict_denominator=False)
