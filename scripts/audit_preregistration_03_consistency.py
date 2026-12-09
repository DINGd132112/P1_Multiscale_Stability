"""PREREG-03 cross-consistency audit (four layers: objectives, design, YAML, code/tests).

Writes `results/preregistration/preregistration_revision_03_audit.json`.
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
    compute_protocol_hash, get, hash_record_path, load_protocol, load_yaml,
)

OUT = RESULTS / "preregistration" / "preregistration_revision_03_audit.json"
D1 = ROOT / "docs" / "PAPER1_RESEARCH_OBJECTIVES.md"
D2 = ROOT / "docs" / "EXPERIMENT_DESIGN.md"
D3 = ROOT / "docs" / "PAPER1_EXPERIMENT_PREREGISTRATION.md"
NEW_DOCS = {
    "seed_audit": ROOT / "docs" / "SEED_AND_STATISTICAL_UNIT_AUDIT.md",
    "fpr_design": ROOT / "docs" / "FPR_NONINFERIORITY_DESIGN.md",
    "capacity_audit": ROOT / "docs" / "CAPACITY_MATCHING_AUDIT.md",
    "revision_changelog": ROOT / "docs" / "PREREGISTRATION_REVISION_03_CHANGELOG.md",
}
PROTECTED = {
    "docs/W1.7_CALIBRATION_TRANSFER_DIAGNOSIS.md": "aad80b2649778066efd677ffc7655ea67cce5b83",
    "docs/W1.7_PROTOCOL_RECOMMENDATION.md": "bc1ff43b5e4690ed04d56e23d97d18efc2ff7811",
    "docs/W1.7_ACCEPTANCE.md": "b492683e30389c34c76b420b21d1852e0dc6134b",
    "results/audit/w17_g_synthesis.json": "219e2b1fa7e7d6edc71cb28ed72074c2c4138580",
}


def check(name, ok, detail) -> dict:
    return {"check": name, "ok": bool(ok), "detail": detail}


def text(p: Path) -> str:
    return p.read_text(encoding="utf-8") if p.is_file() else ""


def git(*args) -> str:
    p = subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True, timeout=120)
    return p.stdout.strip() if p.returncode == 0 else ""


def main() -> int:
    ensure_dir(OUT.parent)
    doc = load_protocol(verify=True)
    t1, t2, t3 = text(D1), text(D2), text(D3)
    checks = []

    # ---- version / hash / seal
    ver = get(doc, "protocol.protocol_version")
    checks.append(check("protocol is v1.2.0", ver == "p1-nrs-prereg-v1.2.0", ver))
    checks.append(check("supersedes v1.1.0", get(doc, "protocol.supersedes") == "p1-nrs-prereg-v1.1.0",
                        get(doc, "protocol.supersedes")))
    checks.append(check("records v1.1.0 hash",
                        get(doc, "protocol.revision_of_hash", "").startswith("574df167"),
                        get(doc, "protocol.revision_of_hash")))
    computed = compute_protocol_hash(load_yaml(ROOT / "configs" / "protocol" /
                                               "paper1_prereg_v1.yaml"))
    record = hash_record_path(doc)
    checks.append(check("hash verifies and revision record matches",
                        get(doc, "protocol.protocol_hash") == computed and record.is_file()
                        and record.read_text(encoding="utf-8").strip() == computed,
                        record.name))
    checks.append(check("seal deferred",
                        get(doc, "protocol.seal_status") == "DEFERRED_PENDING_REVIEW",
                        get(doc, "protocol.seal_status")))

    # ---- R1
    bp = get(doc, "data.window_definition.rq1_block_partition", {}) or {}
    checks.append(check("R1 YAML: remainder distributed by floor formula",
                        "never all assigned to the last block" in str(bp.get("remainder_rule")),
                        bp.get("remainder_rule")))
    forbidden = ["assigned to the last block", "last block absorbs", "归入最后一块"]
    negation = ["not ", "never", "incorrect", "does not", "不是", "并非", "不", "删除", "remove"]
    bad = []
    for label, txt in (("yaml", text(ROOT / "configs" / "protocol" / "paper1_prereg_v1.yaml")),
                       ("d1", t1), ("d2", t2), ("d3", t3)):
        for line in txt.splitlines():
            low = line.lower()
            if any(f.lower() in low for f in forbidden) and not any(n in low for n in negation):
                bad.append(f"{label}:{line.strip()[:60]}")
    checks.append(check("R1 four layers contain no un-negated last-block claim", not bad, bad))
    checks.append(check("R1 docs state the 103-row example",
                        "103" in t1 and "10,10,10,11" in t1.replace(" ", "")
                        and "103" in t2, ""))
    from src.relationships.stability import h1_partition
    checks.append(check("R1 code matches frozen example",
                        h1_partition(103, 10)["lengths"] == bp.get("example_103_lengths"),
                        h1_partition(103, 10)["lengths"]))

    # ---- R2
    su = get(doc, "research.seed_and_statistical_unit", {}) or {}
    checks.append(check("R2 primary unit = dataset", su.get("primary_unit") == "dataset", ""))
    checks.append(check("R2 docs describe seed-vs-unit separation",
                        "Seed" in t2 and "时间块" in t2 and "数据集" in t2
                        and ("不是独立统计样本" in t2 or "Seed 不是独立样本" in t2
                             or "不是独立样本" in t2), ""))
    checks.append(check("R2 audit document exists", NEW_DOCS["seed_audit"].is_file(), ""))
    checks.append(check("R2 deterministic groups exclude D/E",
                        set(su.get("deterministic_groups") or []) ==
                        {"A1", "A2", "A_cap", "B1", "B2", "C1", "C2"}, ""))

    # ---- R3
    ev = get(doc, "evaluation.event_evaluation", {}) or {}
    checks.append(check("R3 hit window frozen",
                        "event_start <= alarm_start <= event_start + delay_tolerance_steps"
                        in str(ev.get("hit_definition")), ""))
    checks.append(check("R3 late alarms never counted",
                        "not" in str(ev.get("late_alarms_policy", "")).lower(), ""))
    checks.append(check("R3 maximum-cardinality + min-delay matcher in YAML and code",
                        "maximum-cardinality" in str(ev.get("matching_algorithm", "")).lower()
                        and "match_events" in text(ROOT / "src" / "evaluation" / "event_eval.py"), ""))
    checks.append(check("R3 tests cover hit boundaries and max matching",
                        "test_alarm_at_event_start_is_hit" in text(ROOT / "tests" / "test_event_eval.py")
                        and "test_max_matching" in text(ROOT / "tests" / "test_event_eval.py"), ""))

    # ---- R4
    fpr = get(doc, "evaluation.fpr_non_inferiority", {}) or {}
    checks.append(check("R4 status BLOCKED_PENDING_OWNER_DECISION",
                        fpr.get("status") == "BLOCKED_PENDING_OWNER_DECISION", fpr.get("status")))
    checks.append(check("R4 margin null (owner decision)",
                        fpr.get("margin") is None, fpr.get("margin")))
    checks.append(check("R4 design document exists", NEW_DOCS["fpr_design"].is_file(), ""))
    checks.append(check("R4 docs state no non-significance substitution",
                        "不能" in t1 or "不得" in t1, ""))
    checks.append(check("R4 code implements decision matrix",
                        "classify_decision" in text(ROOT / "src" / "evaluation" /
                                                    "noninferiority.py"), ""))

    # ---- R5
    cap = get(doc, "research.groups_capacity", {}) or {}
    checks.append(check("R5 four capacity dimensions",
                        set((cap.get("dimensions") or {}).keys()) ==
                        {"parameter_count", "effective_dof", "compute_budget",
                         "input_information"}, ""))
    checks.append(check("R5 capacity audit doc exists", NEW_DOCS["capacity_audit"].is_file(), ""))
    checks.append(check("R5 code implements capacity profiles",
                        "capacity_profile" in text(ROOT / "src" / "relationships" / "capacity.py"), ""))

    # ---- N1 / N2
    st = get(doc, "research.statistics", {}) or {}
    checks.append(check("N1 bootstrap type frozen",
                        st.get("bootstrap_type") == "paired_non_overlapping_block_bootstrap", ""))
    checks.append(check("N1 docs describe bootstrap contract",
                        "paired non-overlapping block bootstrap" in t2, ""))
    checks.append(check("N2 event counts required in YAML and code",
                        len(ev.get("required_counts") or []) >= 7
                        and "n_raw_alarm_segments" in text(ROOT / "src" / "evaluation" /
                                                           "event_eval.py"), ""))

    # ---- four layers presence of key terms
    keys = ["B2", "H2-A", "H2-D", "H2-E", "H2-CAP", "A_cap", "B1"]
    checks.append(check("D1/D2/D3 contain the group and hypothesis identifiers",
                        all(all(k in t for k in keys) for t in (t1, t2, t3)), ""))
    checks.append(check("all layers mention FPR non-inferiority / owner decision",
                        all(("FPR" in t and ("非劣" in t or "non-inferior" in t.lower()))
                            for t in (t1, t2, t3)), ""))

    # ---- governance / protection / run records
    checks.append(check("governance NOT_GRANTED",
                        get(doc, "governance.experiment_authorisation") == "NOT_GRANTED", ""))
    runs_dir = ROOT / "results" / "runs"
    checks.append(check("no formal run records",
                        not (runs_dir.exists() and any(p.is_file() for p in runs_dir.rglob("*"))), ""))
    mism = []
    for rel, expected in PROTECTED.items():
        actual = git("hash-object", rel)
        if actual != expected:
            mism.append(rel)
    checks.append(check("W1.7 protected blobs unchanged", not mism, mism))

    payload = {
        "phase": "P1-NRS-PREREG-03",
        "protocol_version": ver,
        "protocol_hash": get(doc, "protocol.protocol_hash"),
        "checks": checks,
        "n_checks": len(checks),
        "n_failed": sum(1 for c in checks if not c["ok"]),
        "all_pass": all(c["ok"] for c in checks),
    }
    OUT.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: payload[k] for k in ("protocol_version", "n_checks", "n_failed",
                                              "all_pass")}, ensure_ascii=False))
    for c in checks:
        if not c["ok"]:
            print("FAILED:", c["check"], c["detail"])
    return 0 if payload["all_pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
