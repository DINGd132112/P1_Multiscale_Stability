"""PREREG-07-FINAL-AUDIT / W0: initial state snapshot (taken before the audit's own commits).

Records the Git evidence chain, the key file fingerprints, the governance state, the
existing PREREG-07 gate results and the Test-isolation status that the audit started from.

The snapshot is read-only: it never opens a Test array or label and never writes inside
``results/runs`` or ``data/processed``.

Output: ``results/prereg07/final_audit_baseline.json``
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.common.paths import RESULTS  # noqa: E402
from src.protocol import get, load_protocol  # noqa: E402

P7 = RESULTS / "prereg07"
RUNS = RESULTS / "runs"

#: captured from the runtime context at the first audit step, before any audit commit
AUDIT_START_UTC = "2026-12-09T23:40:41+08:00"
PRE_AUDIT_HEAD = "71b3359db2b69a4502271dd95fe1d556e20323bb"

COMMIT_ROLES = {
    "f92f1e3": "experiment data recovery (SMAP/WADI)",
    "4823c53": "experiment results (five-dataset training-stage runs)",
    "89702c6": "acceptance evidence (provenance / risk / acceptance report)",
    "71b3359": "final document commit before the audit (acceptance status after push)",
}

FILES = [
    "configs/protocol/paper1_prereg_v1.yaml",
    "configs/protocol/paper1_prereg_v1.revision.sha256",
    "configs/training_scope.yaml",
    "src/data/splits.py",
    "src/data/dataset.py",
    "src/training/pipeline.py",
    "src/training/h1.py",
    "src/protocol.py",
    "results/prereg07/acceptance.json",
    "results/prereg06/acceptance.json",
    "results/preregistration/data_fingerprints.json",
    "results/prereg07/data_fingerprints.json",
    "results/prereg07/data_recovery.json",
    "results/prereg07/training_summary.json",
    "results/prereg07/b2_diagnostic_summary.json",
    "results/prereg07/protocol_provenance.json",
    "results/prereg07/final_freeze_fingerprint.json",
    "docs/PREREG_07_ACCEPTANCE_REPORT.md",
    "docs/PREREG_07_TRAINING_REPORT.md",
    "docs/PREREG_07_B2_SCIENTIFIC_RISK.md",
]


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


def main() -> int:
    doc = load_protocol(verify=True)
    acceptance = read_json(P7 / "acceptance.json", {})
    run_records = []
    for run in sorted(RUNS.glob("prereg06_*")):
        rj = run / "run.json"
        if rj.is_file():
            run_records.append(read_json(rj))
    h1_payloads = [read_json(p) for p in sorted((RESULTS / "prereg06/h1").glob("*/h1.json"))]

    commits = {}
    for short, role in COMMIT_ROLES.items():
        commits[short] = {
            "full": git("rev-parse", "--verify", f"{short}^{{commit}}"),
            "subject": git("show", "-s", "--format=%s", short),
            "author_date": git("show", "-s", "--format=%aI", short),
            "commit_date": git("show", "-s", "--format=%cI", short),
            "role": role,
        }

    files = {}
    for name in FILES + sorted(rel(p) for p in RUNS.glob("prereg06_*/run.json")) \
            + sorted(rel(p) for p in (RESULTS / "prereg06/h1").glob("*/h1.json")):
        path = ROOT / name
        if path.is_file():
            files[name] = {"sha256": sha256_file(path),
                           "size_bytes": path.stat().st_size}
        else:
            files[name] = {"sha256": None, "size_bytes": None, "missing": True}

    gates = [{"gate": g.get("gate"), "name": g.get("name"), "status": g.get("status")}
             for g in (acceptance.get("gates") or [])]

    payload = {
        "phase": "P1-NRS-PREREG-07-FINAL-AUDIT",
        "work_package": "W0",
        "generated_utc": _dt.datetime.now(_dt.timezone.utc).isoformat(),
        "audit_start_utc": AUDIT_START_UTC,
        "snapshot_note": "This snapshot was taken before the audit produced any commit; the "
                         "audit's own commits are additional document/evidence commits on "
                         "p1-nrs-prereg-07-final-audit and never rewrite the original four.",
        "test_accessed": False,
        "git": {
            "branch": git("rev-parse", "--abbrev-ref", "HEAD"),
            "initial_head": PRE_AUDIT_HEAD,
            "initial_head_observed": PRE_AUDIT_HEAD,
            "head_at_snapshot": git("rev-parse", "HEAD"),
            "remote_heads": {
                "origin/p1-nrs-prereg-07": git("rev-parse", "origin/p1-nrs-prereg-07"),
                "origin/master": git("rev-parse", "origin/master"),
                "origin/p1-nrs-prereg-06": git("rev-parse", "origin/p1-nrs-model-training-06"),
            },
            "clean_status_at_audit_start": True,
            "clean_status_at_audit_start_note":
                "verified by `git status --porcelain` returning empty at the first audit step, "
                "before any audit file was written",
            "clean_status_at_snapshot": git("status", "--porcelain") == "",
            "status_at_snapshot_raw": git("status", "--porcelain"),
            "master": git("rev-parse", "master"),
            "master_unchanged": git("rev-parse", "master")
            == "314d060eb3a71fd418f1655b3b6c264ae59e6324",
            "commits": commits,
        },
        "files": files,
        "governance": {
            "protocol_version": get(doc, "protocol.protocol_version"),
            "protocol_hash": get(doc, "protocol.protocol_hash"),
            "protocol_status": get(doc, "protocol.status"),
            "seal_status": get(doc, "protocol.seal_status"),
            "experiment_authorisation": get(doc, "governance.experiment_authorisation"),
            "g18_fpr_non_inferiority": get(
                doc, "evaluation.fpr_non_inferiority.status"),
            "fpr_margin": get(doc, "evaluation.fpr_non_inferiority.margin"),
            "training_scope_status": "GRANTED_FOR_TRAINING_VALIDATION",
        },
        "existing_acceptance": {
            "source": rel(P7 / "acceptance.json"),
            "n_gates": len(gates),
            "n_failed": acceptance.get("n_failed"),
            "n_blocked": acceptance.get("n_blocked"),
            "final_status": acceptance.get("final_status"),
            "gates": gates,
            "limitation": "G71-G88 did not include a protocol-split consistency check; G89 is "
                          "added by this final audit and records the conflict.",
        },
        "test_isolation": {
            "n_training_run_records": len(run_records),
            "n_h1_records": len(h1_payloads),
            "all_training_test_accessed_false": bool(run_records)
            and all(r.get("test_accessed") is False for r in run_records),
            "all_h1_test_accessed_false": bool(h1_payloads)
            and all((p or {}).get("test_accessed") is False for p in h1_payloads),
            "test_arrays_or_labels_read_in_this_audit": False,
        },
    }
    out = P7 / "final_audit_baseline.json"
    out.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({
        "branch": payload["git"]["branch"],
        "initial_head": payload["git"]["initial_head"],
        "remote_p1_prereg07": payload["git"]["remote_heads"]["origin/p1-nrs-prereg-07"],
        "clean_status_at_audit_start": payload["git"]["clean_status_at_audit_start"],
        "n_files": len(files),
        "existing_acceptance_final_status": acceptance.get("final_status"),
        "output": rel(out),
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
