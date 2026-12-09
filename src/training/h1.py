"""H1 (RQ1) training-stage runner: relationship stability on the Fit split only.

H1 uses only Fit rows, so it is inside the training scope (no Test access). The frozen formal
implementation is used unchanged: 10 contiguous blocks, 5000 circular-shift permutations, seed
2027, all permutations must be valid, p-value denominator fixed at 5001.
"""
from __future__ import annotations

import datetime as _dt
import json
import time
from pathlib import Path
from typing import Dict, Optional

import numpy as np

from ..common.paths import RESULTS, ensure_dir
from ..common.runctx import atomic_write_json, new_run_id
from ..data.dataset import prepare_dataset
from ..relationships import PearsonCorrelation
from ..relationships.stability import evaluate_stability
from .governance import assert_training_scope, training_view

ROOT = Path(__file__).resolve().parents[2]
H1_ROOT = RESULTS / "prereg06" / "h1"
RUNS_ROOT = RESULTS / "runs"


def run_h1(dataset: str, estimator_name: str = "R-P",
           out_root: Optional[Path] = None) -> Dict[str, object]:
    assert_training_scope("TRAINING_VALIDATION")
    bundle = prepare_dataset(dataset, verbose=False)
    view = training_view(bundle, "TRAINING_VALIDATION")
    run_id = new_run_id("prereg06_h1", dataset)
    run_dir = ensure_dir(Path(out_root or H1_ROOT) / run_id)
    t0 = time.time()
    if estimator_name != "R-P":
        raise NotImplementedError("formal H1 is frozen on the Pearson estimator in this round")
    import warnings

    # np.corrcoef emits invalid-divide warnings for constant columns inside the permutation null;
    # they are expected and must not flood stderr (which slows the 5000-permutation loop).
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", category=RuntimeWarning)
        with np.errstate(invalid="ignore", divide="ignore"):
            result = evaluate_stability(view.X_fit, PearsonCorrelation())
    elapsed = time.time() - t0
    payload = {
        "run_id": run_id, "run_scope": "TRAINING_VALIDATION", "dataset": dataset,
        "test_accessed": False, "estimator": estimator_name,
        "n_fit": int(len(view.X_fit)), "n_features": int(view.n_features),
        "result": result, "seconds": round(elapsed, 3),
        "end_time": _dt.datetime.now(_dt.timezone.utc).isoformat(),
    }
    atomic_write_json(run_dir / "h1.json", payload)
    atomic_write_json(run_dir / "status.json", {"state": "COMPLETED", "test_accessed": False})
    ensure_dir(RUNS_ROOT)
    with open(RUNS_ROOT / "_index.jsonl", "a", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps({k: payload[k] for k in (
            "run_id", "dataset", "run_scope", "test_accessed", "seconds")}) + "\n")
    return payload
