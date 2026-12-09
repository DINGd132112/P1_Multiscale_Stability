"""Aggregate PREREG-06 training and H1 results into machine-readable summary tables."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.common.paths import RESULTS  # noqa: E402
from src.common.runctx import atomic_write_json  # noqa: E402

RUNS = RESULTS / "runs"
PREREG = RESULTS / "prereg06"


def main() -> int:
    records = []
    index = RUNS / "_index.jsonl"
    if index.is_file():
        for line in index.read_text(encoding="utf-8").splitlines():
            if line.strip():
                records.append(json.loads(line))
    training = [r for r in records if r.get("run_scope") in ("MODEL_DEVELOPMENT",
                                                              "TRAINING_VALIDATION")
                and "window" in r]
    h1 = [r for r in records if r.get("run_scope") in ("MODEL_DEVELOPMENT",
                                                       "TRAINING_VALIDATION")
          and r.get("run_id", "").startswith("prereg06_h1")]
    summary = {
        "phase": "PREREG-06",
        "n_training_runs": len(training),
        "n_h1_runs": len(h1),
        "datasets": sorted({r["dataset"] for r in training}),
        "devices": sorted({r.get("device") for r in training}),
        "gpu_models": sorted({r.get("gpu_model") for r in training if r.get("gpu_model")}),
        "training_records": [
            {k: r.get(k) for k in ("run_id", "dataset", "device", "window", "train_samples",
                                   "val_samples", "calib_samples", "n_features",
                                   "test_accessed", "training_seconds", "fpr_non_inferiority_status",
                                   "experiment_authorisation")}
            for r in training
        ],
        "h1_records": h1,
    }
    atomic_write_json(PREREG / "summary.json", summary)
    print(json.dumps({k: summary[k] for k in ("n_training_runs", "n_h1_runs", "datasets",
                                              "devices")}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
