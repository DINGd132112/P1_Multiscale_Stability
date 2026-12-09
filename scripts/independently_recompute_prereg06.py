"""Independent recomputation for PREREG-06 training runs (GPU vs CPU B2 cross-check)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.data.dataset import prepare_dataset  # noqa: E402
from src.common.runctx import atomic_write_json  # noqa: E402
from src.training.governance import assert_run_is_training_only  # noqa: E402
from src.training.recompute import crosscheck_b2_cpu  # noqa: E402


def main() -> int:
    runs = sorted((ROOT / "results/runs").glob("prereg06_*"))
    out_dir = ROOT / "results/prereg06/recompute"
    out_dir.mkdir(parents=True, exist_ok=True)
    reports = []
    for run in runs:
        run_json = run / "run.json"
        if not run_json.is_file():
            continue
        rec = json.loads(run_json.read_text(encoding="utf-8"))
        assert_run_is_training_only(rec)
        scores = np.load(run / "scores.npz")
        refs = np.load(run / "references.npz")
        bundle = prepare_dataset(rec["dataset"], verbose=False)
        checks = {}
        if "B2__val" in scores:
            checks["b2_gpu_cpu"] = crosscheck_b2_cpu(
                bundle.X_val, refs["G_ref"], scores["B2__val"], int(rec["window"]), n=1500)
        diag = json.loads((run / "diagnostics.json").read_text(encoding="utf-8"))
        recomputed = {}
        for group in ("A2", "B2", "D1", "E"):
            key = f"{group}__val"
            if key not in scores:
                continue
            a = scores[key]
            fin = a[np.isfinite(a)]
            saved = diag[group]["val"]
            recomputed[group] = {
                "n_finite_match": int(fin.size) == int(saved["n_finite"]),
                "mean_abs_diff": abs(float(fin.mean()) - float(saved["mean"])),
                "q99_abs_diff": abs(float(np.quantile(fin, 0.99)) - float(saved["q99"])),
            }
        report = {
            "run_id": rec["run_id"], "dataset": rec["dataset"],
            "test_accessed": rec["test_accessed"], "run_scope": rec["run_scope"],
            "b2_gpu_cpu": checks.get("b2_gpu_cpu"),
            "diagnostics_recompute": recomputed,
            "pass": bool(
                (checks.get("b2_gpu_cpu") or {}).get("max_abs_diff", 1.0) < 1e-4
                and all(v["n_finite_match"] for v in recomputed.values())
                and rec["test_accessed"] is False),
        }
        atomic_write_json(out_dir / f"{rec['run_id']}.json", report)
        reports.append(report)
        print(json.dumps({k: report[k] for k in ("run_id", "dataset", "b2_gpu_cpu", "pass")},
                         ensure_ascii=False))
    atomic_write_json(ROOT / "results/prereg06/recompute_summary.json",
                      {"n_runs": len(reports), "all_pass": all(r["pass"] for r in reports),
                       "reports": [r["run_id"] for r in reports]})
    return 0 if all(r["pass"] for r in reports) and reports else 1


if __name__ == "__main__":
    raise SystemExit(main())
