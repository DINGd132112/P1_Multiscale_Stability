"""PREREG-04 acceptance: gates G28-G35 (+ preserved G18 BLOCKED status).

Writes `results/preregistration/preregistration_verification_v1_3.json`.
A BLOCKED gate (G18) is reported as BLOCKED, never as PASS.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.common.paths import RESULTS, ensure_dir  # noqa: E402
from src.protocol import (
    ExperimentNotAuthorised, assert_experiment_authorised, compute_protocol_hash,
    get, hash_record_path, load_protocol, load_yaml,
)

PREREG = RESULTS / "preregistration"
OUT = PREREG / "preregistration_verification_v1_3.json"


def load(name):
    p = PREREG / name
    return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else None


def gate(gid, name, status, evidence) -> dict:
    return {"gate": gid, "name": name, "status": status, "evidence": evidence}


def run_tests() -> dict:
    proc = subprocess.run([sys.executable, "-m", "pytest", "tests", "-o", "addopts=", "-q"],
                          cwd=str(ROOT), capture_output=True, text=True, timeout=1800)
    tail = (proc.stdout or "").strip().splitlines()[-1] if proc.stdout else ""
    m = re.search(r"(\d+) passed", tail)
    return {"passed": int(m.group(1)) if m else 0, "returncode": proc.returncode, "tail": tail}


def main() -> int:
    ensure_dir(PREREG)
    doc = load_protocol(verify=True)
    d1 = (ROOT / "docs/PAPER1_RESEARCH_OBJECTIVES.md").read_text(encoding="utf-8")
    d2 = (ROOT / "docs/EXPERIMENT_DESIGN.md").read_text(encoding="utf-8")
    d3 = (ROOT / "docs/PAPER1_EXPERIMENT_PREREGISTRATION.md").read_text(encoding="utf-8")
    audit = load("preregistration_semantic_audit_v1_3.json") or {}
    pv = load("protocol_validation_v1_3.json") or {}
    gates = []

    # G28 H1 circular shift
    from src.relationships.stability import (
        PROTOCOL_H1_N_PERMUTATIONS, PROTOCOL_H1_SEED, circular_shift_null, h1_shift_range)
    import inspect
    cs = get(doc, "data.window_definition.rq1_circular_shift", {}) or {}
    sig = inspect.signature(circular_shift_null)
    g28 = (PROTOCOL_H1_N_PERMUTATIONS == int(cs.get("n_permutations", 0)) == 5000
           and PROTOCOL_H1_SEED == int(cs.get("random_seed", 0)) == 2027
           and sig.parameters["n_permutations"].default == 5000
           and h1_shift_range(1000, 100) == (100, 900)
           and "INCLUSIVE" in str(cs.get("shift_distribution", "")).upper()
           and (ROOT / "tests/test_h1_circular_shift_protocol.py").is_file())
    gates.append(gate("G28", "H1 circular-shift permutation", "PASS" if g28 else "FAIL",
                      {"n_permutations": int(cs.get("n_permutations", 0)),
                       "seed": int(cs.get("random_seed", 0)),
                       "shift_range_1000_100": h1_shift_range(1000, 100)}))

    # G29 FPR one-sided bootstrap (statistical test only; G18 stays blocked)
    from src.evaluation.noninferiority import DEFAULT_ALPHA, paired_block_bootstrap_fpr
    st_fpr = get(doc, "evaluation.fpr_non_inferiority.statistical_test", {}) or {}
    g29 = (float(st_fpr.get("alpha_one_sided", 0)) == 0.05 and DEFAULT_ALPHA == 0.05
           and "one-sided" in str(st_fpr.get("method", "")).lower()
           and "U_{0.95}" in str(st_fpr.get("decision_rule", ""))
           and get(doc, "evaluation.fpr_non_inferiority.margin") is None
           and callable(paired_block_bootstrap_fpr)
           and (ROOT / "tests/test_noninferiority_bootstrap.py").is_file())
    gates.append(gate("G29", "FPR non-inferiority one-sided bootstrap test",
                      "PASS" if g29 else "FAIL",
                      {"alpha": DEFAULT_ALPHA, "margin": get(doc, "evaluation.fpr_non_inferiority.margin")}))

    # G30 seed aggregation
    from src.evaluation.statistics import (
        SEED_AGGREGATION_ORDER, aggregate_seed_ap_deltas, paired_block_bootstrap_seed_aggregated_delta)
    su = get(doc, "research.seed_and_statistical_unit.seed_aggregation", {}) or {}
    g30 = (su.get("d_e_ap_aggregation_order") == SEED_AGGREGATION_ORDER == "per_seed_delta_then_mean"
           and aggregate_seed_ap_deltas(0.7, [0.6, 0.5])["n_statistical_units"] == 1
           and callable(paired_block_bootstrap_seed_aggregated_delta)
           and (ROOT / "tests/test_seed_aggregation.py").is_file())
    gates.append(gate("G30", "D/E seed aggregation order", "PASS" if g30 else "FAIL",
                      {"order": SEED_AGGREGATION_ORDER}))

    # G31 effect size
    from src.evaluation.statistics import paired_effect_summary
    esp = get(doc, "research.seed_and_statistical_unit.effect_size_policy", {}) or {}
    g31 = ("NOT_ESTIMABLE" in str(esp.get("cliffs_delta", ""))
           and paired_effect_summary({"x": 0.1})["cliffs_delta_status"] == "NOT_ESTIMABLE"
           and (ROOT / "docs/EFFECT_SIZE_AND_PAIRED_UNIT_AUDIT.md").is_file()
           and (ROOT / "tests/test_effect_size_statistics.py").is_file())
    gates.append(gate("G31", "Effect size and paired unit", "PASS" if g31 else "FAIL",
                      {"cliffs_delta_status": "NOT_ESTIMABLE"}))

    # G32 docs sync
    legacy = ("Cliffs delta over seed-level paired differences" in d2
              or "delta <= margin" in d2 or "delta <= margin" in d3)
    g32 = (get(doc, "protocol.protocol_version") == "p1-nrs-prereg-v1.3.0"
           and "v1.3" in d2 and "RV-17" in d3 and "floor(i" in d2 and "floor(i" in d3
           and "NOT_ESTIMABLE" in d2 and not legacy)
    gates.append(gate("G32", "Documentation synced to v1.3.0", "PASS" if g32 else "FAIL",
                      {"D2_v13": "v1.3" in d2, "D3_RV17": "RV-17" in d3,
                       "legacy_text": legacy}))

    # G33 semantic consistency
    g33 = bool(audit.get("all_pass")) and audit.get("n_failed", 1) == 0
    gates.append(gate("G33", "Semantic consistency audit", "PASS" if g33 else "FAIL",
                      {"items": audit.get("n_items"), "failed": audit.get("n_failed")}))

    # G34 version and hash
    computed = compute_protocol_hash(load_yaml(ROOT / "configs/protocol/paper1_prereg_v1.yaml"))
    retired = sorted(p.name for p in (ROOT / "configs/protocol").glob("*.retired"))
    g34 = (get(doc, "protocol.protocol_version") == "p1-nrs-prereg-v1.3.0"
           and get(doc, "protocol.protocol_hash") == computed
           and hash_record_path(doc).is_file()
           and any("v1.1.0" in r for r in retired) and any("v1.2.0" in r for r in retired))
    gates.append(gate("G34", "Version and hash governance", "PASS" if g34 else "FAIL",
                      {"version": get(doc, "protocol.protocol_version"),
                       "hash": computed[:16] + "...", "retired": retired}))

    # G35 governance protection
    guard_ok = False
    try:
        assert_experiment_authorised(doc)
    except ExperimentNotAuthorised:
        guard_ok = True
    runs = ROOT / "results/runs"
    no_runs = not (runs.exists() and any(p.is_file() for p in runs.rglob("*")))
    fpr_status = get(doc, "evaluation.fpr_non_inferiority.status")
    g35 = (get(doc, "governance.experiment_authorisation") == "NOT_GRANTED"
           and get(doc, "protocol.seal_status") == "DEFERRED_PENDING_REVIEW"
           and fpr_status == "BLOCKED_PENDING_OWNER_DECISION"
           and guard_ok and no_runs)
    gates.append(gate("G35", "Governance protection (G18 stays BLOCKED)",
                      "PASS" if g35 else "FAIL",
                      {"authorisation": get(doc, "governance.experiment_authorisation"),
                       "seal": get(doc, "protocol.seal_status"),
                       "G18": fpr_status, "guard_refuses": guard_ok, "formal_runs": not no_runs}))

    tests = run_tests()
    gates.append(gate("G23x", "Full test suite", "PASS" if (tests["returncode"] == 0
                                                            and tests["passed"] >= 300) else "FAIL",
                      tests))

    # preserved G18 gate status
    gates.append(gate("G18", "FPR non-inferiority margin", "BLOCKED_PENDING_OWNER_DECISION",
                      {"margin": get(doc, "evaluation.fpr_non_inferiority.margin"),
                       "reason": "owner must freeze the application-tolerance margin"}))

    n_fail = sum(1 for g in gates if g["status"] == "FAIL")
    n_blocked = sum(1 for g in gates if g["status"].startswith("BLOCKED"))
    final = ("REVISION_COMPLETE_PENDING_OWNER_DECISION_AND_CHATGPT_REVIEW"
             if n_fail == 0 and n_blocked else
             "REVISION_COMPLETE_PENDING_CHATGPT_REVIEW" if n_fail == 0 else
             "REVISION_PARTIAL_BLOCKED")
    import subprocess as _sp
    branch = _sp.run(["git", "-C", str(ROOT), "rev-parse", "--abbrev-ref", "HEAD"],
                     capture_output=True, text=True).stdout.strip()
    base_commit = _sp.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"],
                          capture_output=True, text=True).stdout.strip()
    payload = {
        "phase": "P1-NRS-PREREG-04",
        "git_branch": branch,
        "git_base_commit": base_commit,
        "modified_files": [
            "configs/protocol/paper1_prereg_v1.yaml",
            "src/protocol.py",
            "src/relationships/stability.py",
            "src/evaluation/noninferiority.py",
            "src/evaluation/statistics.py",
            "scripts/validate_protocol.py",
            "scripts/audit_preregistration_04_semantics.py",
            "scripts/verify_preregistration_04.py",
            "tests/test_h1_circular_shift_protocol.py",
            "tests/test_noninferiority_bootstrap.py",
            "tests/test_seed_aggregation.py",
            "tests/test_effect_size_statistics.py",
            "tests/test_protocol.py","tests/test_relationships.py",
            "tests/test_noninferiority_capacity.py",
            "docs/PAPER1_RESEARCH_OBJECTIVES.md",
            "docs/EXPERIMENT_DESIGN.md",
            "docs/PAPER1_EXPERIMENT_PREREGISTRATION.md",
            "docs/SEED_AND_STATISTICAL_UNIT_AUDIT.md",
            "docs/FPR_NONINFERIORITY_DESIGN.md",
            "docs/EFFECT_SIZE_AND_PAIRED_UNIT_AUDIT.md",
            "docs/PREREG_04_BASELINE_AUDIT.md",
            "docs/PREREG_04_SEMANTIC_CONSISTENCY_AUDIT.md",
            "docs/PREREG_04_CHANGELOG.md",
            "docs/PREREG_04_FINAL_REPORT.md",
        ],
        "protocol_version": get(doc, "protocol.protocol_version"),
        "protocol_hash": computed,
        "seal_status": get(doc, "protocol.seal_status"),
        "gates": gates,
        "n_gates": len(gates),
        "n_failed": n_fail,
        "n_blocked": n_blocked,
        "tests": tests,
        "final_status": final,
    }
    OUT.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: payload[k] for k in ("protocol_version", "n_gates", "n_failed",
                                              "n_blocked", "final_status")}, ensure_ascii=False))
    for g in gates:
        if g["status"] != "PASS":
            print(g["gate"], g["status"], g["name"], g["evidence"])
    return 0 if n_fail == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
