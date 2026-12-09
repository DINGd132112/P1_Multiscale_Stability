"""PREREG-07: threaded execution of the frozen H1 circular-shift test for WADI.

The statistical procedure is unchanged: 10 contiguous blocks on Fit, 5000 permutations, seed
2027, per-variable uniform integer shifts in [block_len, n_fit-block_len], p-value denominator
5001, all permutations must be valid.  Permutations are independent given the shift table, so
they are computed by worker threads and combined; the shift table is generated with the same RNG
call sequence as the serial implementation and cross-checked before the run.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.common.paths import RESULTS, ensure_dir  # noqa: E402
from src.common.runctx import atomic_write_json, new_run_id  # noqa: E402
from src.data.dataset import prepare_dataset  # noqa: E402
from src.relationships import PearsonCorrelation  # noqa: E402
from src.relationships.stability import (  # noqa: E402
    PROTOCOL_H1_N_PERMUTATIONS, PROTOCOL_H1_SEED, _estimate_blocks,
    _mean_pairwise_stability, block_slices, h1_block_len, h1_shift_range,
    stability_report,
)
from src.training.governance import assert_training_scope, training_view  # noqa: E402

CACHE = RESULTS / "prereg07" / "cache"


def build_shift_table(n: int, p: int, block_len: int) -> np.ndarray:
    lo, hi = h1_shift_range(n, block_len)
    rng = np.random.default_rng(PROTOCOL_H1_SEED)
    return rng.integers(lo, hi + 1, size=(PROTOCOL_H1_N_PERMUTATIONS, p)).astype(np.int64)


def verify_shift_sequence(n: int, p: int, block_len: int, table: np.ndarray, k: int = 200) -> bool:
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
        rep = _mean_pairwise_stability(_estimate_blocks(Xs, estimator, slices), "undirected", None)
        v = rep["mean_spearman"]
        values.append(float(v) if np.isfinite(v) else float("nan"))
    return values


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", default="wadi")
    ap.add_argument("--workers", type=int, default=8)
    args = ap.parse_args()
    assert_training_scope("TRAINING_VALIDATION")
    bundle = prepare_dataset(args.dataset, verbose=False)
    view = training_view(bundle, "TRAINING_VALIDATION")
    X = np.asarray(view.X_fit, dtype=np.float64)
    n, p = X.shape
    block_len = h1_block_len(n, 10)
    ensure_dir(CACHE)
    cache_path = CACHE / f"{args.dataset}_fit_f64.npy"
    np.save(cache_path, X, allow_pickle=False)

    shifts = build_shift_table(n, p, block_len)
    shift_ok = verify_shift_sequence(n, p, block_len, shifts)
    if not shift_ok:
        raise RuntimeError("threaded shift table does not match the serial frozen RNG sequence")

    run_id = new_run_id("prereg07_h1", args.dataset)
    run_dir = ensure_dir(RESULTS / "prereg06" / "h1" / run_id)
    t0 = time.time()
    rep = stability_report(X, PearsonCorrelation())
    observed = float(rep["observed"]["mean_spearman"])
    slices = rep["slices"]

    indices = np.arange(PROTOCOL_H1_N_PERMUTATIONS)
    chunks = [indices[i::args.workers] for i in range(args.workers)]
    null_values = np.full(PROTOCOL_H1_N_PERMUTATIONS, np.nan, dtype=np.float64)
    with ThreadPoolExecutor(max_workers=args.workers) as ex:
        futures = {i: ex.submit(_compute, X, shifts[idx], slices)
                   for i, idx in enumerate(chunks) if len(idx)}
        for i, fut in futures.items():
            vals = fut.result()
            null_values[chunks[i]] = vals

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
        }
    else:
        p_value = float((1 + np.sum(null_values >= observed)) / (PROTOCOL_H1_N_PERMUTATIONS + 1))
        result = {
            "status": "OK", "identifiable": True,
            "observed": rep["observed"],
            "null": {"mean": float(null_values.mean()),
                     "q95": float(np.quantile(null_values, 0.95))},
            "empirical_p": p_value, "p_value_denominator": PROTOCOL_H1_N_PERMUTATIONS + 1,
            "cliffs_delta_descriptive": float(np.mean(null_values < observed)
                                              - np.mean(null_values > observed)),
            "n_permutations_requested": PROTOCOL_H1_N_PERMUTATIONS,
            "n_permutations_effective": n_eff, "n_permutations_failed": 0,
            "seed": PROTOCOL_H1_SEED, "block_len": block_len,
            "shift_min": int(lo), "shift_max": int(hi),
            "slices": slices,
            "execution": {"mode": "thread_pool", "workers": int(args.workers),
                          "shift_table_matches_serial": bool(shift_ok)},
        }
    payload = {
        "run_id": run_id, "run_scope": "TRAINING_VALIDATION", "dataset": args.dataset,
        "test_accessed": False, "estimator": "R-P", "n_fit": int(n), "n_features": int(p),
        "result": result, "seconds": round(elapsed, 3),
        "end_time": _dt.datetime.now(_dt.timezone.utc).isoformat(),
        "warning": ("Threaded execution computes the same frozen statistic (same shift table, "
                    "blocks, estimator, seed); it is not a different test."),
    }
    atomic_write_json(run_dir / "h1.json", payload)
    atomic_write_json(run_dir / "status.json", {"state": "COMPLETED", "test_accessed": False})
    with open(RESULTS / "runs" / "_index.jsonl", "a", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps({k: payload[k] for k in (
            "run_id", "dataset", "run_scope", "test_accessed", "seconds")}) + "\n")
    print(json.dumps({"dataset": args.dataset, "seconds": round(elapsed, 1),
                      "status": result["status"], "p": result.get("empirical_p"),
                      "observed": observed, "workers": args.workers,
                      "shift_match": shift_ok}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
