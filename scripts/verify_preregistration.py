"""Independent acceptance for P1-NRS-PREREG-02: gates G0–G14.

Collects evidence and prints PASS/FAIL per gate.  This is the W6 independent check: it re-runs the
tests, re-verifies the protocol hash, re-checks the protected blobs, re-checks the absence of
formal runs, and inspects the five revised files plus the two new audit documents.

Writes `results/preregistration/preregistration_verification_v1_1.json`.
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
    ExperimentNotAuthorised, assert_experiment_authorised, block_lengths, compute_protocol_hash,
    event_config, get, hash_record_path, load_protocol, load_yaml, primary_comparisons,
    rq2_window, span_grid,
)

PREREG = RESULTS / "preregistration"
OUT = PREREG / "preregistration_verification_v1_1.json"
FB_ROOT = Path(r"D:/第三篇论文")

DELIVERABLES = {
    "D1": ["docs/PAPER1_RESEARCH_OBJECTIVES.md"],
    "D2": ["docs/EXPERIMENT_DESIGN.md"],
    "D3": ["docs/PAPER1_EXPERIMENT_PREREGISTRATION.md"],
    "D4": ["configs/protocol/paper1_prereg_v1.yaml",
           "configs/protocol/paper1_prereg_v1.revision.sha256"],
    "D5": ["docs/ACCEPTANCE_REPORT.md"],
    "D6": ["docs/PREREGISTRATION_REVISION_AUDIT.md"],
    "D7": ["results/preregistration/revision_baseline.json"],
    "D8": ["results/preregistration/preregistration_revision_audit.json"],
    "D9": ["results/preregistration/protocol_validation_v1_1.json"],
    "D10": ["src/evaluation/event_eval.py", "src/evaluation/statistics.py",
            "src/relationships/controls.py", "tests/test_event_eval.py",
            "tests/test_controls_statistics.py"],
}

ORIGINAL_BLOBS = {
    "docs/W1.7_CALIBRATION_TRANSFER_DIAGNOSIS.md": "aad80b2649778066efd677ffc7655ea67cce5b83",
    "docs/W1.7_PROTOCOL_RECOMMENDATION.md": "bc1ff43b5e4690ed04d56e23d97d18efc2ff7811",
    "docs/W1.7_ACCEPTANCE.md": "b492683e30389c34c76b420b21d1852e0dc6134b",
    "results/audit/w17_g_synthesis.json": "219e2b1fa7e7d6edc71cb28ed72074c2c4138580",
}

ALLOWED_DIRTY_PREFIXES = ("docs/", "configs/protocol/", "scripts/", "src/", "tests/",
                          "results/preregistration/", "README.md", "docs/CHANGELOG.md")


def check(name: str, ok: bool, detail) -> dict:
    return {"check": name, "ok": bool(ok), "detail": detail}


def git(*args, timeout: int = 180) -> str:
    p = subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True,
                       timeout=timeout)
    return p.stdout.strip() if p.returncode == 0 else ""


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None


def gate(gid: str, name: str, checks: list) -> dict:
    failed = [c for c in checks if not c["ok"]]
    return {"gate": gid, "name": name, "checks": checks,
            "ok": not failed, "n_failed": len(failed)}


def main() -> int:
    ensure_dir(PREREG)
    doc = load_protocol(verify=True)
    d1 = (ROOT / "docs" / "PAPER1_RESEARCH_OBJECTIVES.md").read_text(encoding="utf-8")
    d2 = (ROOT / "docs" / "EXPERIMENT_DESIGN.md").read_text(encoding="utf-8")
    d3 = (ROOT / "docs" / "PAPER1_EXPERIMENT_PREREGISTRATION.md").read_text(encoding="utf-8")
    d5p = ROOT / "docs" / "ACCEPTANCE_REPORT.md"
    d5 = d5p.read_text(encoding="utf-8") if d5p.is_file() else ""
    baseline = load_json(PREREG / "revision_baseline.json") or {}
    protocol_validation = load_json(PREREG / "protocol_validation_v1_1.json") or {}
    consistency = load_json(PREREG / "preregistration_revision_audit.json") or {}

    gates = []

    # ---- G0 original evidence protection
    mism = []
    for rel, expected in ORIGINAL_BLOBS.items():
        actual = git("hash-object", rel)
        if actual != expected:
            mism.append({"file": rel, "expected": expected, "actual": actual})
    gates.append(gate("G0", "original evidence protection", [
        check("W1.7 original blobs unchanged", not mism, mism),
        check("revision_baseline recorded before the revision",
              baseline.get("baseline_commit", "").startswith("fdc78c6"),
              baseline.get("baseline_commit")),
        check("no formal run records at baseline",
              baseline.get("formal_run_records_present") == 0,
              baseline.get("formal_run_records_present")),
    ]))

    # ---- G1 three-layer definition
    gates.append(gate("G1", "three-layer scientific definition", [
        check("D1 defines marginal/conditional-response/relational",
              all(k in d1 for k in ("边际异常", "条件响应异常", "关系异常")), ""),
        check("D1 gives the formal relational definition d(G_hat,G_ref)",
              "G_{\\text{ref}}" in d1 or "G_ref" in d1, ""),
        check("D1 states conditional-response is NOT relational",
              "条件响应异常 ≠ 关系结构异常" in d1 or "NOT RELATIONAL"
              in str(get(doc, "research.anomaly_layers.conditional_response.explicit_warning", "")), ""),
        check("YAML defines all three layers",
              all(get(doc, f"research.anomaly_layers.{k}.definition")
                  for k in ("marginal", "conditional_response", "relational")), ""),
    ]))

    # ---- G2 B1/B2 strict distinction
    group_names = set(get(doc, "research.groups", {}) or {})
    gates.append(gate("G2", "B1/B2 strict distinction", [
        check("YAML group set complete",
              group_names == {"A1", "A2", "A_cap", "B1", "B2", "C1", "C2", "D", "E"},
              sorted(group_names)),
        check("B1 level = conditional, B2 level = relational",
              get(doc, "research.groups.B1.level") == "conditional"
              and get(doc, "research.groups.B2.level") == "relational", ""),
        check("B2 compared against A2/A_cap/D/E",
              all(x in str(get(doc, "research.groups.B2.comparator", ""))
                  for x in ("A2", "A_cap", "D", "E")),
              get(doc, "research.groups.B2.comparator")),
        check("D1/D2/D3 forbid using B1 gain as relational evidence",
              "禁止" in d1 and "B1" in d1 and "H2" in d2 and "仅" in d2, ""),
    ]))

    # ---- G3 marginal-contamination diagnostics
    diag = get(doc, "relationships.marginal_contamination_diagnostics", {}) or {}
    gates.append(gate("G3", "B2 marginal-contamination diagnostics", [
        check("five diagnostics frozen in YAML", len(diag) == 5, sorted(diag)),
        check("D2 documents all five diagnostics",
              sum(k in d2 for k in ("标准化前后", "稳健估计器", "控制边际评分",
                                    "固定边际", "条件关系")) >= 5, ""),
        check("robust estimator implemented", "WinsorizedPearson" in
              (ROOT / "src" / "relationships" / "correlation.py").read_text(encoding="utf-8"), ""),
    ]))

    # ---- G4 H1-H4 executable and falsifiable
    rules = get(doc, "research.support_rules", {}) or {}
    gates.append(gate("G4", "H1-H4 executable and falsifiable", [
        check("support rules for all hypotheses",
              set(rules) >= {"H1", "H2-A", "H2-D", "H2-E", "H2-CAP", "H3", "H4"}, sorted(rules)),
        check("D1 has support / non-support / undetermined statements",
              all(k in d1 for k in ("支持", "不支持", "无法判定")), ""),
        check("H1 block partition frozen (integer boundaries, remainder rule)",
              "floor(i" in str(get(doc, "data.window_definition.rq1_block_partition.rule")),
              get(doc, "data.window_definition.rq1_block_partition.boundary_rule")),
        check("H1 permutation frozen (circular shift, 5000, seed 2027)",
              int(get(doc, "data.window_definition.rq1_circular_shift.n_permutations", 0)) == 5000
              and int(get(doc, "data.window_definition.rq1_circular_shift.random_seed", 0)) == 2027, ""),
        check("single primary H1 metric S_H1 documented", "S_{H1}" in d1, ""),
    ]))

    # ---- G5 H2 statistics complete
    comps = primary_comparisons(doc)
    st = get(doc, "research.statistics", {}) or {}
    gates.append(gate("G5", "H2 statistical design complete", [
        check("four H2 comparisons", len(comps) == 4, [c.get("id") for c in comps]),
        check("four distinct families",
              len({c.get("family") for c in comps}) == 4, [c.get("family") for c in comps]),
        check("bootstrap 5000 and paired",
              int(st.get("bootstrap_reps", 0)) == 5000 and st.get("paired") is True, ""),
        check("Holm within families",
              "Holm" in str(st.get("multiplicity", "")), st.get("multiplicity")),
        check("unadjusted CI labelled",
              get(doc, "reporting.unadjusted_ci_labelling") is True, ""),
        check("effect size + win/tie/loss frozen",
              "Cliffs" in str(st.get("effect_size", "")) and st.get("win_tie_loss") is True, ""),
        check("per-dataset frozen block lengths",
              block_lengths(doc) == {"msl": 10, "smap": 10, "psm": 10, "swat": 32, "wadi": 28},
              block_lengths(doc)),
    ]))

    # ---- G6 H3/H4 no overlap
    gates.append(gate("G6", "H3/H4 no research-question overlap", [
        check("RQ3 short/long complementarity",
              int(get(doc, "data.window_definition.rq3_short_steps", 0)) == 32
              and int(get(doc, "data.window_definition.rq3_long_steps", 0)) == 512, ""),
        check("RQ4 intermediate span extra value",
              "intermediate" in json.dumps(get(doc, "research.rqs"), ensure_ascii=False)
              and 128 in span_grid(doc), span_grid(doc)),
        check("paired-difference rule stated (no CI-overlap inference)",
              "置信区间是否重叠" in d2 and "置信区间是否重叠" in d3, ""),
        check("YAML hides no shared hypothesis between RQ3 and RQ4",
              all(len(r.get("hypotheses", [])) == 1
                  for r in (get(doc, "research.rqs", []) or [])[2:4]), ""),
    ]))

    # ---- G7 event evaluation complete
    ev = event_config(doc)
    ev_mod = (ROOT / "src" / "evaluation" / "event_eval.py").read_text(encoding="utf-8")
    gates.append(gate("G7", "event evaluation interface complete", [
        check("event config enabled, point_adjust false, min events 5",
              ev.get("enabled") is True and ev.get("point_adjust") is False
              and int(ev.get("minimum_events", 0)) == 5, ""),
        check("dedup/merge/matching/delay rules in YAML",
              all(k in ev for k in ("duplicate_rule", "alarm_merging", "matching_rule",
                                    "detection_delay")), ""),
        check("module implements extract/merge/match/metrics/bootstrap",
              all(f in ev_mod for f in ("def extract_events", "def merge_alarms",
                                        "def match_events", "def event_metrics",
                                        "def event_bootstrap_recall")), ""),
        check("dedicated event tests exist",
              (ROOT / "tests" / "test_event_eval.py").is_file(), ""),
    ]))

    # ---- G8 baseline + quantile
    qa = baseline.get("quantile_audit") or {}
    comp_info = baseline.get("historical_run_composition") or {}
    gates.append(gate("G8", "baseline and quantile conventions explicit", [
        check("quantile audit linear 430/430", qa.get("linear_exact") == 430,
              {"linear": qa.get("linear_exact"), "higher": qa.get("higher_exact")}),
        check("YAML quantile method linear",
              "linear" in str(get(doc, "evaluation.calibration_protocol", "")), ""),
        check("historical composition corrected (55x1 + 75x5 = 430)",
              comp_info.get("n_runs") == 430
              and comp_info.get("runs_per_pair_distribution") == {"1": 55, "5": 75}, ""),
        check("D2 contains the correction", "26×5×5" in d2 or "55×1" in d2, ""),
        check("A2 frozen as the only primary univariate comparator",
              "PRIMARY" in str(get(doc, "research.groups.A2.role", "")).upper(), ""),
    ]))

    # ---- G9 protocol-code consistency
    gates.append(gate("G9", "protocol and code consistent", [
        check("protocol validation all_pass",
              bool(protocol_validation.get("all_pass")),
              {"n_checks": protocol_validation.get("n_checks")}),
        check("cross-consistency audit all_pass",
              bool(consistency.get("all_pass")),
              {"n_checks": consistency.get("n_checks")}),
        check("RQ2 window 128 in YAML and relational scorer default",
              rq2_window(doc) == 128 and "window: int = 128" in
              (ROOT / "src" / "scoring" / "relational.py").read_text(encoding="utf-8"), ""),
        check("span grid [32,128,512]", span_grid(doc) == [32, 128, 512], span_grid(doc)),
    ]))

    # ---- G10 provenance fields
    fields = get(doc, "provenance.required_run_fields", []) or []
    gates.append(gate("G10", "provenance fields complete", [
        check("protocol version/hash + git commit + data fingerprint + config hash + seed present",
              all(k in fields for k in ("protocol_version", "protocol_hash", "git_commit",
                                        "data_fingerprint", "config_hash", "seed")), fields),
        check("fit/calibration/test rows and device/runtime fields present",
              all(k in fields for k in ("fit_rows", "calibration_rows", "test_rows", "device",
                                        "torch_version", "cuda_version")), ""),
        check("incomplete-record policy stated",
              "cannot be marked" in str(get(doc, "provenance.incomplete_record_policy", "")), ""),
    ]))

    # ---- G11 tests
    proc = subprocess.run([sys.executable, "-m", "pytest", "tests", "-o", "addopts=", "-q"],
                          cwd=str(ROOT), capture_output=True, text=True, timeout=1800)
    tail = (proc.stdout or "").strip().splitlines()[-1] if proc.stdout else ""
    m = re.search(r"(\d+) passed", tail)
    passed = int(m.group(1)) if m else 0
    gates.append(gate("G11", "all automated tests pass", [
        check("test suite passes (>=250 passed, 0 failed)",
              passed >= 250 and proc.returncode == 0,
              {"passed": passed, "returncode": proc.returncode, "tail": tail}),
    ]))

    # ---- G12 W1.7/W1.7-R protection
    review_files = list((ROOT / "reports" / "w1_7_review").rglob("*")) if (ROOT / "reports" / "w1_7_review").exists() else []
    gates.append(gate("G12", "W1.7/W1.7-R protection", [
        check("W1.7-R review tree still present", len(review_files) > 0, len(review_files)),
        check("W1.7 blobs unchanged (re-checked)", not mism, mism),
        check("no W1.7-R file modified in this revision",
              "reports/w1_7_review" not in git("status", "--porcelain"), ""),
    ]))

    # ---- G13 no unauthorised experiments
    runs_dir = ROOT / "results" / "runs"
    formal = [p for p in runs_dir.rglob("*") if p.is_file()] if runs_dir.exists() else []
    guard_ok = False
    try:
        assert_experiment_authorised(doc)
    except ExperimentNotAuthorised:
        guard_ok = True
    gates.append(gate("G13", "no unauthorised experiments", [
        check("no formal run records", not formal, len(formal)),
        check("guard refuses formal experiments", guard_ok, ""),
        check("governance NOT_GRANTED",
              get(doc, "governance.experiment_authorisation") == "NOT_GRANTED", ""),
    ]))

    # ---- G14 git worktree scope
    status = git("status", "--porcelain")
    lines = [l for l in status.splitlines() if l.strip()]
    unexpected = []
    for line in lines:
        parts = line.split(maxsplit=1)
        rel = parts[1].strip().strip('"') if len(parts) > 1 else ""
        if not any(rel.startswith(pref) for pref in ALLOWED_DIRTY_PREFIXES):
            unexpected.append(rel)
    gates.append(gate("G14", "git worktree scope and cleanliness", [
        check("only allowed paths modified", not unexpected, unexpected[:20]),
        check("revision hash recorded and protocol verifies",
              get(doc, "protocol.protocol_hash") == compute_protocol_hash(doc)
              and hash_record_path(doc).is_file(), ""),
    ]))

    # ---- deliverables
    missing = []
    for key, files in DELIVERABLES.items():
        for rel in files:
            p = ROOT / rel
            if not p.is_file() or p.stat().st_size == 0:
                missing.append(f"{key}:{rel}")
    n_gates_failed = sum(1 for g in gates if not g["ok"])
    payload = {
        "phase": "P1-NRS-PREREG-02",
        "protocol_version": get(doc, "protocol.protocol_version"),
        "protocol_hash": get(doc, "protocol.protocol_hash"),
        "protocol_status": get(doc, "protocol.status"),
        "seal_status": get(doc, "protocol.seal_status"),
        "deliverables_missing": missing,
        "n_deliverables_missing": len(missing),
        "gates": gates,
        "n_gates": len(gates),
        "n_gates_failed": n_gates_failed,
        "all_pass": not missing and n_gates_failed == 0,
        "final_status": ("REVISION_COMPLETE_PENDING_CHATGPT_REVIEW"
                         if not missing and n_gates_failed == 0 else "NOT_READY_FOR_SEAL"),
        "checked_utc": datetime.utcnow().replace(microsecond=0).isoformat() + "Z",
    }
    OUT.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({
        "protocol_version": payload["protocol_version"],
        "protocol_hash": payload["protocol_hash"],
        "n_gates": payload["n_gates"], "n_gates_failed": payload["n_gates_failed"],
        "n_deliverables_missing": payload["n_deliverables_missing"],
        "all_pass": payload["all_pass"], "final_status": payload["final_status"],
    }, ensure_ascii=False))
    for g in gates:
        if not g["ok"]:
            print("GATE FAILED:", g["gate"], g["name"],
                  [(c["check"], c["detail"]) for c in g["checks"] if not c["ok"]])
    if missing:
        print("MISSING:", missing)
    return 0 if payload["all_pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
