"""PREREG-08: aggregate training and H1 summaries for the five 90/10 runs."""
from __future__ import annotations

import datetime as _dt
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

P8 = ROOT / "results" / "prereg08"
RUNS = ROOT / "results" / "runs"
DATASETS = ["swat", "psm", "msl", "smap", "wadi"]


def read_json(path: Path, default=None):
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else default


def main() -> int:
    training = {"phase": "PREREG-08", "generated_utc":
                _dt.datetime.now(_dt.timezone.utc).isoformat(),
                "split_id": "FB_v1.1_90_10", "datasets": {}, "test_accessed": False}
    for ds in DATASETS:
        for run_dir in sorted(RUNS.glob(f"prereg08_{ds}_w128__*"), reverse=True):
            rj = run_dir / "run.json"
            if not rj.is_file():
                continue
            rec = read_json(rj)
            training["datasets"][ds] = {
                "run_id": rec["run_id"], "device": rec["device"],
                "gpu_model": rec["gpu_model"], "cuda_version": rec["cuda_version"],
                "torch_version": rec["torch_version"],
                "split_id": rec["split_id"], "fit_rows": rec["fit_rows"],
                "calibration_rows": rec["calibration_rows"], "val_rows": rec["val_rows"],
                "test_rows": rec["test_rows"], "test_accessed": rec["test_accessed"],
                "training_seconds": rec["training_seconds"],
                "gpu_peak_memory_mb": rec.get("gpu_peak_memory_mb"),
                "n_groups": len(rec.get("groups") or []),
                "control_seeds": rec.get("control_seeds"),
                "protocol_hash": rec["protocol_hash"], "git_commit": rec["git_commit"],
                "data_sha256": rec.get("data_sha256"),
            }
            break
    training["n_datasets_trained"] = len(training["datasets"])
    training["all_splits_ok"] = all(
        v["split_id"] == "FB_v1.1_90_10" and v["val_rows"] == 0
        and v["test_accessed"] is False for v in training["datasets"].values())
    (P8 / "training_summary.json").write_text(
        json.dumps(training, indent=2, ensure_ascii=False), encoding="utf-8")

    h1 = {"phase": "PREREG-08", "generated_utc": training["generated_utc"],
          "datasets": {}, "test_accessed": False}
    for path in sorted((P8 / "h1").glob("*/h1.json"), reverse=True):
        payload = read_json(path)
        ds = payload.get("dataset")
        if ds in h1["datasets"]:
            continue
        res = payload.get("result") or {}
        h1["datasets"][ds] = {
            "run_id": payload["run_id"], "split_id": payload.get("split_id"),
            "n_fit": payload.get("n_fit"),
            "status": res.get("status"), "empirical_p": res.get("empirical_p"),
            "observed": (res.get("observed") or {}).get("mean_spearman"),
            "null_q95": (res.get("null") or {}).get("q95"),
            "block_len": res.get("block_len"),
            "n_permutations_effective": res.get("n_permutations_effective"),
            "n_permutations_failed": res.get("n_permutations_failed"),
            "p_value_denominator": res.get("p_value_denominator"),
            "seed": res.get("seed"), "seconds": payload.get("seconds"),
            "execution": res.get("execution"),
            "input_fit_sha256": payload.get("input_fit_sha256"),
            "shift_table_sha256": payload.get("shift_table_sha256"),
            "test_accessed": payload.get("test_accessed"),
        }
    h1["n_datasets"] = len(h1["datasets"])
    h1["all_ok"] = bool(h1["datasets"]) and all(
        v["status"] == "OK" and v["n_permutations_effective"] == 5000
        and v["n_permutations_failed"] == 0 and v["p_value_denominator"] == 5001
        and v["test_accessed"] is False for v in h1["datasets"].values())
    (P8 / "h1_summary.json").write_text(
        json.dumps(h1, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({"training": training["n_datasets_trained"],
                      "training_all_splits_ok": training["all_splits_ok"],
                      "h1": h1["n_datasets"], "h1_all_ok": h1["all_ok"]},
                     ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
