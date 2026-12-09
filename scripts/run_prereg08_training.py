"""PREREG-08: five-dataset training-stage runs on the frozen FB v1.1 90/10 split.

Every run uses only Fit (90%) and Calibration (10%); the frozen protocol has no development
split and the official Test split is never exposed.  Runs get ``prereg08_`` run ids and never
touch the PREREG-06/07 run directories.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.training.pipeline import run_dataset  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--datasets", nargs="+", default=["swat", "psm", "msl", "smap", "wadi"])
    ap.add_argument("--window", type=int, default=128)
    ap.add_argument("--device", default="cuda")
    ap.add_argument("--batch-size", type=int, default=2048)
    ap.add_argument("--out-root", default=None)
    ap.add_argument("--run-prefix", default="prereg08")
    args = ap.parse_args()
    out_root = Path(args.out_root) if args.out_root else None
    records = []
    for dataset in args.datasets:
        record = run_dataset(dataset, window=args.window, device=args.device,
                             batch_size=args.batch_size, out_root=out_root,
                             run_prefix=args.run_prefix)
        records.append({k: record[k] for k in (
            "run_id", "dataset", "device", "gpu_model", "split_id", "fit_rows",
            "calibration_rows", "val_rows", "test_rows", "val_samples", "test_accessed",
            "training_seconds", "checkpoint_path")})
        print(json.dumps(records[-1], ensure_ascii=False))
    print(json.dumps({"n_runs": len(records), "stage": "PREREG-08", "prefix": args.run_prefix},
                     ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
