"""PREREG-05 acceptance: semantic audit S01-S30 + gates G36-G47.

Writes `results/preregistration/preregistration_acceptance_patch_v1_3.json` with:
git base/current commit, protocol version/hash, modified files, test results, semantic matrix,
gate statuses, blocked items and governance state.

A BLOCKED gate (G18) is never reported as PASS.
"""
from __future__ import annotations

import argparse
import inspect
import json
import re
import subprocess
import sys
from pathlib import Path
from unittest import mock

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.common.paths import RESULTS, ensure_dir  # noqa: E402
from src.protocol import (  # noqa: E402
    ExperimentNotAuthorised, assert_experiment_authorised, compute_protocol_hash,
    get, hash_record_path, load_protocol, load_yaml,
)

PREREG = RESULTS / "preregistration"
OUT = PREREG / "preregistration_acceptance_patch_v1_3.json"
BASE_COMMIT = "314d060eb3a71fd418f1655b3b6c264ae59e6324"


def text(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def git(*args) -> str:
    return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True,
                          text=True).stdout.strip()


def check(item, name, ok, detail="") -> dict:
    return {"id": item, "item": name, "ok": bool(ok), "detail": detail}


def _synthetic_labels(n=6000):
    rng = np.random.default_rng(0)
    x = rng.normal(size=(n, 3))
    for t in range(1, n):
        x[t] = 0.6 * x[t - 1] + x[t] * 0.4
    return x


def run_semantic_audit(doc) -> list:
    from src.evaluation import statistics as st
    from src.evaluation.event_eval import match_events
    from src.evaluation.noninferiority import (
        REQUIRED_FPR_METRICS, evaluate_non_inferiority, paired_block_bootstrap_fpr)
    from src.relationships.capacity import capacity_profile
    from src.relationships.stability import (
        PROTOCOL_H1_N_PERMUTATIONS, PROTOCOL_H1_SEED, evaluate_stability, h1_partition,
        h1_shift_range, stability_report)
    import src.relationships.stability as stab

    d1, d2, d3 = text("docs/PAPER1_RESEARCH_OBJECTIVES.md"), text("docs/EXPERIMENT_DESIGN.md"), text(
        "docs/PAPER1_EXPERIMENT_PREREGISTRATION.md")
    eff = text("docs/EFFECT_SIZE_AND_PAIRED_UNIT_AUDIT.md")
    fprd = text("docs/FPR_NONINFERIORITY_DESIGN.md")
    capd = text("docs/CAPACITY_MATCHING_AUDIT.md")
    rows = []
    bp = get(doc, "data.window_definition.rq1_block_partition", {}) or {}
    cs = get(doc, "data.window_definition.rq1_circular_shift", {}) or {}
    su = get(doc, "research.seed_and_statistical_unit", {}) or {}
    stt = get(doc, "research.statistics", {}) or {}
    ev = get(doc, "evaluation.event_evaluation", {}) or {}
    stf = get(doc, "evaluation.fpr_non_inferiority.statistical_test", {}) or {}
    cap = get(doc, "research.groups_capacity", {}) or {}
    comps = get(doc, "research.primary_comparisons", []) or []
    rqs = get(doc, "research.rqs", []) or []

    rows.append(check("S01", "H1 block partition",
                      bp.get("example_103_lengths") == [10, 10, 10, 11, 10, 10, 11, 10, 10, 11]
                      and h1_partition(103, 10)["lengths"] == bp.get("example_103_lengths")))
    rows.append(check("S02", "H1 inclusive shift range",
                      "INCLUSIVE" in str(cs.get("shift_distribution", "")).upper()
                      and h1_shift_range(1000, 100) == (100, 900)))
    rows.append(check("S03", "H1 5000 permutations / seed 2027", int(cs.get("n_permutations", 0)) == 5000
                      and int(cs.get("random_seed", 0)) == 2027
                      and PROTOCOL_H1_N_PERMUTATIONS == 5000 and PROTOCOL_H1_SEED == 2027))
    rows.append(check("S04", "seeds are not independent samples",
                      su.get("primary_unit") == "dataset"
                      and "NEVER" in str(su.get("seed_role", "")).upper()))
    rows.append(check("S05", "D/E per-seed delta then mean",
                      (su.get("seed_aggregation") or {}).get("d_e_ap_aggregation_order")
                      == st.SEED_AGGREGATION_ORDER == "per_seed_delta_then_mean"))
    rows.append(check("S06", "paired non-overlapping block bootstrap",
                      stt.get("bootstrap_type") == "paired_non_overlapping_block_bootstrap"
                      and st.bootstrap_contract()["bootstrap_type"]
                      == "paired_non_overlapping_block_bootstrap"))
    rows.append(check("S07", "FPR one-sided paired bootstrap test",
                      "one-sided" in str(stf.get("method", ""))
                      and float(stf.get("alpha_one_sided", 0)) == 0.05
                      and get(doc, "evaluation.fpr_non_inferiority.margin") is None))
    rows.append(check("S08", "A_cap four-dimension capacity",
                      set((cap.get("dimensions") or {}).keys())
                      == {"parameter_count", "effective_dof", "compute_budget", "input_information"}
                      and capacity_profile("pearson", 5, 10, 128, 1000)["wall_clock"]
                      == "PENDING_AUTHORISED_EXPERIMENT"))
    rows.append(check("S09", "event hit window and max matching",
                      "event_start <= alarm_start <= event_start + delay_tolerance_steps"
                      in str(ev.get("hit_definition")) and callable(match_events)))
    rows.append(check("S10", "Cliff's delta NOT_ESTIMABLE",
                      "NOT_ESTIMABLE" in str((su.get("effect_size_policy") or {}).get("cliffs_delta", ""))
                      and "NOT_ESTIMABLE" in eff))
    rows.append(check("S11", "H2 four necessary comparisons",
                      len(comps) == 4 and all(c.get("left") == "B2" for c in comps)
                      and all(k in d1 for k in ("H2-A", "H2-D", "H2-E", "H2-CAP"))))
    rows.append(check("S12", "H3/H4 split", len(rqs) == 5 and rqs[2].get("hypotheses") == ["H3"]
                      and rqs[3].get("hypotheses") == ["H4"]))
    computed = compute_protocol_hash(load_yaml(ROOT / "configs/protocol/paper1_prereg_v1.yaml"))
    retired = [p.name for p in (ROOT / "configs/protocol").glob("*.retired")]
    rows.append(check("S13", "version and hash", get(doc, "protocol.protocol_version") == "p1-nrs-prereg-v1.3.0"
                      and get(doc, "protocol.protocol_hash") == computed
                      and hash_record_path(doc).is_file()
                      and any("v1.1.0" in r for r in retired)
                      and any("v1.2.0" in r for r in retired), {"retired": retired}))
    guard = False
    try:
        assert_experiment_authorised(doc)
    except ExperimentNotAuthorised:
        guard = True
    runs = ROOT / "results/runs"
    rows.append(check("S14", "governance protection",
                      get(doc, "governance.experiment_authorisation") == "NOT_GRANTED"
                      and get(doc, "protocol.seal_status") == "DEFERRED_PENDING_REVIEW" and guard
                      and not (runs.exists() and any(p.is_file() for p in runs.rglob("*")))))
    code_stab = text("src/relationships/stability.py")
    rows.append(check("S15", "no legacy H1 defaults",
                      "n_reps: int = 500" not in code_stab
                      and "rng.integers(1, n)" not in code_stab))
    rows.append(check("S16", "no conflicting legacy definitions in D2/D3",
                      "Cliffs delta over seed-level paired differences" not in d2
                      and "delta <= margin" not in d2 and "delta <= margin" not in d3))
    rows.append(check("S17", "cross-dataset W/T/L and direction consistency",
                      "W/T/L" in eff and st.paired_effect_summary(
                          {"a": 0.1, "b": -0.1, "c": 0.2, "d": 0.0, "e": 0.3})
                      ["win_tie_loss"]["win"] == 3))
    rows.append(check("S18", "YAML version metadata",
                      get(doc, "protocol.protocol_version") == "p1-nrs-prereg-v1.3.0"
                      and get(doc, "protocol.acceptance_patch") == "PREREG-05"
                      and get(doc, "project.research_phase", "").startswith("P1-NRS-PREREG-05")
                      and "v1.3.0" in "\n".join(
                          text("configs/protocol/paper1_prereg_v1.yaml").splitlines()[:4])
                      and "PREREG-05" in "\n".join(
                          text("configs/protocol/paper1_prereg_v1.yaml").splitlines()[:4])))
    rows.append(check("S19", "D2 version metadata",
                      "修订版 v1.3" in d2 and "P1-NRS-PREREG-05" in d2))
    rows.append(check("S20", "D3 version metadata",
                      "修订版 v1.3" in d3 and "P1-NRS-PREREG-05" in d3
                      and "p1-nrs-prereg-v1.3.0" in d3))
    rows.append(check("S21", "protocol.py version metadata",
                      "v1.3.0" in text("src/protocol.py") and "PREREG-05" in text("src/protocol.py")))
    rows.append(check("S22", "validate_protocol.py version metadata",
                      "PREREG-05" in text("scripts/validate_protocol.py")
                      and "v1.3.0" in text("scripts/validate_protocol.py")))
    rows.append(check("S23", "FPR design document metadata",
                      "PREREG-05" in fprd and "v1.3.0" in fprd))

    # S24 H1 p-value denominator consistency (behavioural)
    fake_null = {"n_permutations_requested": 5000, "n_permutations_effective": 5000,
                 "n_permutations_failed": 0, "seed": 2027, "block_len": 600,
                 "permutation_failures": [], "shift_distribution": "uniform_integer_inclusive",
                 "shift_min": 600, "shift_max": 5400, "values": [0.0] * 5000,
                 "shifts_first_rep": [600, 600, 600], "mean": 0.0, "q95": 0.0}
    X = _synthetic_labels()
    with mock.patch.object(stab, "circular_shift_null", lambda *a, **k: dict(fake_null)):
        ok_eval = stab.evaluate_stability(X, __import__(
            "src.relationships", fromlist=["PearsonCorrelation"]).PearsonCorrelation())
    rows.append(check("S24", "H1 p-value denominator fixed at 5001",
                      int(cs.get("p_value_denominator", 0)) == 5001
                      and ok_eval["p_value_denominator"] == 5001
                      and ok_eval["empirical_p"] == (1 + 0) / 5001
                      and "5001" in str(cs.get("p_value_rule_full", "")),
                      {"empirical_p": ok_eval["empirical_p"]}))

    # S25 failed permutation -> NOT_IDENTIFIABLE (behavioural)
    f4999 = dict(fake_null)
    failure = {"permutation": 1, "reason": "LinAlgError", "message": "injected estimator failure"}
    f4999.update({"n_permutations_effective": 4999, "n_permutations_failed": 1,
                  "permutation_failures": [failure]})
    with mock.patch.object(stab, "circular_shift_null", lambda *a, **k: dict(f4999)):
        bad_eval = stab.evaluate_stability(X, __import__(
            "src.relationships", fromlist=["PearsonCorrelation"]).PearsonCorrelation())
    rows.append(check("S25", "failed permutation -> NOT_IDENTIFIABLE",
                      bad_eval["status"] == "NOT_IDENTIFIABLE"
                      and bad_eval["empirical_p"] is None
                      and bad_eval["cliffs_delta_descriptive"] is None
                      and bad_eval["permutation_failures"] == [failure]
                      and "NOT_IDENTIFIABLE" in str(cs.get("failure_rule", ""))))

    # S26 FPR required metric completeness (behavioural)
    y_nf = np.zeros(1000, dtype=int)
    y_nf[:80] = 1
    am = np.zeros(1000, dtype=bool)
    ar = np.zeros(1000, dtype=bool)
    am[100:110] = True
    ar[110:112] = True
    partial = evaluate_non_inferiority(y_nf, am, ar,
                                       margin={"abs": 0.01, "rel": 2.0, "burden": 100.0})
    rows.append(check("S26", "FPR incomplete margin -> INVALID_CONFIGURATION",
                      partial["status"] == "INVALID_CONFIGURATION"
                      and set(stf.get("required_metrics") or []) == set(REQUIRED_FPR_METRICS)))

    # S27 empty margin rejected
    empty = evaluate_non_inferiority(y_nf, am, ar, margin={})
    rows.append(check("S27", "FPR empty margin rejected",
                      empty["status"] == "INVALID_CONFIGURATION" and empty["non_inferior"] is None))

    # S28 absolute/burden unit consistency (behavioural)
    bad = evaluate_non_inferiority(y_nf, am, ar,
                                   margin={"abs": 0.01, "rel": 2.0, "burden": 150.0,
                                           "block_max": 0.1})
    good = evaluate_non_inferiority(y_nf, am, ar,
                                    margin={"abs": 0.01, "rel": 2.0, "burden": 100.0,
                                            "block_max": 0.1})
    rows.append(check("S28", "absolute/burden unit consistency",
                      bad["status"] == "INVALID_CONFIGURATION"
                      and good["status"] != "INVALID_CONFIGURATION"
                      and "10000" in str(stf.get("unit_consistency_rule"))))

    # S29 D/E exact five-seed completeness (behavioural)
    ok_seed = st.validate_seed_set([42, 43, 44, 45, 46])
    rejects = []
    for bad_seeds in ([43, 44, 45, 46], [42, 43, 44, 45], [42, 42, 43, 44, 45],
                      [42, 43, 44, 45, 46, 47]):
        try:
            st.validate_seed_set(bad_seeds)
            rejects.append(False)
        except st.IncompleteSeedSetError:
            rejects.append(True)
    rows.append(check("S29", "D/E exact five-seed set",
                      ok_seed == [42, 43, 44, 45, 46] and all(rejects)
                      and (su.get("seed_aggregation") or {}).get("required_seeds")
                      == [42, 43, 44, 45, 46], {"rejects": rejects}))

    # S30 governance state consistency
    freeze_doc = ROOT / "docs/FINAL_FREEZE_STATUS.md"
    freeze_ok = freeze_doc.is_file() and "OPEN_EXTERNAL" in freeze_doc.read_text(
        encoding="utf-8", errors="ignore")
    rows.append(check("S30", "governance state consistency",
                      get(doc, "governance.experiment_authorisation") == "NOT_GRANTED"
                      and get(doc, "protocol.seal_status") == "DEFERRED_PENDING_REVIEW"
                      and get(doc, "evaluation.fpr_non_inferiority.status")
                      == "BLOCKED_PENDING_OWNER_DECISION" and freeze_ok))
    return rows


def run_tests() -> dict:
    proc = subprocess.run([sys.executable, "-m", "pytest", "tests", "-o", "addopts=", "-q"],
                          cwd=str(ROOT), capture_output=True, text=True, timeout=1800)
    tail = (proc.stdout or "").strip().splitlines()[-1] if proc.stdout else ""
    m = re.search(r"(\d+) passed", tail)
    skipped = re.search(r"(\d+) skipped", tail)
    return {"passed": int(m.group(1)) if m else 0,
            "skipped": int(skipped.group(1)) if skipped else 0,
            "returncode": proc.returncode, "tail": tail}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=OUT, help="acceptance report path")
    args = parser.parse_args()
    ensure_dir(PREREG)
    doc = load_protocol(verify=True)
    semantic = run_semantic_audit(doc)
    tests = run_tests()
    gates = []

    # G36 H1 p-value denominator
    from src.relationships.stability import evaluate_stability
    cs = get(doc, "data.window_definition.rq1_circular_shift", {}) or {}
    g36 = (int(cs.get("p_value_denominator", 0)) == 5001
           and "5001" in str(cs.get("p_value_rule_full", ""))
           and "n_permutations" not in inspect.signature(evaluate_stability).parameters)
    gates.append({"gate": "G36", "name": "H1 p-value denominator", "status": "PASS" if g36 else "FAIL",
                  "evidence": {"denominator": cs.get("p_value_denominator"),
                               "all_permutations_required": cs.get("all_permutations_required")}})

    # G37 / G38 / G39 / G40 FPR
    from src.evaluation.noninferiority import (
        REQUIRED_FPR_METRICS, evaluate_non_inferiority, paired_block_bootstrap_fpr)
    y = np.zeros(1000, dtype=int)
    y[:80] = 1
    am = np.zeros(1000, dtype=bool)
    ar = np.zeros(1000, dtype=bool)
    am[100:130] = True
    ar[110:112] = True
    empty = evaluate_non_inferiority(y, am, ar, margin={})
    g37 = empty["status"] == "INVALID_CONFIGURATION" and empty["non_inferior"] is None
    gates.append({"gate": "G37", "name": "FPR empty-margin guard",
                  "status": "PASS" if g37 else "FAIL", "evidence": empty["status"]})
    incomplete = evaluate_non_inferiority(y, am, ar,
                                          margin={"abs": 0.01, "rel": 2.0, "burden": 100.0})
    g38 = (incomplete["status"] == "INVALID_CONFIGURATION"
           and set(REQUIRED_FPR_METRICS) == {"abs", "rel", "burden", "block_max"})
    gates.append({"gate": "G38", "name": "FPR four-metric completeness",
                  "status": "PASS" if g38 else "FAIL", "evidence": incomplete["status"]})
    boot = paired_block_bootstrap_fpr(y, am, ar, n_blocks=10, n_reps=300, seed=7)
    point, upper = float(boot["point"]["abs"]), float(boot["upper"]["abs"])
    abs_m = (point + upper) / 2.0
    margin = {"abs": abs_m, "rel": max(float(boot["upper"]["rel"]) * 1.1, 1.0) + 0.1,
              "burden": 10_000.0 * abs_m,
              "block_max": float(boot["upper"]["block_max"]) * 1.1 + 0.1}
    res = evaluate_non_inferiority(y, am, ar, margin=margin, n_reps=300, seed=7)
    g39 = res["status"] == "FAIL" and res["checks"]["abs"]["pass"] is False
    gates.append({"gate": "G39", "name": "FPR one-sided upper-bound decision",
                  "status": "PASS" if g39 else "FAIL",
                  "evidence": {"point": point, "upper": upper, "margin_abs": abs_m,
                               "status": res["status"]}})
    bad_unit = evaluate_non_inferiority(y, am, ar,
                                        margin={"abs": 0.01, "rel": 2.0, "burden": 150.0,
                                                "block_max": 0.1})
    good_unit = evaluate_non_inferiority(y, am, ar,
                                         margin={"abs": 0.01, "rel": 2.0, "burden": 100.0,
                                                 "block_max": 0.1})
    g40 = (bad_unit["status"] == "INVALID_CONFIGURATION"
           and good_unit["status"] != "INVALID_CONFIGURATION")
    gates.append({"gate": "G40", "name": "absolute/burden unit consistency",
                  "status": "PASS" if g40 else "FAIL", "evidence": bad_unit["status"]})

    # G42 D/E exact five seeds
    from src.evaluation.statistics import (REQUIRED_SEEDS, IncompleteSeedSetError,
                                           validate_seed_set)
    ok = validate_seed_set(REQUIRED_SEEDS) == [42, 43, 44, 45, 46]
    bads = [[43, 44, 45, 46], [42, 43, 44, 45], [42, 42, 43, 44], [42, 43, 44, 45, 46, 47]]
    rejected = all(_rejects(validate_seed_set, IncompleteSeedSetError, b) for b in bads)
    g42 = ok and rejected
    gates.append({"gate": "G42", "name": "D/E exact five seeds",
                  "status": "PASS" if g42 else "FAIL", "evidence": {"rejects": rejected}})

    # G43 documentation version consistency
    d1 = text("docs/PAPER1_RESEARCH_OBJECTIVES.md")
    d2 = text("docs/EXPERIMENT_DESIGN.md")
    d3 = text("docs/PAPER1_EXPERIMENT_PREREGISTRATION.md")
    g43 = all("v1.3" in d for d in (d1, d2, d3)) and "PREREG-05" in d3
    gates.append({"gate": "G43", "name": "document version consistency",
                  "status": "PASS" if g43 else "FAIL",
                  "evidence": {"D1": "v1.3" in d1, "D2": "v1.3" in d2, "D3": "PREREG-05" in d3}})

    # G44 semantic audit
    g44 = all(r["ok"] for r in semantic) and len(semantic) == 30
    gates.append({"gate": "G44", "name": "semantic audit S01-S30",
                  "status": "PASS" if g44 else "FAIL",
                  "evidence": {"items": len(semantic),
                               "failed": [r["id"] for r in semantic if not r["ok"]]}})

    # G45 full test suite
    g45 = tests["returncode"] == 0 and tests["passed"] >= 350
    gates.append({"gate": "G45", "name": "complete test suite",
                  "status": "PASS" if g45 else "FAIL", "evidence": tests})

    # G46 Git delivery (remote branch exists and is an ancestor of local HEAD; clean tree)
    branch = git("rev-parse", "--abbrev-ref", "HEAD")
    head = git("rev-parse", "HEAD")
    status = git("status", "--porcelain")
    remote_head = git("ls-remote", "origin", f"refs/heads/{branch}").split()
    remote_head = remote_head[0] if remote_head else ""
    ancestor = False
    if remote_head:
        ancestor = subprocess.run(["git", "-C", str(ROOT), "merge-base", "--is-ancestor",
                                   remote_head, head]).returncode == 0
    g46 = (branch == "p1-nrs-acceptance-patch-05" and remote_head != "" and ancestor
           and status == "")
    gates.append({"gate": "G46", "name": "Git delivery", "status": "PASS" if g46 else "FAIL",
                  "evidence": {"branch": branch, "local_head": head,
                               "remote_head": remote_head, "clean": status == ""}})

    # G47 governance
    guard = False
    try:
        assert_experiment_authorised(doc)
    except ExperimentNotAuthorised:
        guard = True
    runs = ROOT / "results/runs"
    no_runs = not (runs.exists() and any(p.is_file() for p in runs.rglob("*")))
    g47 = (get(doc, "governance.experiment_authorisation") == "NOT_GRANTED"
           and get(doc, "protocol.seal_status") == "DEFERRED_PENDING_REVIEW"
           and get(doc, "evaluation.fpr_non_inferiority.status")
           == "BLOCKED_PENDING_OWNER_DECISION" and guard and no_runs)
    gates.append({"gate": "G47", "name": "governance protection",
                  "status": "PASS" if g47 else "FAIL",
                  "evidence": {"authorisation": get(doc, "governance.experiment_authorisation"),
                               "seal": get(doc, "protocol.seal_status"),
                               "G18": get(doc, "evaluation.fpr_non_inferiority.status"),
                               "guard_refuses": guard, "formal_runs": not no_runs}})

    # G41 formal H1 entry protection (behavioural, uses mock)
    from unittest import mock
    import src.relationships.stability as stab
    from src.relationships import PearsonCorrelation
    fake_null = {"n_permutations_requested": 5000, "n_permutations_effective": 5000,
                 "n_permutations_failed": 0, "seed": 2027, "block_len": 600,
                 "permutation_failures": [], "shift_distribution": "uniform_integer_inclusive",
                 "shift_min": 600, "shift_max": 5400, "values": [0.0] * 5000,
                 "shifts_first_rep": [600] * 3, "mean": 0.0, "q95": 0.0}
    seen = {}

    def _fake(X, est, **kw):
        seen.update(kw)
        return dict(fake_null)

    with mock.patch.object(stab, "circular_shift_null", _fake):
        out = stab.evaluate_stability(_synthetic_labels(), PearsonCorrelation())
    sig = inspect.signature(stab.evaluate_stability)
    g41 = (out["p_value_denominator"] == 5001 and seen.get("n_permutations") == 5000
           and seen.get("seed") == 2027
           and seen["k_blocks"] == 10 and seen["block_len"] is None
           and list(sig.parameters) == ["X_fit", "estimator"])
    gates.append({"gate": "G41", "name": "H1 formal-entry protection",
                  "status": "PASS" if g41 else "FAIL", "evidence": seen})

    # G18 preserved blocked status
    gates.append({"gate": "G18", "name": "FPR non-inferiority margin",
                  "status": "BLOCKED_PENDING_OWNER_DECISION",
                  "evidence": {"margin": get(doc, "evaluation.fpr_non_inferiority.margin")}})

    n_fail = sum(1 for g in gates if g["status"] == "FAIL")
    n_blocked = sum(1 for g in gates if g["status"].startswith("BLOCKED"))
    final = ("REVISION_COMPLETE_PENDING_OWNER_DECISION_AND_CHATGPT_REVIEW"
             if n_fail == 0 and n_blocked else "REVISION_PARTIAL_BLOCKED")
    payload = {
        "phase": "P1-NRS-PREREG-05 Acceptance Patch",
        "protocol_version": get(doc, "protocol.protocol_version"),
        "protocol_hash": get(doc, "protocol.protocol_hash"),
        "base_commit": BASE_COMMIT,
        "current_commit": head,
        "branch": branch,
        "seal_status": get(doc, "protocol.seal_status"),
        "experiment_authorisation": get(doc, "governance.experiment_authorisation"),
        "g18_status": get(doc, "evaluation.fpr_non_inferiority.status"),
        "semantic_audit": {"matrix": semantic, "n_items": len(semantic),
                           "n_failed": sum(1 for r in semantic if not r["ok"]),
                           "all_pass": all(r["ok"] for r in semantic)},
        "gates": gates,
        "n_gates": len(gates), "n_failed": n_fail, "n_blocked": n_blocked,
        "tests": tests,
        "final_status": final,
        "known_blocked": ["G18 FPR non-inferiority margin (owner decision)",
                          "final_freeze.json OPEN_EXTERNAL"],
    }
    ensure_dir(args.output.parent)
    args.output.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({"protocol_version": payload["protocol_version"],
                      "protocol_hash": payload["protocol_hash"],
                      "n_semantic": len(semantic),
                      "semantic_failed": payload["semantic_audit"]["n_failed"],
                      "n_gates": len(gates), "n_failed": n_fail, "n_blocked": n_blocked,
                      "tests": tests["tail"], "final_status": final}, ensure_ascii=False))
    for g in gates:
        if g["status"] != "PASS":
            print(g["gate"], g["status"], g["name"], g["evidence"])
    return 0 if n_fail == 0 else 1


def _rejects(fn, exc, value) -> bool:
    try:
        fn(value)
        return False
    except exc:
        return True


if __name__ == "__main__":
    sys.exit(main())
