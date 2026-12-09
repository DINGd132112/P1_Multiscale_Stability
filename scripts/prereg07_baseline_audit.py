"""PREREG-07 W0: re-audit the PREREG-06 baseline without retraining or overwriting it."""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.common.paths import RESULTS, ensure_dir  # noqa: E402
from src.common.runctx import atomic_write_json  # noqa: E402
from src.protocol import get, load_protocol  # noqa: E402

OUT = RESULTS / "prereg07"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(8 * 1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    ensure_dir(OUT)
    doc = load_protocol(verify=True)
    acceptance = json.loads((RESULTS / "prereg06/acceptance.json").read_text(encoding="utf-8"))
    runs = []
    for run in sorted((RESULTS / "runs").glob("prereg06_*")):
        rj = run / "run.json"
        if not rj.is_file():
            continue
        rec = json.loads(rj.read_text(encoding="utf-8"))
        files = {}
        for name in ("scores.npz", "references.npz", "fit_coefficients.npz",
                     "diagnostics.json", "run.json"):
            p = run / name
            files[name] = {"exists": p.is_file(),
                           "size": int(p.stat().st_size) if p.is_file() else None,
                           "sha256": sha256_file(p) if p.is_file() else None}
        runs.append({
            "run_id": rec["run_id"], "dataset": rec["dataset"], "device": rec.get("device"),
            "gpu_model": rec.get("gpu_model"), "test_accessed": rec.get("test_accessed"),
            "run_scope": rec.get("run_scope"),
            "protocol_version": rec.get("protocol_version"),
            "protocol_hash": rec.get("protocol_hash"),
            "git_commit": rec.get("git_commit"),
            "train_samples": rec.get("train_samples"),
            "val_samples": rec.get("val_samples"),
            "calib_samples": rec.get("calib_samples"),
            "files": files,
            "files_all_present": all(v["exists"] for v in files.values()),
        })
    docs = [
        "docs/PREREG_06_TRAINING_READINESS.md", "docs/PREREG_06_MODEL_IMPLEMENTATION.md",
        "docs/PREREG_06_TRAINING_REPORT.md", "docs/PREREG_06_EXPERIMENT_RESULTS.md",
        "docs/PREREG_06_FAILURE_ANALYSIS.md", "docs/PREREG_06_ACCEPTANCE_REPORT.md",
        "docs/PREREG_06_FINAL_FREEZE_DECISION.md",
    ]
    payload = {
        "phase": "PREREG-07 W0",
        "prereg06_acceptance_status": acceptance.get("status"),
        "prereg06_gates": {g["gate"]: g["status"] for g in acceptance.get("gates", [])},
        "current_protocol_version": get(doc, "protocol.protocol_version"),
        "current_protocol_hash": get(doc, "protocol.protocol_hash"),
        "n_prereg06_runs": len(runs),
        "datasets": sorted(r["dataset"] for r in runs),
        "all_devices_cuda": all(r["device"] == "cuda" for r in runs),
        "all_test_accessed_false": all(r["test_accessed"] is False for r in runs),
        "all_files_present": all(r["files_all_present"] for r in runs),
        "all_protocol_hashes": sorted({r["protocol_hash"] for r in runs}),
        "runs": runs,
        "docs": {d: (ROOT / d).is_file() for d in docs},
        "preserved": True,
    }
    atomic_write_json(OUT / "prereg06_reaudit.json", payload)
    print(json.dumps({k: payload[k] for k in (
        "n_prereg06_runs", "datasets", "all_devices_cuda", "all_test_accessed_false",
        "all_files_present", "all_protocol_hashes")}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
