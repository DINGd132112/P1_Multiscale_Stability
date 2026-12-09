"""H1 (RQ1) training-stage runner: relationship stability on the Fit split only.

H1 uses only the protocol Fit rows, so it is inside the training scope (no Test access). The
frozen formal implementation is used unchanged: 10 contiguous blocks, 5000 circular-shift
permutations, seed 2027, all permutations must be valid, p-value denominator fixed at 5001.

The run record additionally persists the protocol split id, the Fit/Calibration/Test row
counts, the SHA-256 of the exact Fit array and the SHA-256 of the frozen shift table, and it
verifies that the table reproduced by :func:`h1_shift_table` equals the first permutation
recorded by the frozen statistic (any mismatch aborts the run instead of being reported).
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import json
import time
from pathlib import Path
from typing import Dict, Optional

import numpy as np

from ..common.paths import RESULTS, ensure_dir
from ..common.runctx import atomic_write_json, new_run_id
from ..data.dataset import prepare_dataset
from ..protocol import get, load_protocol
from ..relationships import PearsonCorrelation
from ..relationships.stability import (
    evaluate_stability, h1_block_len, h1_shift_table,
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


def _torch_info() -> Dict[str, object]:
    try:
        import torch
        return {"torch_version": str(torch.__version__),
                "cuda_version": str(torch.version.cuda),
                "device": "cuda" if torch.cuda.is_available() else "cpu"}
    except Exception:  # pragma: no cover
        return {"torch_version": None, "cuda_version": None, "device": "cpu"}


def run_h1(dataset: str, estimator_name: str = "R-P",
           out_root: Optional[Path] = None,
           run_prefix: str = "prereg08_h1") -> Dict[str, object]:
    assert_training_scope("TRAINING_VALIDATION")
    bundle = prepare_dataset(dataset, verbose=False)
    view = training_view(bundle, "TRAINING_VALIDATION")
    protocol_doc = load_protocol(verify=True)
    run_id = new_run_id(run_prefix, dataset)
    run_dir = ensure_dir(Path(out_root or H1_ROOT) / run_id)
    t0 = time.time()
    if estimator_name != "R-P":
        raise NotImplementedError("formal H1 is frozen on the Pearson estimator in this round")
    X_fit = np.ascontiguousarray(view.X_fit, dtype=np.float64)
    n_fit, n_features = int(X_fit.shape[0]), int(X_fit.shape[1])

    # reproducibility evidence: exact Fit array + the frozen permutation table
    input_fit_sha256 = _sha256_array(X_fit)
    block_len = h1_block_len(n_fit)
    shift_table = h1_shift_table(n_fit, n_features, block_len=block_len)
    shift_table_sha256 = hashlib.sha256(shift_table.tobytes()).hexdigest()

    import warnings

    # np.corrcoef emits invalid-divide warnings for constant columns inside the permutation null;
    # they are expected and must not flood stderr (which slows the 5000-permutation loop).
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", category=RuntimeWarning)
        with np.errstate(invalid="ignore", divide="ignore"):
            result = evaluate_stability(X_fit, PearsonCorrelation())

    first_rep = (result.get("null") or {}).get("shifts_first_rep")
    if first_rep is not None and shift_table.size:
        if [int(x) for x in first_rep] != [int(x) for x in shift_table[0]]:
            raise RuntimeError(
                "frozen shift table mismatch: the reproduced table does not equal the first "
                "permutation recorded by evaluate_stability; aborting instead of reporting")
    elapsed = time.time() - t0
    payload = {
        "run_id": run_id, "run_scope": "TRAINING_VALIDATION", "dataset": dataset,
        "test_accessed": False, "estimator": estimator_name,
        "protocol_version": get(protocol_doc, "protocol.protocol_version"),
        "protocol_hash": get(protocol_doc, "protocol.protocol_hash"),
        "git_commit": _git_commit(),
        "split_id": bundle.split.split_id,
        "n_fit": n_fit, "n_features": n_features,
        "fit_rows": n_fit,
        "calibration_rows": int(len(view.X_calib)),
        "val_rows": int(len(view.X_val)),
        "test_rows": int(bundle.split.n_test),
        "input_fit_sha256": input_fit_sha256,
        "block_len": int(block_len),
        "shift_table_sha256": shift_table_sha256,
        "shift_seed": 2027,
        "null_distribution": {
            "status": ((result.get("null") or {}).get("status")
                       if isinstance(result.get("null"), dict) else None),
            "mean": (result.get("null") or {}).get("mean")
            if isinstance(result.get("null"), dict) else None,
            "q95": (result.get("null") or {}).get("q95")
            if isinstance(result.get("null"), dict) else None,
            "values_sha256": hashlib.sha256(
                np.asarray((result.get("null") or {}).get("values") or [],
                           dtype=np.float64).tobytes()).hexdigest(),
        },
        "result": result, "seconds": round(elapsed, 3),
        "environment": _torch_info(),
        "end_time": _dt.datetime.now(_dt.timezone.utc).isoformat(),
    }
    atomic_write_json(run_dir / "h1.json", payload)
    atomic_write_json(run_dir / "status.json", {"state": "COMPLETED", "test_accessed": False})
    ensure_dir(RUNS_ROOT)
    with open(RUNS_ROOT / "_index.jsonl", "a", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps({k: payload[k] for k in (
            "run_id", "dataset", "run_scope", "test_accessed", "seconds", "split_id",
            "n_fit", "input_fit_sha256", "shift_table_sha256")}) + "\n")
    return payload
