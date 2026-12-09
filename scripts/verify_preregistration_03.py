"""PREREG-03 independent acceptance: gates G15–G27.

Writes `results/preregistration/preregistration_verification_v1_2.json`.
A BLOCKED gate is reported as BLOCKED (never as PASS); final status distinguishes
owner-decision dependence.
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
from src.protocol import (  # noqa: E402
    ExperimentNotAuthorised, assert_experiment_authorised, compute_protocol_hash,
    get, hash_record_path, load_protocol, load_yaml,
)

PREREG = RESULTS / "preregistration"
OUT = PREREG / "preregistration_verification_v1_2.json"


def git(*args) -> str:
    p = subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True, timeout=180)
    return p.stdout.strip() if p.returncode == 0 else ""


def load(name):
    p = PREREG / name
    return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else None


def gate(gid, name, status, evidence) -> dict:
    return {"gate": gid, "name": name, "status": status, "evidence": evidence}


def main() -> int:
    ensure_dir(PREREG)
    doc = load_protocol(verify=True)
    d1 = (ROOT / "docs" / "PAPER1_RESEARCH_OBJECTIVES.md").read_text(encoding="utf-8")
    d2 = (ROOT / "docs" / "EXPERIMENT_DESIGN.md").read_text(encoding="utf-8")
    d3 = (ROOT / "docs" / "PAPER1_EXPERIMENT_PREREGISTRATION.md").read_text(encoding="utf-8")
    audit = load("preregistration_revision_03_audit.json") or {}
    pv = load("protocol_validation_v1_2.json") or {}
    baseline = load("revision03_baseline.json") or {}
    gates = []

    from src.relationships.stability import h1_partition
    bp = get(doc, "data.window_definition.rq1_block_partition", {}) or {}
    g15_ok = (h1_partition(103, 10)["lengths"] == bp.get("example_103_lengths")
              and "never all assigned to the last block" in str(bp.get("remainder_rule"))
              and "103" in d1 and "103" in d2)
    gates.append(gate("G15", "H1 block partition", "PASS" if g15_ok else "FAIL",
                      {"example_103": h1_partition(103, 10)["lengths"],
                       "code_tests": "tests/test_relationships.py::test_h1_partition_*"}))

    su = get(doc, "research.seed_and_statistical_unit", {}) or {}
    g16_ok = (su.get("primary_unit") == "dataset"
              and set(su.get("deterministic_groups") or []) ==
              {"A1", "A2", "A_cap", "B1", "B2", "C1", "C2"}
              and set(su.get("stochastic_groups") or []) == {"D", "E"}
              and (ROOT / "docs" / "SEED_AND_STATISTICAL_UNIT_AUDIT.md").is_file())
    gates.append(gate("G16", "Seed design and statistical units", "PASS" if g16_ok else "FAIL",
                      {"primary_unit": su.get("primary_unit"),
                       "docs": "docs/SEED_AND_STATISTICAL_UNIT_AUDIT.md"}))

    ev = get(doc, "evaluation.event_evaluation", {}) or {}
    ev_src = (ROOT / "src" / "evaluation" / "event_eval.py").read_text(encoding="utf-8")
    g17_ok = ("event_start <= alarm_start <= event_start + delay_tolerance_steps"
              in str(ev.get("hit_definition"))
              and "maximum-cardinality" in str(ev.get("matching_algorithm", "")).lower()
              and "def match_events(" in ev_src and "match_events_greedy" in ev_src)
    gates.append(gate("G17", "Event matching semantics and algorithm",
                      "PASS" if g17_ok else "FAIL",
                      {"hit_window": ev.get("hit_window"),
                       "matcher": ev.get("matching_algorithm")}))

    fpr = get(doc, "evaluation.fpr_non_inferiority", {}) or {}
    fpr_doc = ROOT / "docs" / "FPR_NONINFERIORITY_DESIGN.md"
    g18_blocked = (fpr.get("status") == "BLOCKED_PENDING_OWNER_DECISION"
                   and fpr.get("margin") is None and fpr_doc.is_file())
    gates.append(gate("G18", "FPR non-inferiority margin",
                      "BLOCKED_PENDING_OWNER_DECISION" if g18_blocked else "FAIL",
                      {"status": fpr.get("status"), "margin": fpr.get("margin"),
                       "document": "docs/FPR_NONINFERIORITY_DESIGN.md",
                       "reason": "project owner must freeze the application-tolerance margin"}))

    cap = get(doc, "research.groups_capacity", {}) or {}
    cap_doc = ROOT / "docs" / "CAPACITY_MATCHING_AUDIT.md"
    g19_ok = (set((cap.get("dimensions") or {}).keys()) ==
              {"parameter_count", "effective_dof", "compute_budget", "input_information"}
              and cap_doc.is_file()
              and (ROOT / "src" / "relationships" / "capacity.py").is_file())
    gates.append(gate("G19", "A_cap capacity matching", "PASS" if g19_ok else "FAIL",
                      {"dimensions": sorted((cap.get("dimensions") or {}).keys()),
                       "document": "docs/CAPACITY_MATCHING_AUDIT.md"}))

    st = get(doc, "research.statistics", {}) or {}
    g20_ok = (st.get("bootstrap_type") == "paired_non_overlapping_block_bootstrap"
              and "bootstrap_contract" in st
              and "bootstrap_contract" in
              (ROOT / "src" / "evaluation" / "statistics.py").read_text(encoding="utf-8"))
    gates.append(gate("G20", "Bootstrap type and statistical object",
                      "PASS" if g20_ok else "FAIL",
                      {"type": st.get("bootstrap_type")}))

    metrics_src = ev_src
    g21_ok = (len(ev.get("required_counts") or []) >= 7
              and all(k in metrics_src for k in
                      ("n_raw_alarm_segments", "n_merged_alarm_segments",
                       "n_matched_alarm_segments", "n_unmatched_alarm_segments")))
    gates.append(gate("G21", "Event precision full reporting", "PASS" if g21_ok else "FAIL",
                      {"required_counts": ev.get("required_counts")}))

    g22_ok = bool(audit.get("all_pass")) and audit.get("n_failed", 1) == 0
    gates.append(gate("G22", "Four-layer consistency (objectives/design/YAML/code)",
                      "PASS" if g22_ok else "FAIL",
                      {"audit_checks": audit.get("n_checks"),
                       "audit_failed": audit.get("n_failed")}))

    proc = subprocess.run([sys.executable, "-m", "pytest", "tests", "-o", "addopts=", "-q"],
                          cwd=str(ROOT), capture_output=True, text=True, timeout=1800)
    tail = (proc.stdout or "").strip().splitlines()[-1] if proc.stdout else ""
    m = re.search(r"(\d+) passed", tail)
    passed = int(m.group(1)) if m else 0
    gates.append(gate("G23", "All automated tests",
                      "PASS" if (proc.returncode == 0 and passed >= 280) else "FAIL",
                      {"passed": passed, "returncode": proc.returncode, "tail": tail}))

    g24_ok = bool(pv.get("all_pass")) and pv.get("protocol_version") == "p1-nrs-prereg-v1.2.0"
    gates.append(gate("G24", "Protocol validation", "PASS" if g24_ok else "FAIL",
                      {"checks": pv.get("n_checks"), "failed": pv.get("n_failed")}))

    computed = compute_protocol_hash(load_yaml(ROOT / "configs" / "protocol" /
                                               "paper1_prereg_v1.yaml"))
    retained = ROOT / "configs" / "protocol" / "paper1_prereg_v1.v1.1.0.revision.sha256.retired"
    g25_ok = (get(doc, "protocol.protocol_version") == "p1-nrs-prereg-v1.2.0"
              and get(doc, "protocol.protocol_hash") == computed
              and hash_record_path(doc).is_file()
              and retained.is_file()
              and baseline.get("protocol_before", {}).get("version") == "p1-nrs-prereg-v1.1.0")
    gates.append(gate("G25", "Version and hash governance", "PASS" if g25_ok else "FAIL",
                      {"version": get(doc, "protocol.protocol_version"),
                       "hash": computed[:16] + "...",
                       "v1.1.0_hash_retained": retained.is_file()}))

    guard_ok = False
    try:
        assert_experiment_authorised(doc)
    except ExperimentNotAuthorised:
        guard_ok = True
    runs_dir = ROOT / "results" / "runs"
    no_runs = not (runs_dir.exists() and any(p.is_file() for p in runs_dir.rglob("*")))
    g26_ok = (get(doc, "governance.experiment_authorisation") == "NOT_GRANTED"
              and guard_ok and no_runs)
    gates.append(gate("G26", "Governance protection", "PASS" if g26_ok else "FAIL",
                      {"authorisation": get(doc, "governance.experiment_authorisation"),
                       "guard_refuses": guard_ok, "formal_runs": not no_runs}))

    status = git("status", "--porcelain")
    allowed = ("docs/", "configs/", "scripts/", "src/", "tests/", "results/preregistration/",
               "README.md")
    unexpected = []
    for line in status.splitlines():
        parts = line.split(maxsplit=1)
        rel = parts[1].strip().strip('"') if len(parts) > 1 else ""
        if rel and not rel.startswith(allowed):
            unexpected.append(rel)
    branch = git("rev-parse", "--abbrev-ref", "HEAD")
    g27_ok = not unexpected and branch == "p1-nrs-prereg-03"
    gates.append(gate("G27", "Git scope and revision branch", "PASS" if g27_ok else "FAIL",
                      {"branch": branch, "unexpected_paths": unexpected[:10]}))

    n_fail = sum(1 for g in gates if g["status"] == "FAIL")
    n_blocked = sum(1 for g in gates if g["status"].startswith("BLOCKED"))
    if n_fail:
        final = "REVISION_PARTIAL_BLOCKED"
    elif n_blocked:
        final = "REVISION_COMPLETE_PENDING_OWNER_DECISION_AND_CHATGPT_REVIEW"
    else:
        final = "REVISION_COMPLETE_PENDING_CHATGPT_REVIEW"
    payload = {
        "phase": "P1-NRS-PREREG-03",
        "protocol_version": get(doc, "protocol.protocol_version"),
        "protocol_hash": computed,
        "seal_status": get(doc, "protocol.seal_status"),
        "gates": gates,
        "n_gates": len(gates),
        "n_failed": n_fail,
        "n_blocked": n_blocked,
        "all_non_blocked_pass": n_fail == 0,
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
