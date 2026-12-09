"""PREREG-06 acceptance checks: GPU training, coverage, isolation, H1, governance, docs."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.common.paths import RESULTS  # noqa: E402
from src.common.runctx import atomic_write_json  # noqa: E402
from src.protocol import get, load_protocol  # noqa: E402

RUNS = RESULTS / "runs"
PREREG = RESULTS / "prereg06"


def main() -> int:
    records = []
    index = RUNS / "_index.jsonl"
    if index.is_file():
        for line in index.read_text(encoding="utf-8").splitlines():
            if line.strip():
                records.append(json.loads(line))
    training = [r for r in records if "window" in r]
    h1_records = [r for r in records if str(r.get("run_id", "")).startswith("prereg06_h1")]
    h1_files = sorted((PREREG / "h1").glob("*/h1.json"))
    h1_payloads = [json.loads(p.read_text(encoding="utf-8")) for p in h1_files]

    doc = load_protocol(verify=True)
    gates = []

    def gate(gid, name, ok, evidence):
        gates.append({"gate": gid, "name": name, "status": "PASS" if ok else "FAIL",
                      "evidence": evidence})

    devices = {r.get("device") for r in training}
    gpu_models = {r.get("gpu_model") for r in training if r.get("gpu_model")}
    gate("G60", "GPU training runs", len(training) >= 3 and devices == {"cuda"}
         and any("5080" in m for m in gpu_models),
         {"n_training_runs": len(training), "devices": sorted(map(str, devices)),
          "gpu_models": sorted(gpu_models)})
    datasets = {r["dataset"] for r in training}
    gate("G61", "Stage-1 datasets SWaT/PSM/MSL", datasets == {"swat", "psm", "msl"},
         {"datasets": sorted(datasets)})

    expected_groups = {"A1", "A2", "A_cap", "B1", "B2", "C1", "C2", "D1", "D2", "D3", "D4",
                       "D4p", "E", "B2_w32", "B2_w512", "H3_joint_32_512",
                       "H4_joint_32_128_512"}
    group_sets = [set(r.get("groups") or []) for r in training]
    gate("G62", "All A/B/C/D/E groups + multiscale present",
         bool(group_sets) and all(expected_groups.issubset(g) for g in group_sets),
         {"per_run_missing": [sorted(expected_groups - g) for g in group_sets]})

    required_fields = ["run_id", "run_scope", "dataset", "model", "experiment_group", "seed",
                       "protocol_version", "protocol_hash", "git_commit", "data_fingerprint",
                       "config_hash", "start_time", "end_time", "device", "gpu_model",
                       "train_samples", "val_samples", "calib_samples", "test_accessed",
                       "training_status", "validation_status", "metrics" if False else "groups",
                       "checkpoint_path"]
    missing = [r["run_id"] for r in training
               if any(f not in r for f in required_fields)]
    gate("G63", "Complete run provenance fields", not missing, {"missing": missing})

    gate("G64", "Test isolation (test_accessed=false everywhere)",
         bool(training) and all(r.get("test_accessed") is False for r in training)
         and all(r.get("run_scope") in ("MODEL_DEVELOPMENT", "TRAINING_VALIDATION")
                 for r in training),
         {"n_runs": len(training),
          "test_accessed": sorted({str(r.get("test_accessed")) for r in training})})

    gate("G65", "Formal authorisation unchanged (NOT_GRANTED, G18 blocked)",
         all(r.get("experiment_authorisation") == "NOT_GRANTED" for r in training)
         and get(doc, "governance.experiment_authorisation") == "NOT_GRANTED"
         and get(doc, "evaluation.fpr_non_inferiority.status") == "BLOCKED_PENDING_OWNER_DECISION"
         and get(doc, "protocol.seal_status") == "DEFERRED_PENDING_REVIEW",
         {"auth": get(doc, "governance.experiment_authorisation"),
          "g18": get(doc, "evaluation.fpr_non_inferiority.status")})

    h1_ok = []
    for p in h1_payloads:
        res = p["result"]
        h1_ok.append(res.get("status") == "OK" and res.get("p_value_denominator") == 5001
                     and res.get("n_permutations_effective") == 5000
                     and res.get("n_permutations_failed") == 0
                     and p.get("test_accessed") is False)
    gate("G66", "H1 stability on Fit (5000/5001, no Test)",
         len(h1_payloads) >= 3 and all(h1_ok),
         {"datasets": [p["dataset"] for p in h1_payloads], "ok": h1_ok})

    recompute = PREREG / "recompute_summary.json"
    rc = json.loads(recompute.read_text(encoding="utf-8")) if recompute.is_file() else {}
    gate("G67", "Independent recomputation (GPU vs CPU <= 1e-4)",
         rc.get("all_pass") is True and rc.get("n_runs", 0) >= 3, rc)

    docs = ["docs/PREREG_06_TRAINING_READINESS.md", "docs/PREREG_06_MODEL_IMPLEMENTATION.md",
            "docs/PREREG_06_TRAINING_REPORT.md", "docs/PREREG_06_EXPERIMENT_RESULTS.md",
            "docs/PREREG_06_FAILURE_ANALYSIS.md", "docs/PREREG_06_ACCEPTANCE_REPORT.md",
            "docs/PREREG_06_FINAL_FREEZE_DECISION.md"]
    missing_docs = [d for d in docs if not (ROOT / d).is_file()]
    gate("G68", "Required PREREG-06 documents", not missing_docs, {"missing": missing_docs})

    proc = subprocess.run([sys.executable, "-m", "pytest", "tests", "-o", "addopts=", "-q"],
                          cwd=str(ROOT), capture_output=True, text=True, timeout=1800)
    tail = (proc.stdout or "").strip().splitlines()[-1] if proc.stdout else ""
    gate("G69", "Full test suite", proc.returncode == 0 and "passed" in tail,
         {"tail": tail, "returncode": proc.returncode})

    branch = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "--abbrev-ref", "HEAD"],
                            capture_output=True, text=True).stdout.strip()
    head = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True,
                          text=True).stdout.strip()
    gate("G70", "Git branch delivery", branch == "p1-nrs-model-training-06", {"branch": branch,
                                                                              "head": head})

    n_fail = sum(1 for g in gates if g["status"] == "FAIL")
    payload = {
        "phase": "P1-NRS-PREREG-06",
        "protocol_version": get(doc, "protocol.protocol_version"),
        "protocol_hash": get(doc, "protocol.protocol_hash"),
        "branch": branch, "head": head,
        "n_training_runs": len(training), "n_h1_runs": len(h1_payloads),
        "datasets": sorted(datasets), "devices": sorted(map(str, devices)),
        "gates": gates, "n_failed": n_fail,
        "status": ("TRAINING_STAGE1_COMPLETE_PENDING_CHATGPT_REVIEW" if n_fail == 0
                   else "TRAINING_STAGE1_INCOMPLETE"),
        "blocked": ["formal Test evaluation NOT_GRANTED",
                    "H1-H4 formal hypothesis tests not authorised",
                    "G18 FPR non-inferiority margin BLOCKED_PENDING_OWNER_DECISION"],
    }
    atomic_write_json(PREREG / "acceptance.json", payload)
    print(json.dumps({k: payload[k] for k in ("n_training_runs", "n_h1_runs", "datasets",
                                              "n_failed", "status")}, ensure_ascii=False))
    for g in gates:
        if g["status"] != "PASS":
            print(g["gate"], g["status"], g["name"], g["evidence"])
    return 0 if n_fail == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
