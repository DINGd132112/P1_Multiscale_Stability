"""Run the frozen H1 stability test on the Fit split for PREREG-06 stage 1."""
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
    ap.add_argument("--datasets", nargs="+", default=["msl"])
    args = ap.parse_args()
    for dataset in args.datasets:
        payload = run_h1(dataset)
        result = payload["result"]
        print(json.dumps({
            "dataset": dataset, "seconds": payload["seconds"],
            "status": result.get("status"), "p": result.get("empirical_p"),
            "denominator": result.get("p_value_denominator"),
            "effective": result.get("n_permutations_effective"),
            "failed": result.get("n_permutations_failed"),
            "observed": (result.get("observed") or {}).get("mean_spearman"),
        }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
