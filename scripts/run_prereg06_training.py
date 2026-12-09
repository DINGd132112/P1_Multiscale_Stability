"""Run the PREREG-06 stage-1 training pipeline on Fit/Val/Calib (never Test)."""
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
    ap.add_argument("--datasets", nargs="+", default=["swat", "psm", "msl"])
    ap.add_argument("--window", type=int, default=128)
    ap.add_argument("--device", default="cuda")
    ap.add_argument("--batch-size", type=int, default=2048)
    ap.add_argument("--out-root", default=None)
    args = ap.parse_args()
    out_root = Path(args.out_root) if args.out_root else None
    records = []
    for dataset in args.datasets:
        record = run_dataset(dataset, window=args.window, device=args.device,
                             batch_size=args.batch_size, out_root=out_root)
        records.append({k: record[k] for k in (
            "run_id", "dataset", "device", "gpu_model", "train_samples", "val_samples",
            "calib_samples", "test_accessed", "training_seconds", "checkpoint_path")})
        print(json.dumps(records[-1], ensure_ascii=False))
    print(json.dumps({"n_runs": len(records), "stage": "PREREG-06 stage 1"}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
