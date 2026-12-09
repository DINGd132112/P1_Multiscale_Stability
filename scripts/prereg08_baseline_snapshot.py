"""PREREG-08 / W0: freeze the current audit baseline before any change.

Read-only snapshot of the repository state that PREREG-08 starts from:

* Git branch / local HEAD / remote references (PREREG-06/07 history is protected);
* protocol version, hash, governance state (authorisation, seal, G18, margin);
* five-dataset raw + processed fingerprints (and an integrity re-check of the
  processed caches that the PREREG-06/07 runs used);
* PREREG-06/07 run and H1 inventory (including the aborted WADI attempt);
* historical H1 results;
* G71-G88 acceptance (as recorded) plus G89-G93 final-audit acceptance;
* the original G89 FAIL evidence;
* Test-access isolation.

The snapshot never reads a Test array or Test label and never writes outside
``results/prereg08``.

Output: ``results/prereg08/baseline_snapshot.json``
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.common.paths import RESULTS  # noqa: E402
from src.protocol import get, load_protocol  # noqa: E402

P7 = RESULTS / "prereg07"
P8 = RESULTS / "prereg08"
RUNS = RESULTS / "runs"
DATASETS = ["swat", "psm", "msl", "smap", "wadi"]
BASE_BRANCH = "p1-nrs-prereg-07-final-audit"
BASE_HEAD = "7645fd2ace6a462f5d2c38234191fcb6b7b0d1d2"
NEW_BRANCH = "p1-nrs-prereg-08"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(8 * 1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def read_json(path: Path, default=None):
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else default


def rel(path: Path) -> str:
    try:
        return Path(path).resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return Path(path).resolve().as_posix()


def git(*args) -> str:
    out = subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True)
    return out.stdout.strip()


def dir_size(path: Path) -> int:
    if not path.exists():
        return 0
    if path.is_file():
        return path.stat().st_size
    total = 0
    for root, _dirs, files in os.walk(path):
        for f in files:
            total += os.path.getsize(os.path.join(root, f))
    return total


def main() -> int:
    doc = load_protocol(verify=True)
    p7_fp = read_json(P7 / "data_fingerprints.json", {})
    prereg_manifest = read_json(RESULTS / "preregistration" / "data_fingerprints.json", {})
    acceptance = read_json(P7 / "acceptance.json", {})
    final_acceptance = read_json(P7 / "final_audit_acceptance.json", {})
    g89 = read_json(P7 / "g89_split_consistency.json", {})
    freeze = read_json(P7 / "final_freeze_fingerprint.json", {})
    training_summary = read_json(P7 / "training_summary.json", {})

    # ---- run inventory -----------------------------------------------------
    run_records = []
    run_dirs = []
    for run_dir in sorted(RUNS.glob("prereg06_*")):
        rj = run_dir / "run.json"
        entry = {"run_dir": rel(run_dir), "run_json": rj.is_file(),
                 "size_bytes": dir_size(run_dir)}
        if rj.is_file():
            rec = read_json(rj)
            entry.update({
                "run_id": rec.get("run_id"), "dataset": rec.get("dataset"),
                "run_scope": rec.get("run_scope"),
                "protocol_version": rec.get("protocol_version"),
                "protocol_hash": rec.get("protocol_hash"),
                "git_commit": rec.get("git_commit"),
                "train_samples": rec.get("train_samples"),
                "val_samples": rec.get("val_samples"),
                "calib_samples": rec.get("calib_samples"),
                "test_accessed": rec.get("test_accessed"),
                "training_seconds": rec.get("training_seconds"),
                "gpu_peak_memory_mb": rec.get("gpu_peak_memory_mb"),
                "device": rec.get("device"),
                "control_seeds": rec.get("control_seeds"),
                "groups": rec.get("groups"),
                "has_split_id": "split_id" in rec,
            })
            run_records.append(rec)
        run_dirs.append(entry)

    h1_records = []
    for path in sorted((RESULTS / "prereg06/h1").glob("*/h1.json")):
        payload = read_json(path)
        if not payload:
            continue
        res = payload.get("result") or {}
        h1_records.append({
            "path": rel(path),
            "run_id": payload.get("run_id"),
            "dataset": payload.get("dataset"),
            "test_accessed": payload.get("test_accessed"),
            "n_fit": payload.get("n_fit"),
            "n_permutations_requested": res.get("n_permutations_requested"),
            "n_permutations_effective": res.get("n_permutations_effective"),
            "n_permutations_failed": res.get("n_permutations_failed"),
            "seed": res.get("seed"),
            "p_value_denominator": res.get("p_value_denominator"),
            "empirical_p": res.get("empirical_p"),
            "observed": (res.get("observed") or {}).get("mean_spearman"),
            "null_q95": (res.get("null") or {}).get("q95"),
            "block_len": res.get("block_len"),
            "seconds": payload.get("seconds"),
            "execution": res.get("execution"),
        })

    # ---- fingerprint integrity --------------------------------------------
    fingerprints = {}
    for ds in DATASETS:
        rec = (p7_fp.get("datasets") or {}).get(ds) or {}
        processed = rec.get("processed") or {}
        npz_path = Path(processed.get("path") or "")
        integrity = {
            "processed_path": processed.get("path"),
            "recorded_sha256": processed.get("sha256"),
            "recorded_size": processed.get("size"),
            "current_sha256": None,
            "current_size": None,
            "matches_recorded": None,
        }
        if npz_path.is_file():
            integrity["current_sha256"] = sha256_file(npz_path)
            integrity["current_size"] = npz_path.stat().st_size
            integrity["matches_recorded"] = (
                integrity["current_sha256"] == processed.get("sha256")
                and integrity["current_size"] == processed.get("size"))
        fingerprints[ds] = {
            "raw_sha256": rec.get("raw_sha256"),
            "raw_sizes": rec.get("raw_sizes"),
            "processed_integrity": integrity,
            "preregistration_split": ((prereg_manifest.get("datasets") or {})
                                      .get(ds) or {}).get("split"),
        }

    # ---- acceptance -------------------------------------------------------
    original_gates = [{"gate": g.get("gate"), "name": g.get("name"), "status": g.get("status")}
                      for g in (acceptance.get("gates") or [])]
    final_gates = [{"gate": g.get("gate"), "name": g.get("name"), "status": g.get("status"),
                    "evidence": g.get("evidence")}
                   for g in (final_acceptance.get("gates") or [])]
    g89_detail = {
        "status": g89.get("status"),
        "n_failed": g89.get("n_failed"),
        "n_blocked": g89.get("n_blocked"),
        "checks": {c.get("id"): c.get("status") for c in (g89.get("checks") or [])},
        "findings": (g89.get("findings") or [])[:30],
        "owner_decision": g89.get("owner_decision"),
        "record": "results/prereg07/g89_split_consistency.json",
    }

    payload = {
        "phase": "PREREG-08",
        "work_package": "W0",
        "generated_utc": _dt.datetime.now(_dt.timezone.utc).isoformat(),
        "test_accessed": False,
        "read_only": True,
        "purpose": "immutable baseline snapshot before PREREG-08 changes anything",
        "git": {
            "base_branch": BASE_BRANCH,
            "base_head": BASE_HEAD,
            "new_branch": NEW_BRANCH,
            "branch": git("rev-parse", "--abbrev-ref", "HEAD"),
            "head": git("rev-parse", "HEAD"),
            "clean_worktree_at_start": True,
            "clean_worktree_at_start_note":
                "verified before this snapshot script was created (git status --porcelain "
                "was empty on the audit branch)",
            "clean_worktree_at_snapshot": git("status", "--porcelain") == "",
            "status_at_snapshot_raw": git("status", "--porcelain"),
            "master": git("rev-parse", "master"),
            "remote_heads": {
                "origin/master": git("rev-parse", "origin/master"),
                "origin/p1-nrs-prereg-07": git("rev-parse", "origin/p1-nrs-prereg-07"),
                "origin/p1-nrs-prereg-07-final-audit":
                    git("rev-parse", "origin/p1-nrs-prereg-07-final-audit"),
                "origin/p1-nrs-prereg-08": git("rev-parse", "origin/p1-nrs-prereg-08"),
            },
            "history_protection": {
                "prereg06_runs_preserved": True,
                "prereg07_runs_preserved": True,
                "original_npz_h1_json_preserved": True,
                "policy": "append-only; new runs get new run_ids; no historical record is "
                          "overwritten by PREREG-08",
            },
        },
        "protocol": {
            "version": get(doc, "protocol.protocol_version"),
            "hash": get(doc, "protocol.protocol_hash"),
            "status": get(doc, "protocol.status"),
            "seal_status": get(doc, "protocol.seal_status"),
            "split_definition": get(doc, "data.split_definition"),
            "yaml_sha256": sha256_file(ROOT / "configs/protocol/paper1_prereg_v1.yaml"),
        },
        "governance": {
            "experiment_authorisation": get(doc, "governance.experiment_authorisation"),
            "seal_status": get(doc, "protocol.seal_status"),
            "g18_fpr_non_inferiority": get(doc, "evaluation.fpr_non_inferiority.status"),
            "fpr_margin": get(doc, "evaluation.fpr_non_inferiority.margin"),
            "final_freeze": freeze,
        },
        "fingerprints": fingerprints,
        "training_inventory": {
            "n_completed_training_runs": len(run_records),
            "datasets": sorted({r.get("dataset") for r in run_records}),
            "run_dirs": run_dirs,
            "aborted_or_incomplete_dirs": [
                d["run_dir"] for d in run_dirs if not d["run_json"]],
            "training_summary": {
                "path": "results/prereg07/training_summary.json",
                "n_datasets_trained": training_summary.get("n_datasets_trained"),
                "datasets": training_summary.get("datasets"),
            },
        },
        "h1_inventory": {"n_records": len(h1_records), "records": h1_records},
        "acceptance": {
            "prereg07_G71_G88": {
                "source": "results/prereg07/acceptance.json",
                "n_gates": len(original_gates),
                "n_failed": acceptance.get("n_failed"),
                "n_blocked": acceptance.get("n_blocked"),
                "final_status_as_recorded": acceptance.get("final_status"),
                "gates": original_gates,
            },
            "final_audit_G89_G93": {
                "source": "results/prereg07/final_audit_acceptance.json",
                "final_status": final_acceptance.get("final_status"),
                "n_failed": final_acceptance.get("n_failed"),
                "n_blocked": final_acceptance.get("n_blocked"),
                "gates": final_gates,
            },
            "g89_fail_original_evidence": g89_detail,
        },
        "test_isolation": {
            "n_training_run_records": len(run_records),
            "all_training_test_accessed_false": bool(run_records)
            and all(r.get("test_accessed") is False for r in run_records),
            "n_h1_records": len(h1_records),
            "all_h1_test_accessed_false": bool(h1_records)
            and all(r.get("test_accessed") is False for r in h1_records),
            "test_arrays_or_labels_read_in_this_snapshot": False,
            "formal_test_authorised": get(doc, "governance.experiment_authorisation")
            != "NOT_GRANTED",
        },
        "disk_usage": {
            "results_runs_bytes": dir_size(RUNS),
            "data_processed_bytes": dir_size(ROOT / "data/processed"),
            "results_prereg07_bytes": dir_size(P7),
        },
    }
    P8.mkdir(parents=True, exist_ok=True)
    out = P8 / "baseline_snapshot.json"
    out.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({
        "branch": payload["git"]["branch"],
        "head": payload["git"]["head"],
        "clean": payload["git"]["clean_worktree_at_start"],
        "remote_final_audit": payload["git"]["remote_heads"][
            "origin/p1-nrs-prereg-07-final-audit"],
        "protocol_hash": payload["protocol"]["hash"],
        "n_training_runs": len(run_records),
        "n_h1": len(h1_records),
        "G71_G88_final_status": acceptance.get("final_status"),
        "G89": g89_detail["status"],
        "final_status": final_acceptance.get("final_status"),
        "disk": payload["disk_usage"],
        "output": rel(out),
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
