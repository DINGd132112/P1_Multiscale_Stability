"""Build the PREREG-03 revision baseline (before v1.2.0 changes).

Records: branch/HEAD/origin, clean worktree, the v1.1.0 protocol hash in force, protected
evidence blob hashes, the five target-file hashes, absence of formal run records, governance.
Writes `results/preregistration/revision03_baseline.json`.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.common.paths import RESULTS, ensure_dir  # noqa: E402
from src.provenance import sha256_file  # noqa: E402

OUT = RESULTS / "preregistration" / "revision03_baseline.json"
TARGET_FILES = [
    "docs/PAPER1_RESEARCH_OBJECTIVES.md",
    "docs/EXPERIMENT_DESIGN.md",
    "docs/PAPER1_EXPERIMENT_PREREGISTRATION.md",
    "configs/protocol/paper1_prereg_v1.yaml",
    "docs/ACCEPTANCE_REPORT.md",
]
PROTECTED = [
    "docs/W1.7_CALIBRATION_TRANSFER_DIAGNOSIS.md",
    "docs/W1.7_PROTOCOL_RECOMMENDATION.md",
    "docs/W1.7_ACCEPTANCE.md",
    "results/audit/w17_g_synthesis.json",
]


def git(*args, timeout: int = 120) -> str:
    p = subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True,
                       timeout=timeout)
    return p.stdout.strip() if p.returncode == 0 else ""


def main() -> int:
    ensure_dir(OUT.parent)
    proto_path = ROOT / "configs" / "protocol" / "paper1_prereg_v1.yaml"
    sys.path.insert(0, str(ROOT / "scripts"))
    from src.protocol import compute_protocol_hash, load_yaml  # noqa: E402

    doc = load_yaml(proto_path)
    old_hash = compute_protocol_hash(doc)
    old_declared = doc["protocol"]["protocol_hash"]
    revision_file = ROOT / "configs" / "protocol" / "paper1_prereg_v1.revision.sha256"
    targets = {}
    for rel in TARGET_FILES:
        p = ROOT / rel
        targets[rel] = {"exists": p.is_file(),
                        "size": p.stat().st_size if p.is_file() else 0,
                        "git_blob": git("hash-object", rel) if p.is_file() else None,
                        "sha256": sha256_file(p) if p.is_file() else None}
    protected = {rel: {"git_blob": git("hash-object", rel),
                       "sha256": sha256_file(ROOT / rel)} for rel in PROTECTED}
    runs_dir = ROOT / "results" / "runs"
    formal = [str(p.relative_to(ROOT)) for p in runs_dir.rglob("*") if p.is_file()] \
        if runs_dir.exists() else []
    payload = {
        "phase": "P1-NRS-PREREG-03",
        "branch": git("rev-parse", "--abbrev-ref", "HEAD"),
        "head": git("rev-parse", "HEAD"),
        "origin_master": git("rev-parse", "origin/master"),
        "worktree_clean_at_start": git("status", "--porcelain") == "",
        "protocol_before": {
            "version": doc["protocol"]["protocol_version"],
            "declared_hash": old_declared,
            "computed_hash": old_hash,
            "status": doc["protocol"]["status"],
            "seal_status": doc["protocol"]["seal_status"],
            "revision_hash_file": str(revision_file.relative_to(ROOT))
            if revision_file.is_file() else None,
            "revision_hash_file_matches": (revision_file.is_file()
                                           and revision_file.read_text(encoding="utf-8").strip()
                                           == old_hash),
        },
        "governance_authorisation": doc["governance"]["experiment_authorisation"],
        "target_files": targets,
        "protected_evidence": protected,
        "formal_run_records": formal,
        "final_freeze_status": "OPEN_EXTERNAL",
        "notes": [
            "PREREG-02 commits: 2a21241 (revision), dc58a34 (docs note)",
            "v1.1.0 revision hash: 574df16703a043da31801575d6e67bfa73ad41a8a0259577af5378ceeeb7a9fe",
            "this baseline is recorded before any v1.2.0 edit",
        ],
    }
    OUT.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({
        "branch": payload["branch"], "head": payload["head"][:12],
        "protocol_before": payload["protocol_before"]["version"],
        "old_hash": old_hash[:16] + "...",
        "worktree_clean": payload["worktree_clean_at_start"],
        "formal_runs": len(formal),
        "governance": payload["governance_authorisation"],
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
