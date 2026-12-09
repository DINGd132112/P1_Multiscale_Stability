"""Threaded execution of the frozen H1 circular-shift test (used for WADI).

The statistical procedure is unchanged: 10 contiguous blocks on the protocol Fit split,
5000 permutations, seed 2027, per-variable uniform integer shifts in
``[block_len, n_fit-block_len]``, p-value denominator 5001, all permutations must be valid.
Permutations are independent given the shift table, so they are computed by worker threads and
combined.  The shift table is reproduced by :func:`h1_shift_table` (the same RNG call sequence
as the serial implementation) and cross-checked against the serial RNG stream before running.
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import json
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Dict, Optional

import numpy as np

from ..common.paths import RESULTS, ensure_dir
from ..common.runctx import atomic_write_json, new_run_id
from ..data.dataset import prepare_dataset
from ..protocol import get, load_protocol
from ..relationships import PearsonCorrelation
from ..relationships.stability import (
    PROTOCOL_H1_N_PERMUTATIONS, PROTOCOL_H1_SEED, _estimate_blocks,
    _mean_pairwise_stability, block_slices, h1_block_len, h1_shift_range,
    h1_shift_table, stability_report,
)
from .governance import assert_training_scope, training_view

ROOT = Path(__file__).resolve().parents[2]
H1_ROOT = RESULTS / "prereg08" / "h1"
RUNS_ROOT = RESULTS / "runs"


def _sha256_array(a: np.ndarray) -> str:
    return hashlib.sha256(np.ascontiguousarray(a).tobytes()).hexdigest()


def _git_commit() -> str:
    import subprocess

    return subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"],
                          capture_output=True, text=True).stdout.strip()


def _verify_serial_prefix(n: int, p: int, block_len: int, table: np.ndarray,
                          k: int = 200) -> bool:
    lo, hi = h1_shift_range(n, block_len)
    rng = np.random.default_rng(PROTOCOL_H1_SEED)
    for i in range(min(k, table.shape[0])):
        for j in range(p):
            if int(rng.integers(lo, hi + 1)) != int(table[i, j]):
                return False
    return True


def _compute(X: np.ndarray, shifts_block: np.ndarray, slices) -> list:
    estimator = PearsonCorrelation()
    values = []
    for shifts in shifts_block:
        Xs = np.empty_like(X)
        for j, shift in enumerate(shifts):
            Xs[:, j] = np.roll(X[:, j], int(shift))
        rep = _mean_pairwise_stability(_estimate_blocks(Xs, estimator, slices),
                                       "undirected", None)
        v = rep["mean_spearman"]
        values.append(float(v) if np.isfinite(v) else float("nan"))
    return values


def run_h1_threaded(dataset: str, workers: int = 8,
                    out_root: Optional[Path] = None,
                    run_prefix: str = "prereg08_h1") -> Dict[str, object]:
    assert_training_scope("TRAINING_VALIDATION")
    bundle = prepare_dataset(dataset, verbose=False)
    view = training_view(bundle, "TRAINING_VALIDATION")
    protocol_doc = load_protocol(verify=True)
    X = np.ascontiguousarray(view.X_fit, dtype=np.float64)
    n, p = X.shape
    block_len = h1_block_len(n, 10)

    shifts = h1_shift_table(n, p, block_len=block_len)
    shift_ok = _verify_serial_prefix(n, p, block_len, shifts)
    if not shift_ok:
        raise RuntimeError("threaded shift table does not match the serial frozen RNG sequence")

    run_id = new_run_id(run_prefix, dataset)
    run_dir = ensure_dir(Path(out_root or H1_ROOT) / run_id)
    t0 = time.time()
    rep = stability_report(X, PearsonCorrelation())
    observed = float(rep["observed"]["mean_spearman"])
    slices = rep["slices"]

    indices = np.arange(PROTOCOL_H1_N_PERMUTATIONS)
    chunks = [indices[i::int(workers)] for i in range(int(workers))]
    null_values = np.full(PROTOCOL_H1_N_PERMUTATIONS, np.nan, dtype=np.float64)
    with ThreadPoolExecutor(max_workers=int(workers)) as ex:
        futures = {i: ex.submit(_compute, X, shifts[idx], slices)
                   for i, idx in enumerate(chunks) if len(idx)}
        for i, fut in futures.items():
            null_values[chunks[i]] = fut.result()

    n_eff = int(np.isfinite(null_values).sum())
    n_failed = int(PROTOCOL_H1_N_PERMUTATIONS - n_eff)
    elapsed = time.time() - t0
    lo, hi = h1_shift_range(n, block_len)
    if n_failed != 0:
        result = {
            "status": "NOT_IDENTIFIABLE", "identifiable": False,
            "reasons": [f"{n_failed} permutation(s) failed"],
            "n_permutations_requested": PROTOCOL_H1_N_PERMUTATIONS,
            "n_permutations_effective": n_eff, "n_permutations_failed": n_failed,
            "empirical_p": None, "cliffs_delta_descriptive": None,
            "seed": PROTOCOL_H1_SEED, "block_len": block_len,
            "shift_min": int(lo), "shift_max": int(hi),
            "permutation_failures": [], "slices": slices,
            "execution": {"mode": "thread_pool", "workers": int(workers),
                          "shift_table_matches_serial": bool(shift_ok)},
        }
    else:
        p_value = float((1 + np.sum(null_values >= observed))
                        / (PROTOCOL_H1_N_PERMUTATIONS + 1))
        result = {
            "status": "OK", "identifiable": True,
            "observed": rep["observed"],
            "null": {"mean": float(null_values.mean()),
                     "q95": float(np.quantile(null_values, 0.95)),
                     "values_sha256": hashlib.sha256(null_values.tobytes()).hexdigest()},
            "empirical_p": p_value, "p_value_denominator": PROTOCOL_H1_N_PERMUTATIONS + 1,
            "cliffs_delta_descriptive": float(np.mean(null_values < observed)
                                              - np.mean(null_values > observed)),
            "n_permutations_requested": PROTOCOL_H1_N_PERMUTATIONS,
            "n_permutations_effective": n_eff, "n_permutations_failed": 0,
            "seed": PROTOCOL_H1_SEED, "block_len": block_len,
            "shift_min": int(lo), "shift_max": int(hi), "slices": slices,
            "shifts_first_rep": [int(x) for x in shifts[0]],
            "execution": {"mode": "thread_pool", "workers": int(workers),
                          "shift_table_matches_serial": bool(shift_ok)},
        }
    payload = {
        "run_id": run_id, "run_scope": "TRAINING_VALIDATION", "dataset": dataset,
        "test_accessed": False, "estimator": "R-P",
        "protocol_version": get(protocol_doc, "protocol.protocol_version"),
        "protocol_hash": get(protocol_doc, "protocol.protocol_hash"),
        "git_commit": _git_commit(),
        "split_id": bundle.split.split_id,
        "n_fit": int(n), "n_features": int(p),
        "fit_rows": int(n), "calibration_rows": int(len(view.X_calib)),
        "val_rows": int(len(view.X_val)), "test_rows": int(bundle.split.n_test),
        "input_fit_sha256": _sha256_array(X),
        "block_len": int(block_len),
        "shift_table_sha256": hashlib.sha256(shifts.tobytes()).hexdigest(),
        "shift_seed": 2027,
        "result": result, "seconds": round(elapsed, 3),
        "end_time": _dt.datetime.now(_dt.timezone.utc).isoformat(),
        "warning": ("Threaded execution computes the same frozen statistic (same shift table, "
                    "blocks, estimator, seed); it is not a different test."),
    }
    atomic_write_json(run_dir / "h1.json", payload)
    atomic_write_json(run_dir / "status.json", {"state": "COMPLETED", "test_accessed": False})
    ensure_dir(RUNS_ROOT)
    with open(RUNS_ROOT / "_index.jsonl", "a", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps({k: payload[k] for k in (
            "run_id", "dataset", "run_scope", "test_accessed", "seconds",
            "split_id", "n_fit")}) + "\n")
    return payload
