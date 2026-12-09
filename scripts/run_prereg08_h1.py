"""PREREG-08: serial frozen H1 on the protocol 90% Fit split."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.training.h1 import run_h1  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--datasets", nargs="+", default=["swat", "psm", "msl", "smap"])
    ap.add_argument("--run-prefix", default="prereg08_h1")
    args = ap.parse_args()
    for dataset in args.datasets:
        payload = run_h1(dataset, run_prefix=args.run_prefix)
        result = payload["result"]
        print(json.dumps({
            "dataset": dataset, "run_id": payload["run_id"],
            "split_id": payload["split_id"], "n_fit": payload["n_fit"],
            "seconds": payload["seconds"],
            "status": result.get("status"), "p": result.get("empirical_p"),
            "denominator": result.get("p_value_denominator"),
            "effective": result.get("n_permutations_effective"),
            "failed": result.get("n_permutations_failed"),
            "observed": (result.get("observed") or {}).get("mean_spearman"),
            "block_len": result.get("block_len"),
            "input_fit_sha256": payload["input_fit_sha256"][:16],
            "shift_table_sha256": payload["shift_table_sha256"][:16],
        }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
