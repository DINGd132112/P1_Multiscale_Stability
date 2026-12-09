"""PREREG-08 / W4.3: independent recomputation of the five 90/10 training runs.

Checks per run (Calibration is the only normal score split under the frozen protocol):

* GPU B2 scores vs a fresh CPU scoring of the saved reference on C alibration rows;
* diagnostics recomputation (finite counts, mean, q99) for A2 / B2 / D1 / E;
* model-group completeness (the frozen 19 groups) and D/E five-seed presence;
* multiscale B2 scores finite and H3/H4 fusion recomputed from stored component scores;
* training-only scope and ``test_accessed=false``.

Outputs: ``results/prereg08/recompute/<run_id>.json`` and ``recompute_summary.json``.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.common.runctx import atomic_write_json  # noqa: E402
from src.data.dataset import prepare_dataset  # noqa: E402
from src.training.governance import assert_run_is_training_only  # noqa: E402
from src.training.pipeline import EqualRankFusion  # noqa: E402
from src.training.recompute import crosscheck_b2_cpu  # noqa: E402

EXPECTED_GROUPS = {"A1", "A2", "A_cap", "B1", "B2", "C1", "C2", "D1", "D2", "D3", "D4",
                   "D4p", "E", "B2_w32", "B2_w512", "B2_w128", "H3_joint_32_512",
                   "H4_joint_32_128_512", "H4_joint_32_512"}


def fusion_recompute(scores, comps):
    calib = [np.asarray(scores[f"{c}__calib"], dtype=np.float64) for c in comps]
    fus = EqualRankFusion().fit(calib)
    return fus.score(calib)


def check_fusion(scores, stored_key, comps) -> dict:
    stored = np.asarray(scores[stored_key], dtype=np.float64)
    recomputed = fusion_recompute(scores, comps)
    fin = np.isfinite(stored) & np.isfinite(recomputed)
    if fin.sum() == 0:
        return {"status": "NO_FINITE", "n_compared": 0}
    diff = np.abs(stored[fin] - recomputed[fin])
    return {"status": "OK", "n_compared": int(fin.sum()),
            "max_abs_diff": float(np.max(diff)),
            "median_abs_diff": float(np.median(diff))}


def main() -> int:
    out_dir = ROOT / "results/prereg08/recompute"
    out_dir.mkdir(parents=True, exist_ok=True)
    reports = []
    for run in sorted((ROOT / "results/runs").glob("prereg08_*")):
        run_json = run / "run.json"
        if not run_json.is_file():
            continue
        rec = json.loads(run_json.read_text(encoding="utf-8"))
        assert_run_is_training_only(rec)
        scores = np.load(run / "scores.npz")
        refs = np.load(run / "references.npz")
        diag_saved = json.loads((run / "diagnostics.json").read_text(encoding="utf-8"))
        bundle = prepare_dataset(rec["dataset"], verbose=False)

        checks: dict = {}
        if "B2__calib" in scores and "G_ref" in refs:
            checks["b2_gpu_cpu_calib"] = crosscheck_b2_cpu(
                bundle.X_calib, refs["G_ref"], scores["B2__calib"],
                int(rec.get("window", 128)), n=1500)
        stats_ok = {}
        for group in ("A2", "B2", "D1", "E"):
            key = f"{group}__calib"
            if key not in scores:
                continue
            a = np.asarray(scores[key], dtype=np.float64)
            fin = a[np.isfinite(a)]
            saved = diag_saved.get(group, {}).get("calib") or {}
            if not saved:
                continue
            stats_ok[group] = {
                "n_finite_match": fin.size == int(saved.get("n_finite", -1)),
                "mean_abs_diff": abs(float(fin.mean()) - float(saved.get("mean", 0.0))),
                "q99_abs_diff": abs(float(np.quantile(fin, 0.99))
                                    - float(saved.get("q99", 0.0))),
            }
        checks["diagnostics_recompute_calib"] = stats_ok
        groups = set(rec.get("groups") or [])
        checks["group_completeness"] = {
            "n_groups": len(groups), "missing": sorted(EXPECTED_GROUPS - groups),
            "pass": EXPECTED_GROUPS <= groups,
        }
        checks["control_seeds"] = {"seeds": rec.get("control_seeds"),
                                   "pass": rec.get("control_seeds") == [42, 43, 44, 45, 46]}
        checks["multiscale_recompute"] = {
            name: check_fusion(scores, f"{name}__calib", comps)
            for name, comps in (
                ("C1", ("A2", "B1")), ("C2", ("A2", "B2")),
                ("H3_joint_32_512", ("B2_w32", "B2_w512")),
                ("H4_joint_32_128_512", ("B2_w32", "B2_w128", "B2_w512")),
            ) if f"{name}__calib" in scores
        }
        b2 = checks.get("b2_gpu_cpu_calib") or {}
        report = {
            "run_id": rec["run_id"], "dataset": rec["dataset"],
            "split_id": rec.get("split_id"), "test_accessed": rec.get("test_accessed"),
            "fit_rows": rec.get("fit_rows"), "calibration_rows": rec.get("calibration_rows"),
            "checks": checks,
            "pass": bool(
                b2.get("status") == "OK" and b2.get("max_abs_diff", 1.0) < 1e-4
                and checks["group_completeness"]["pass"]
                and checks["control_seeds"]["pass"]
                and all(v["n_finite_match"] for v in stats_ok.values())
                and all(v.get("max_abs_diff", 1.0) < 1e-9
                        for v in checks["multiscale_recompute"].values())
                and rec.get("test_accessed") is False
                and rec.get("split_id") == "FB_v1.1_90_10"),
        }
        atomic_write_json(out_dir / f"{rec['run_id']}.json", report)
        reports.append(report)
        print(json.dumps({"run_id": report["run_id"], "dataset": report["dataset"],
                          "b2_max_abs_diff": b2.get("max_abs_diff"),
                          "fusion_max_abs_diff": {
                              k: v.get("max_abs_diff")
                              for k, v in checks["multiscale_recompute"].items()},
                          "pass": report["pass"]}, ensure_ascii=False))
    summary = {
        "phase": "PREREG-08", "n_runs": len(reports),
        "all_pass": bool(reports) and all(r["pass"] for r in reports),
        "reports": [r["run_id"] for r in reports],
        "max_b2_gpu_cpu_abs_diff": max(
            [(r["checks"]["b2_gpu_cpu_calib"] or {}).get("max_abs_diff") or 0.0
             for r in reports], default=0.0),
    }
    atomic_write_json(ROOT / "results/prereg08/recompute_summary.json", summary)
    print(json.dumps(summary, ensure_ascii=False))
    return 0 if summary["all_pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
