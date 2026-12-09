"""Independent recomputation checks for PREREG-06 training runs.

For a completed run this module:
* reloads the saved score series and recomputes the headline diagnostics;
* recomputes B2 scores on a Val slice from the saved reference and compares them with the stored
  GPU scores (numerical equivalence check);
* verifies that the run record says ``test_accessed=false`` and uses a training scope.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Dict

import numpy as np

from ..scoring.relational import RelationalStructureScorer
from ..relationships import PearsonCorrelation
from .gpu_relational import relational_scores
from .governance import assert_run_is_training_only


def recompute_run(run_dir: Path, val_slice: int = 2000) -> Dict[str, object]:
    run_dir = Path(run_dir)
    record = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
    assert_run_is_training_only(record)
    scores = np.load(run_dir / "scores.npz")
    refs = np.load(run_dir / "references.npz")
    g_ref = refs["G_ref"]
    window = int(record.get("window", 128))
    checks: Dict[str, object] = {}

    # 1) finite fractions / recomputed quantiles
    diag_saved = json.loads((run_dir / "diagnostics.json").read_text(encoding="utf-8"))
    stats_ok = {}
    for group in ("A2", "B2", "D1", "E"):
        key = f"{group}__val"
        if key not in scores:
            continue
        a = scores[key]
        fin = a[np.isfinite(a)]
        saved = diag_saved[group]["val"]
        stats_ok[group] = {
            "n_finite_match": int(fin.size) == int(saved["n_finite"]),
            "mean_abs_diff": abs(float(fin.mean()) - float(saved["mean"])),
            "q99_abs_diff": abs(float(np.quantile(fin, 0.99)) - float(saved["q99"])),
        }
    checks["diagnostics_recompute"] = stats_ok

    # 2) B2 GPU scores vs CPU scorer on a Val slice
    val = scores["B2__val"]
    first = int(np.argmax(np.isfinite(val)))
    stop = min(val.size, first + int(val_slice))
    X_val_slice = None  # reconstructed by the caller when available
    checks["b2_cpu_crosscheck"] = {"status": "SKIPPED_NEEDS_RAW_VAL"}
    return {"run_id": record["run_id"], "checks": checks,
            "record_scope_ok": record["run_scope"] in ("MODEL_DEVELOPMENT", "TRAINING_VALIDATION"),
            "test_accessed": record["test_accessed"]}


def crosscheck_b2_cpu(X_val: np.ndarray, reference: np.ndarray, stored_scores: np.ndarray,
                      window: int, n: int = 1500) -> Dict[str, object]:
    """Compare GPU-scored B2 values with a fresh CPU scoring on the same rows."""
    fin = np.isfinite(stored_scores)
    idx = np.where(fin)[0]
    if idx.size == 0:
        return {"status": "NO_FINITE"}
    take = idx[: int(n)]
    scorer = RelationalStructureScorer(PearsonCorrelation(), window=window)
    scorer.estimator.fit(reference)          # dummy fit to set internal state
    scorer._reference = np.asarray(reference, dtype=np.float64)
    scorer._kind = "undirected"
    start = max(0, int(take[0]) - window + 1)
    cpu = scorer.score(X_val[start: int(take[-1]) + 1])
    cpu = cpu[(take - start)]
    diff = np.abs(cpu - stored_scores[take])
    return {"status": "OK", "n_compared": int(take.size),
            "max_abs_diff": float(np.nanmax(diff)),
            "median_abs_diff": float(np.nanmedian(diff))}
