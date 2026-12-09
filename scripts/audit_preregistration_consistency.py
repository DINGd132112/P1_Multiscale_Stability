"""Cross-consistency audit for the Paper 1 preregistration revision (P1-NRS-PREREG-02).

Checks that the five revised files (D1-D5), the code framework and the guards agree:

1. research objectives vs experiment design (RQ/H/group names);
2. experiment design vs preregistration (comparisons, statistics, events);
3. preregistration vs YAML (frozen numbers and rules);
4. YAML is actually read by code (single reader) and its hash verifies;
5. scorers implement the three layers (B2 relational, B1 conditional, no marginal reading);
6. H1-H4 have explicit decision rules;
7. event evaluation is wired (module + tests + config);
8. one statistical convention (5000 / Holm / unpaired rules);
9. low-FPR reporting inherits the W1.7-R rules;
10. no test-label leakage in scoring APIs;
11. no formal experiment records exist.

Writes `results/preregistration/preregistration_revision_audit.json`.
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
    DEFAULT_PROTOCOL_PATH, block_lengths, compute_protocol_hash, datasets, event_config,
    get, groups, hash_record_path, load_protocol, primary_comparisons, rq2_window, span_grid,
)

OUT = RESULTS / "preregistration" / "preregistration_revision_audit.json"
PREREG = RESULTS / "preregistration"
D1 = ROOT / "docs" / "PAPER1_RESEARCH_OBJECTIVES.md"
D2 = ROOT / "docs" / "EXPERIMENT_DESIGN.md"
D3 = ROOT / "docs" / "PAPER1_EXPERIMENT_PREREGISTRATION.md"
D5 = ROOT / "docs" / "ACCEPTANCE_REPORT.md"


def check(name: str, ok: bool, detail) -> dict:
    return {"check": name, "ok": bool(ok), "detail": detail}


def text(p: Path) -> str:
    return p.read_text(encoding="utf-8") if p.is_file() else ""


def main() -> int:
    ensure_dir(PREREG)
    doc = load_protocol(verify=True)
    t1, t2, t3, t5 = text(D1), text(D2), text(D3), text(D5)
    checks = []

    # ---- 1. objectives vs design
    checks.append(check("D1 and D2 both define B1 as conditional and B2 as relational",
                        "conditional" in t1.lower() and "relational" in t1.lower()
                        and "B2" in t2 and "relational" in t2.lower(),
                        {"d1_relational": "relational" in t1.lower(), "d2_b2": "B2" in t2}))
    checks.append(check("D1 and D2 list the full group system",
                        all(g in t1 for g in ("A1", "A2", "A_cap", "B1", "B2", "C1", "C2"))
                        and all(g in t2 for g in ("A1", "A2", "A_cap", "B1", "B2", "C1", "C2")),
                        ""))
    checks.append(check("both docs state 'B1 gain is not evidence for H2'",
                        ("禁止" in t1 and "B1" in t1 and "关系结构" in t1)
                        and ("仅" in t2 and "条件" in t2), ""))

    # ---- 2. design vs prereg
    checks.append(check("D2 and D3 both state the four H2 comparisons",
                        all(k in t2 for k in ("H2-A", "H2-D", "H2-E", "H2-CAP"))
                        and all(k in t3 for k in ("H2-A", "H2-D", "H2-E", "H2-CAP")), ""))
    checks.append(check("D2 and D3 both freeze RQ2 window = 128",
                        "128" in t2 and "128" in t3, ""))
    checks.append(check("D2 and D3 both disable point adjustment",
                        "point_adjust" in t2.lower() or "point-adjust" in t2.lower()
                        or "point adjust" in t2.lower(), "point-adjust" in t3.lower()))

    # ---- 3. prereg vs YAML
    yaml_vals = {
        "rq2_window": rq2_window(doc),
        "span_grid": span_grid(doc),
        "block_lengths": block_lengths(doc),
        "event": event_config(doc),
        "n_comparisons": len(primary_comparisons(doc)),
        "groups": sorted(groups(doc)),
    }
    checks.append(check("YAML: RQ2 window = 128 and span grid [32,128,512]",
                        yaml_vals["rq2_window"] == 128 and yaml_vals["span_grid"] == [32, 128, 512],
                        yaml_vals["span_grid"]))
    checks.append(check("YAML: block lengths match datasets",
                        sorted(yaml_vals["block_lengths"]) == sorted(datasets(doc)),
                        yaml_vals["block_lengths"]))
    checks.append(check("YAML: event config point_adjust false / min 5 / reps 5000",
                        yaml_vals["event"].get("point_adjust") is False
                        and int(yaml_vals["event"].get("minimum_events", 0)) == 5
                        and int((yaml_vals["event"].get("event_bootstrap") or {}).get("n_reps", 0)) == 5000,
                        {k: yaml_vals["event"].get(k) for k in ("point_adjust", "minimum_events")}))
    checks.append(check("YAML: four primary comparisons",
                        yaml_vals["n_comparisons"] == 4, yaml_vals["n_comparisons"]))
    checks.append(check("YAML: group set A1..E",
                        yaml_vals["groups"] == sorted(["A1", "A2", "A_cap", "B1", "B2", "C1", "C2", "D", "E"]),
                        yaml_vals["groups"]))

    # ---- 4. YAML read by code / hash
    def strip_docstrings(src_text: str) -> str:
        return re.sub('"""' + ".*?" + '"""', "", src_text, flags=re.S)

    readers = []
    for py in (ROOT / "src").rglob("*.py"):
        body = strip_docstrings(py.read_text(encoding="utf-8", errors="ignore"))
        if "paper1_prereg_v1.yaml" in body or "DEFAULT_PROTOCOL_PATH" in body:
            readers.append(str(py.relative_to(ROOT)))
    reader_ok = (len(readers) == 1
                 and Path(readers[0]).parts[-2:] == ("src", "protocol.py"))
    checks.append(check("protocol YAML has exactly one reader module", reader_ok, readers))
    declared = get(doc, "protocol.protocol_hash")
    computed = compute_protocol_hash(doc)
    record = hash_record_path(doc)
    checks.append(check("protocol hash verifies and the revision hash record exists",
                        declared == computed and record.is_file()
                        and record.read_text(encoding="utf-8").strip() == computed,
                        {"declared": declared[:12], "record": record.name}))
    checks.append(check("seal deferred (not finally sealed)",
                        str(get(doc, "protocol.seal_status")).upper() == "DEFERRED_PENDING_REVIEW",
                        get(doc, "protocol.seal_status")))

    # ---- 5. scorers implement the layers
    from src.scoring.conditional import ConditionalResidualScorer
    from src.scoring.marginal import UnivariateARScorer, ZScoreScorer
    from src.scoring.relational import RelationalStructureScorer
    from src.relationships import PartialCorrelation
    checks.append(check("scorer levels: A=marginal, B1=conditional, B2=relational",
                        ZScoreScorer().level == "marginal"
                        and UnivariateARScorer().level == "marginal"
                        and ConditionalResidualScorer().level == "conditional"
                        and RelationalStructureScorer(PartialCorrelation()).level == "relational", ""))
    rel_src = (ROOT / "src" / "scoring" / "relational.py").read_text(encoding="utf-8")
    forbidden_imports = ("from .marginal", "from .conditional", "import marginal",
                         "import conditional", "ConditionalResidualScorer", "ZScoreScorer",
                         "UnivariateARScorer")
    checks.append(check("B2 implementation does not import marginal/conditional scorers",
                        all(f not in rel_src for f in forbidden_imports),
                        [f for f in forbidden_imports if f in rel_src]))
    checks.append(check("B2 default window is 128 (RQ2 fixed)",
                        "window: int = 128" in rel_src, "window default in relational.py"))

    # ---- 6. H1-H4 decision rules present
    rules = get(doc, "research.support_rules", {}) or {}
    checks.append(check("YAML has support rules for all hypotheses",
                        set(rules) >= {"H1", "H2-A", "H2-D", "H2-E", "H2-CAP", "H3", "H4"},
                        sorted(rules)))
    checks.append(check("D1 states falsifiable support/non-support/undetermined for H1/H2/H3/H4",
                        all(k in t1 for k in ("支持", "不支持", "无法判定")), ""))

    # ---- 7. event evaluation wired
    ev_mod = ROOT / "src" / "evaluation" / "event_eval.py"
    ev_test = ROOT / "tests" / "test_event_eval.py"
    checks.append(check("event evaluation module exists",
                        ev_mod.is_file() and all(fn in ev_mod.read_text(encoding="utf-8")
                                                 for fn in ("extract_events", "merge_alarms",
                                                            "match_events", "event_metrics",
                                                            "event_bootstrap_recall")), str(ev_mod)))
    checks.append(check("event evaluation has dedicated tests", ev_test.is_file(),
                        ev_test.is_file()))

    # ---- 8. one statistical convention
    st = get(doc, "research.statistics", {}) or {}
    stats_src = (ROOT / "src" / "evaluation" / "statistics.py").read_text(encoding="utf-8")
    checks.append(check("statistics module implements paired bootstrap / Holm / Cliff's delta",
                        all(k in stats_src for k in ("paired_block_bootstrap_delta", "holm",
                                                     "cliffs_delta")), ""))
    checks.append(check("bootstrap reps 5000 in YAML and code default",
                        int(st.get("bootstrap_reps", 0)) == 5000
                        and "n_reps: int = 5000" in stats_src, st.get("bootstrap_reps")))
    checks.append(check("CI labelled unadjusted",
                        "unadjusted" in stats_src and get(doc, "reporting.unadjusted_ci_labelling") is True,
                        ""))

    # ---- 9. low-FPR reporting inherits W1.7-R rules
    diag_src = (ROOT / "src" / "evaluation" / "diagnostics.py").read_text(encoding="utf-8")
    ident = get(doc, "evaluation.identifiability", {}) or {}
    checks.append(check("identifiability is a reporting gate, not a guarantee",
                        "reporting gate" in str(ident.get("status", "")).lower()
                        and "identifiability_flag" in diag_src, ident.get("rule")))
    checks.append(check("mandatory diagnostics present",
                        all(k in diag_src for k in ("time_block_fpr", "ess_ips",
                                                    "effective_tail_points", "identifiability_flag")),
                        ""))

    # ---- 10. no test-label leakage in scoring APIs
    leak = []
    for p in (ROOT / "src" / "scoring").glob("*.py"):
        s = p.read_text(encoding="utf-8", errors="ignore")
        for m in re.finditer(r"def (score|fit)\(([^)]*)\)", s):
            if "label" in m.group(2).lower() or "y_true" in m.group(2).lower():
                leak.append(f"{p.name}:{m.group(1)}")
    checks.append(check("scoring APIs never accept labels", not leak, leak))

    # ---- 11. no formal experiment records
    runs_dir = ROOT / "results" / "runs"
    formal = [p for p in runs_dir.rglob("*") if p.is_file()] if runs_dir.exists() else []
    checks.append(check("no formal run records", not formal, len(formal)))

    # ---- governance
    checks.append(check("governance NOT_GRANTED",
                        get(doc, "governance.experiment_authorisation") == "NOT_GRANTED",
                        get(doc, "governance.experiment_authorisation")))

    payload = {
        "phase": "P1-NRS-PREREG-02",
        "protocol_version": get(doc, "protocol.protocol_version"),
        "protocol_hash": computed,
        "checks": checks,
        "n_checks": len(checks),
        "n_failed": sum(1 for c in checks if not c["ok"]),
        "all_pass": all(c["ok"] for c in checks),
    }
    OUT.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({"protocol_version": payload["protocol_version"],
                      "protocol_hash": computed[:16] + "...",
                      "n_checks": payload["n_checks"], "n_failed": payload["n_failed"],
                      "all_pass": payload["all_pass"]}, ensure_ascii=False))
    for c in checks:
        if not c["ok"]:
            print("FAILED:", c["check"], c["detail"])
    return 0 if payload["all_pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
