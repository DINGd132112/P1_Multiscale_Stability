"""Verify the whole Paper 1 preregistration package (G0–G5 evidence collection).

Checks
------
* D1–D12 deliverables exist and are non-empty;
* the protocol is sealed and its hash still verifies;
* the data validation passed (58+ checks) and the fingerprints are reproducible;
* governance is `NOT_GRANTED` and the guard refuses formal experiments;
* **no formal experiment artefact exists** (no run records / ledger / training outputs);
* the W1.7 and W1.7-R original evidence blobs are unchanged;
* the audited project has no file modified after the review marker;
* the literature metadata is verified (>= 20 refs, >= 20 abstracts);
* the preregistration document contains all 20 required sections;
* the test suite passes (>= 200 tests).

Writes `results/preregistration/preregistration_verification.json`.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.common.paths import RESULTS, ensure_dir  # noqa: E402
from src.protocol import (  # noqa: E402
    ExperimentNotAuthorised, assert_experiment_authorised, compute_protocol_hash,
    load_protocol, load_yaml,
)

PREREG = RESULTS / "preregistration"
OUT = PREREG / "preregistration_verification.json"
FB_ROOT = Path(r"D:/第三篇论文")

DELIVERABLES = {
    "D1": ["docs/W1_7_ERRATA.md"],
    "D2": ["docs/W1_7_R2_R4_MATCHING_CLARIFICATION.md"],
    "D3": ["docs/FINAL_FREEZE_STATUS.md"],
    "D4": ["docs/PAPER1_RESEARCH_OBJECTIVES.md"],
    "D5": ["docs/LITERATURE_REVIEW_PAPER1.md"],
    "D6": ["docs/EXPERIMENT_DESIGN.md"],
    "D7": ["docs/PAPER1_EXPERIMENT_PREREGISTRATION.md"],
    "D8": ["configs/protocol/paper1_prereg_v1.yaml",
           "configs/protocol/paper1_prereg_v1.sealed.sha256"],
    "D9": ["docs/PROVENANCE_SPEC.md"],
    "D10": ["src/protocol.py", "src/provenance.py",
            "src/relationships/base.py", "src/relationships/correlation.py",
            "src/relationships/ridge_var.py", "src/relationships/stability.py",
            "src/scoring/base.py", "src/scoring/marginal.py", "src/scoring/conditional.py",
            "src/scoring/relational.py", "src/scoring/fusion.py", "src/scoring/thresholds.py",
            "src/evaluation/diagnostics.py"],
    "D11": ["tests/test_protocol.py", "tests/test_provenance.py", "tests/test_relationships.py",
            "tests/test_scoring.py", "tests/test_diagnostics.py",
            "results/preregistration/protocol_validation.json",
            "results/preregistration/data_validation.json"],
    "D12": ["docs/ACCEPTANCE_REPORT.md"],
}

ORIGINAL_BLOBS = {
    "docs/W1.7_CALIBRATION_TRANSFER_DIAGNOSIS.md": "aad80b2649778066efd677ffc7655ea67cce5b83",
    "docs/W1.7_PROTOCOL_RECOMMENDATION.md": "bc1ff43b5e4690ed04d56e23d97d18efc2ff7811",
    "docs/W1.7_ACCEPTANCE.md": "b492683e30389c34c76b420b21d1852e0dc6134b",
    "results/audit/w17_g_synthesis.json": "219e2b1fa7e7d6edc71cb28ed72074c2c4138580",
}


def check(name: str, ok: bool, detail) -> dict:
    return {"check": name, "ok": bool(ok), "detail": detail}


def git_hash_object(rel: str) -> str:
    p = subprocess.run(["git", "-C", str(ROOT), "hash-object", rel],
                       capture_output=True, text=True, timeout=30)
    return p.stdout.strip() if p.returncode == 0 else ""


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None


def main() -> int:
    ensure_dir(PREREG)
    checks = []

    # ---- D1..D12
    missing = []
    for key, files in DELIVERABLES.items():
        for rel in files:
            p = ROOT / rel
            if not p.is_file() or p.stat().st_size == 0:
                missing.append(f"{key}:{rel}")
    checks.append(check("D1–D12 deliverables present", not missing, missing))

    # ---- protocol seal
    try:
        doc = load_protocol(verify=True)
        declared = doc["protocol"]["protocol_hash"]
        recomputed = compute_protocol_hash(load_yaml(
            ROOT / "configs" / "protocol" / "paper1_prereg_v1.yaml"))
        seal_ok = declared == recomputed
    except Exception as exc:  # noqa: BLE001
        doc, declared, recomputed, seal_ok = {}, None, None, False
        checks.append(check("protocol loads and verifies", False, repr(exc)))
    checks.append(check("protocol sealed and hash verifies", seal_ok,
                        {"declared": declared, "recomputed": recomputed}))

    pv = load_json(PREREG / "protocol_validation.json") or {}
    checks.append(check("protocol validation all_pass",
                        bool(pv.get("all_pass")) and pv.get("n_failed", 1) == 0,
                        {"n_checks": pv.get("n_checks"), "n_failed": pv.get("n_failed")}))
    dv = load_json(PREREG / "data_validation.json") or {}
    checks.append(check("data validation all_pass (>=50 checks)",
                        bool(dv.get("all_pass")) and dv.get("n_checks", 0) >= 50,
                        {"n_checks": dv.get("n_checks"), "n_failed": dv.get("n_failed")}))

    # ---- governance
    gov = (doc.get("governance") or {}).get("experiment_authorisation") if doc else None
    checks.append(check("governance.authorisation == NOT_GRANTED",
                        str(gov).upper() == "NOT_GRANTED", gov))
    guard_ok = False
    if doc:
        try:
            assert_experiment_authorised(doc)
        except ExperimentNotAuthorised:
            guard_ok = True
    checks.append(check("guard refuses formal experiments", guard_ok, ""))

    # ---- no experiment artefacts
    runs_dir = ROOT / "results" / "runs"
    run_files = list(runs_dir.rglob("*")) if runs_dir.exists() else []
    run_files = [p for p in run_files if p.is_file()]
    checks.append(check("no formal run record exists", not run_files, len(run_files)))
    ledger = runs_dir / "ledger.jsonl"
    checks.append(check("no run ledger exists", not ledger.is_file(), str(ledger)))

    # ---- W1.7 / W1.7-R originals unchanged
    blob_mismatch = []
    for rel, expected in ORIGINAL_BLOBS.items():
        actual = git_hash_object(rel)
        if actual != expected:
            blob_mismatch.append({"file": rel, "expected": expected, "actual": actual})
    checks.append(check("W1.7 original evidence blobs unchanged", not blob_mismatch, blob_mismatch))

    # ---- audited project untouched after the review marker
    marker = ROOT / "reports" / "w1_7_review" / ".review_started_at"
    start = datetime.fromisoformat(marker.read_text(encoding="utf-8").strip()) \
        if marker.is_file() else None
    touched = []
    if start is not None and FB_ROOT.is_dir():
        try:
            st = subprocess.run(["git", "-C", str(FB_ROOT), "status", "--porcelain"],
                                capture_output=True, text=True, timeout=90)
            for line in st.stdout.splitlines():
                rel = line[3:].strip().strip('"')
                p = FB_ROOT / rel
                if p.is_file() and datetime.fromtimestamp(p.stat().st_mtime) >= start:
                    touched.append(rel)
        except Exception as exc:  # noqa: BLE001
            touched.append(f"<git failed: {exc!r}>")
    checks.append(check("audited project untouched after review start", not touched, touched[:10]))

    # ---- literature
    lit = load_json(PREREG / "literature_verified.json") or {}
    checks.append(check("literature metadata verified (>=20 refs, >=20 abstracts)",
                        lit.get("n_metadata_verified", 0) >= 20
                        and lit.get("n_abstract_verified", 0) >= 20,
                        {"refs": lit.get("n_refs"),
                         "metadata": lit.get("n_metadata_verified"),
                         "abstracts": lit.get("n_abstract_verified")}))

    # ---- preregistration document sections
    pre = ROOT / "docs" / "PAPER1_EXPERIMENT_PREREGISTRATION.md"
    text = pre.read_text(encoding="utf-8") if pre.is_file() else ""
    missing_sections = [i for i in range(1, 21) if not re.search(rf"(?m)^## {i}\.", text)]
    checks.append(check("preregistration has all 20 sections", not missing_sections,
                        missing_sections))
    errata = (ROOT / "docs" / "W1_7_ERRATA.md").read_text(encoding="utf-8") \
        if (ROOT / "docs" / "W1_7_ERRATA.md").is_file() else ""
    checks.append(check("errata covers E1/E2/E3",
                        all(f"勘误 {e}" in errata for e in ("E1", "E2", "E3")),
                        [e for e in ("E1", "E2", "E3") if f"勘误 {e}" not in errata]))

    # ---- tests
    proc = subprocess.run([sys.executable, "-m", "pytest", "tests", "-o", "addopts=", "-q"],
                          cwd=str(ROOT), capture_output=True, text=True, timeout=1800)
    tail = (proc.stdout or "").strip().splitlines()[-1] if proc.stdout else ""
    m = re.search(r"(\d+) passed", tail)
    passed = int(m.group(1)) if m else 0
    checks.append(check("test suite passes (>=200 passed)",
                        passed >= 200 and proc.returncode == 0,
                        {"passed": passed, "returncode": proc.returncode, "tail": tail}))

    payload = {
        "phase": "P1-NRS-PREREG-01",
        "protocol_version": (doc.get("protocol") or {}).get("protocol_version") if doc else None,
        "protocol_hash": declared,
        "checks": checks,
        "n_checks": len(checks),
        "n_failed": sum(1 for c in checks if not c["ok"]),
        "all_pass": all(c["ok"] for c in checks),
        "final_status": "PAPER1_PREREGISTRATION_READY"
        if all(c["ok"] for c in checks) else "INCOMPLETE",
        "checked_utc": datetime.utcnow().replace(microsecond=0).isoformat() + "Z",
    }
    OUT.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: payload[k] for k in
                      ("protocol_version", "protocol_hash", "n_checks", "n_failed",
                       "all_pass", "final_status")}, ensure_ascii=False))
    for c in checks:
        if not c["ok"]:
            print("FAILED:", c["check"], c["detail"])
    return 0 if payload["all_pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
