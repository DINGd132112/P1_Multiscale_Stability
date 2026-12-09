"""PREREG-07-FINAL-AUDIT / W7: final admission acceptance gates G89-G93.

The original PREREG-07 acceptance gates (G71-G88) are preserved verbatim in
``results/prereg07/acceptance.json``; they are *not* rewritten here.  This script adds the
final-admission audit gates:

===========  ==========================================================================
Gate         Meaning
===========  ==========================================================================
G89          Protocol split consistency (protocol == implementation == cached split ==
             run records == H1 Fit block; cache keys separate splits; historical
             baseline-protocol boundary explicit).  **The key blocking gate.**
G90          WADI H1 execution-record consistency (thread pool, 5000/5000, seed 2027,
             denominator 5001, shift table == serial RNG, frozen statistic unchanged;
             the training report no longer contradicts the record).
G91          Git evidence-chain completeness (the four original PREREG-07 commits exist
             and are unchanged, master untouched, audit branch based on the pre-audit
             head, baseline + provenance documents present, audit branch on the remote).
G92          FPR owner-decision material completeness.  PASS means the material is
             complete, **not** that G18 passed; the margin must stay null.
G93          Formal Test authorisation request completeness.  PASS means the application
             is complete, **not** that Test is authorised.
===========  ==========================================================================

A G89 FAIL can never be softened into a PASS by this script; G92/G93 PASS never grants
anything and never changes the governance state.

Output: ``results/prereg07/final_audit_acceptance.json``
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.common.paths import RESULTS  # noqa: E402
from src.protocol import get, load_protocol  # noqa: E402

P7 = RESULTS / "prereg07"
RUNS = RESULTS / "runs"
DATASETS = ["swat", "psm", "msl", "smap", "wadi"]
ORIGINAL_COMMITS = {
    "f92f1e3": "SMAP/WADI data recovery",
    "4823c53": "five-dataset training-stage runs",
    "89702c6": "provenance / risk / acceptance evidence",
    "71b3359": "acceptance status after branch push",
}
PRE_AUDIT_HEAD = "71b3359db2b69a4502271dd95fe1d556e20323bb"
MASTER_HEAD = "314d060eb3a71fd418f1655b3b6c264ae59e6324"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(8 * 1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def read_json(path: Path, default=None):
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else default


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8") if path.is_file() else ""


def rel(path: Path) -> str:
    try:
        return Path(path).resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return Path(path).resolve().as_posix()


def git(*args) -> str:
    out = subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True)
    return out.stdout.strip()


def gate(gid, name, status, evidence, **extra):
    payload = {"gate": gid, "name": name, "status": status, "evidence": evidence}
    payload.update(extra)
    return payload


# --------------------------------------------------------------------------- G89
def g89(doc):
    out = read_json(P7 / "g89_split_consistency.json")
    if not out:
        return gate("G89", "Protocol split consistency", "BLOCKED",
                    {"reason": "results/prereg07/g89_split_consistency.json missing; run "
                               "scripts/verify_prereg07_g89.py"}, outputs=[
                        "scripts/verify_prereg07_g89.py"])
    protocol_hash = get(doc, "protocol.protocol_hash")
    problems = []
    if out.get("protocol_hash") != protocol_hash:
        problems.append("G89 record was computed against a different protocol hash")
    recorded_code = ((out.get("evidence") or {}).get("code") or {}).get("source_sha256") or {}
    for relpath, digest in recorded_code.items():
        actual = sha256_file(ROOT / relpath) if (ROOT / relpath).is_file() else None
        if actual != digest:
            problems.append(f"G89 record is stale for {relpath}")
    recorded_yaml = (out.get("evidence") or {}).get("protocol_yaml_sha256")
    if recorded_yaml != sha256_file(ROOT / "configs/protocol/paper1_prereg_v1.yaml"):
        problems.append("G89 record is stale against the protocol YAML")
    status = out.get("status")
    if problems:
        status = "BLOCKED"
    summary = {
        "status_as_recorded": out.get("status"),
        "n_failed": out.get("n_failed"),
        "n_blocked": out.get("n_blocked"),
        "failed_checks": [c["id"] for c in out.get("checks", []) if c["status"] == "FAIL"],
        "blocked_checks": [c["id"] for c in out.get("checks", []) if c["status"] == "BLOCKED"],
        "owner_decision": out.get("owner_decision"),
        "split_provenance_audit": out.get("split_provenance_audit"),
        "record": rel(P7 / "g89_split_consistency.json"),
        "stale_problems": problems,
    }
    return gate("G89", "Protocol split consistency", status, summary,
                pass_condition=out.get("pass_condition"),
                fail_condition=out.get("fail_condition"),
                blocked_condition=out.get("blocked_condition"),
                output=rel(P7 / "g89_split_consistency.json"))


# --------------------------------------------------------------------------- G90
def g90():
    h1_paths = sorted((RESULTS / "prereg06/h1").glob("*/h1.json"))
    wadi = None
    for p in h1_paths:
        payload = read_json(p)
        if payload and payload.get("dataset") == "wadi":
            wadi = (payload, p)
    if not wadi:
        return gate("G90", "WADI H1 execution record consistency", "BLOCKED",
                    {"reason": "WADI h1.json not found"})
    payload, path = wadi
    res = payload.get("result") or {}
    ex = res.get("execution") or {}
    checks = {
        "thread_pool": ex.get("mode") == "thread_pool",
        "workers_ge_2": isinstance(ex.get("workers"), int) and ex["workers"] >= 2,
        "shift_table_matches_serial": ex.get("shift_table_matches_serial") is True,
        "permutations_effective_5000": res.get("n_permutations_effective") == 5000,
        "permutations_failed_0": res.get("n_permutations_failed") == 0,
        "seed_2027": res.get("seed") == 2027,
        "denominator_5001": res.get("p_value_denominator") == 5001,
        "ten_blocks": len(res.get("slices") or []) == 10,
        "blocks_cover_fit": bool(res.get("slices"))
        and int(res["slices"][-1][1]) == int(payload.get("n_fit")),
        "test_accessed_false": payload.get("test_accessed") is False,
        "status_ok": res.get("status") == "OK",
    }
    training_report = read_text(ROOT / "docs/PREREG_07_TRAINING_REPORT.md")
    doc_consistent = ("线程池" in training_report and "thread_pool" in training_report
                      and "parallel_processes" not in training_report
                      and "多进程并行" not in training_report)
    checks["training_report_consistent"] = doc_consistent
    audit_doc = ROOT / "docs/PREREG_07_WADI_H1_EXECUTION_AUDIT.md"
    checks["execution_audit_doc_present"] = audit_doc.is_file()
    ok = all(checks.values())
    return gate("G90", "WADI H1 execution record consistency",
                "PASS" if ok else "FAIL",
                {"checks": checks, "h1_record": rel(path),
                 "h1_sha256": sha256_file(path),
                 "training_report_sha256": sha256_file(
                     ROOT / "docs/PREREG_07_TRAINING_REPORT.md"),
                 "execution_audit_doc": rel(audit_doc) if audit_doc.is_file() else None},
                pass_condition="all WADI H1 execution fields match the frozen statistic and "
                               "the documentation no longer contradicts the record",
                fail_condition="a field disagrees with h1.json or the documentation "
                               "contradicts the record",
                blocked_condition="the WADI H1 record is missing",
                output=None)


# --------------------------------------------------------------------------- G91
def g91():
    baseline = read_json(P7 / "final_audit_baseline.json")
    provenance_doc = ROOT / "docs/PREREG_07_GIT_PROVENANCE_AUDIT.md"
    baseline_doc = ROOT / "docs/PREREG_07_FINAL_AUDIT_BASELINE.md"
    branch = git("rev-parse", "--abbrev-ref", "HEAD")
    head = git("rev-parse", "HEAD")
    master = git("rev-parse", "master")
    commits = {}
    problems = []
    for short, role in ORIGINAL_COMMITS.items():
        full = git("rev-parse", "--verify", f"{short}^{{commit}}")
        subject = git("show", "-s", "--format=%s", short) if full else ""
        commits[short] = {"exists": bool(full), "full": full, "subject": subject,
                          "role": role}
        if not full:
            problems.append(f"original commit {short} missing")
        else:
            actual = git("rev-parse", "--verify", f"{short}^{{commit}}")
            if not actual.startswith(short):
                problems.append(f"commit {short} does not resolve to itself")
    base_ancestor = subprocess.run(
        ["git", "-C", str(ROOT), "merge-base", "--is-ancestor", PRE_AUDIT_HEAD, head]
    ).returncode == 0
    if not base_ancestor:
        problems.append("the audit HEAD is not a descendant of the pre-audit head 71b3359")
    if master != MASTER_HEAD:
        problems.append(f"master moved: {master} != {MASTER_HEAD}")
    if not baseline:
        problems.append("results/prereg07/final_audit_baseline.json missing")
    if not provenance_doc.is_file():
        problems.append("docs/PREREG_07_GIT_PROVENANCE_AUDIT.md missing")
    if not baseline_doc.is_file():
        problems.append("docs/PREREG_07_FINAL_AUDIT_BASELINE.md missing")
    remote_head = git("rev-parse", "origin/p1-nrs-prereg-07-final-audit")
    remote_ok = bool(remote_head)
    remote_contains_base = False
    if remote_ok:
        remote_contains_base = subprocess.run(
            ["git", "-C", str(ROOT), "merge-base", "--is-ancestor",
             PRE_AUDIT_HEAD, remote_head]).returncode == 0
        if not remote_contains_base:
            problems.append("the remote audit branch does not contain the pre-audit head")
    evidence = {
        "branch": branch, "head": head, "pre_audit_head": PRE_AUDIT_HEAD,
        "master": master, "master_expected": MASTER_HEAD,
        "original_commits": commits,
        "remote_audit_branch": "origin/p1-nrs-prereg-07-final-audit",
        "remote_audit_head": remote_head or None,
        "remote_contains_pre_audit_head": remote_contains_base,
        "baseline_json": rel(P7 / "final_audit_baseline.json") if baseline else None,
        "provenance_doc": rel(provenance_doc) if provenance_doc.is_file() else None,
        "problems": problems,
    }
    if problems:
        status = "FAIL"
    elif not remote_ok:
        status = "BLOCKED"
    else:
        status = "PASS"
    return gate("G91", "Git evidence-chain completeness", status, evidence,
                pass_condition="the four original commits exist unchanged, master is "
                               "untouched, the audit branch descends from the pre-audit "
                               "head, baseline + provenance documents exist, and the audit "
                               "branch is pushed",
                fail_condition="a commit was rewritten/missing, master moved, or the branch "
                               "does not descend from the pre-audit head",
                blocked_condition="the audit branch has not been pushed yet",
                output=None)


# --------------------------------------------------------------------------- G92
def g92(doc):
    path = ROOT / "docs/PREREG_07_FPR_OWNER_DECISION.md"
    text = read_text(path)
    margin = get(doc, "evaluation.fpr_non_inferiority.margin")
    g18 = get(doc, "evaluation.fpr_non_inferiority.status")
    tokens = {
        "four_metrics": all(t in text for t in ("`abs`", "`rel`", "`burden`", "`block_max`")),
        "abs": "abs" in text, "rel": "rel" in text,
        "burden": "burden" in text, "block_max_token": "block_max" in text,
        "absolute_definition": ("absolute" in text.lower()) or ("绝对" in text),
        "relative_definition": ("relative" in text.lower()) or ("相对" in text),
        "burden_unit": ("10,000" in text) or ("10000" in text) or ("一万" in text),
        "block_max_definition": ("maximum" in text.lower()) or ("最大时间块" in text),
        "bootstrap_5000": "5000" in text,
        "blocks_10": "10" in text,
        "min_valid_reps_200": "200" in text,
        "one_sided": ("单侧" in text) or ("one-sided" in text.lower()),
        "joint_rule": ("EVERY" in text.upper()) or ("全部" in text),
        "unit_consistency": "10000" in text,
        "nonsignificance_forbidden": ("非劣" in text) and (
            "不显著" in text or "non-significant" in text.lower()),
        "owner_pending": "OWNER_DECISION = PENDING" in text,
        "margin_null": "margin = null" in text,
        "g18_blocked": "BLOCKED_PENDING_OWNER_DECISION" in text,
        "blank_decision_block": ("决策日期" in text) and ("决策人" in text),
    }
    governance_ok = (margin is None and g18 == "BLOCKED_PENDING_OWNER_DECISION")
    ok = path.is_file() and all(tokens.values()) and governance_ok
    if not path.is_file():
        problems = ["docs/PREREG_07_FPR_OWNER_DECISION.md missing"]
    else:
        problems = [k for k, v in tokens.items() if not v]
    if not governance_ok:
        problems.append("protocol margin/G18 state changed without owner decision")
    return gate("G92", "FPR owner-decision material completeness",
                "PASS" if ok else "FAIL",
                {"tokens": tokens, "margin": margin, "g18_status": g18,
                 "problems": problems, "doc": rel(path) if path.is_file() else None,
                 "doc_sha256": sha256_file(path) if path.is_file() else None},
                pass_condition="the owner-decision material covers the four metrics, the "
                               "frozen statistical method and a blank decision block, while "
                               "margin stays null and G18 stays BLOCKED_PENDING_OWNER_DECISION",
                fail_condition="the material is incomplete or the margin / governance state "
                               "was changed without an owner decision",
                blocked_condition="never; missing material is a FAIL for this gate",
                note="G92 PASS means the material is complete. It does NOT mean G18 passed "
                     "and it does NOT freeze any margin.",
                output=None)


# --------------------------------------------------------------------------- G93
def g93(doc):
    path = ROOT / "docs/PREREG_07_FINAL_TEST_AUTHORIZATION_REQUEST.md"
    text = read_text(path)
    tokens = {
        "not_an_authorisation": ("本文档不授予任何权限" in text) or (
            "不授予" in text and "申请" in text),
        "ready_section": ("就绪" in text) or ("已就绪" in text),
        "not_ready_section": ("未就绪" in text) or ("NOT-ready" in text),
        "g89_fail_recorded": "G89" in text and "FAIL" in text,
        "margin_not_frozen": ("margin" in text) and ("null" in text),
        "authoriser_field": "授权人" in text,
        "authorisation_time_field": "授权时间" in text,
        "protocol_version_field": "协议版本" in text,
        "protocol_hash_field": ("协议 Hash" in text) or ("程序 hash" in text)
        or ("协议 hash" in text.lower()) or ("protocol_hash" in text),
        "allowed_datasets_field": "允许" in text and ("数据集" in text),
        "comparison_families_field": "比较族" in text,
        "statistical_tests_field": "统计检验" in text,
        "do_not_change_field": ("不得修改" in text) or ("不允许修改" in text),
        "h2_not_run": "H2" in text,
        "h3_h4_not_run": "H3" in text and "H4" in text,
        "test_not_authorised": ("NOT_GRANTED" in text) or ("未授权" in text),
    }
    governance_ok = (
        get(doc, "governance.experiment_authorisation") == "NOT_GRANTED"
        and get(doc, "protocol.seal_status") == "DEFERRED_PENDING_REVIEW"
        and get(doc, "evaluation.fpr_non_inferiority.status")
        == "BLOCKED_PENDING_OWNER_DECISION")
    problems = [k for k, v in tokens.items() if not v]
    if not governance_ok:
        problems.append("governance state changed without an authorisation file")
    ok = path.is_file() and not problems
    return gate("G93", "Formal Test authorisation request completeness",
                "PASS" if ok else "FAIL",
                {"tokens": tokens, "problems": problems,
                 "doc": rel(path) if path.is_file() else None,
                 "doc_sha256": sha256_file(path) if path.is_file() else None,
                 "governance": {
                     "experiment_authorisation": get(
                         doc, "governance.experiment_authorisation"),
                     "seal_status": get(doc, "protocol.seal_status"),
                     "g18": get(doc, "evaluation.fpr_non_inferiority.status")}},
                pass_condition="the application lists the ready items, the not-ready items "
                               "(including G89 FAIL), the exact authorisation boundary and "
                               "the fields the eventual authorisation must record",
                fail_condition="the application is incomplete or the governance state "
                               "changed without a separate authorisation",
                blocked_condition="never; missing material is a FAIL for this gate",
                note="G93 PASS means the application is complete. It does NOT authorise Test, "
                     "H2-H4 or any formal metric.",
                output=None)


# --------------------------------------------------------------------------- main
def main() -> int:
    doc = load_protocol(verify=True)
    protocol_hash = get(doc, "protocol.protocol_hash")
    original = read_json(P7 / "acceptance.json", {})
    original_gates = [{"gate": g.get("gate"), "status": g.get("status")}
                      for g in (original.get("gates") or [])]

    gates = [g89(doc), g90(), g91(), g92(doc), g93(doc)]
    by_id = {g["gate"]: g for g in gates}

    run_records = []
    for run in sorted(RUNS.glob("prereg06_*")):
        rj = run / "run.json"
        if rj.is_file():
            run_records.append(read_json(rj))
    h1_payloads = [read_json(p) for p in sorted((RESULTS / "prereg06/h1").glob("*/h1.json"))]

    test_isolated = (bool(run_records)
                     and all(r.get("test_accessed") is False for r in run_records)
                     and all((p or {}).get("test_accessed") is False for p in h1_payloads))

    if by_id["G89"]["status"] == "PASS" and all(g["status"] == "PASS" for g in gates):
        final = "TRAINING_STAGE_COMPLETE_PENDING_TEST_AUTHORIZATION"
    elif by_id["G89"]["status"] == "FAIL":
        final = "TRAINING_STAGE_BLOCKED_AUDIT_REQUIRED"
    elif by_id["G89"]["status"] == "BLOCKED":
        owner = (read_json(P7 / "g89_split_consistency.json") or {}).get("owner_decision")
        final = ("TRAINING_STAGE_BLOCKED_OWNER_DECISION" if owner in (None, "", "PENDING",
                                                                     "PENDING_OWNER_DECISION")
                 else "TRAINING_STAGE_BLOCKED_AUDIT_REQUIRED")
    else:
        final = "TRAINING_STAGE_BLOCKED_AUDIT_REQUIRED"

    payload = {
        "phase": "P1-NRS-PREREG-07-FINAL-AUDIT",
        "generated_utc": _dt.datetime.now(_dt.timezone.utc).isoformat(),
        "branch": git("rev-parse", "--abbrev-ref", "HEAD"),
        "head": git("rev-parse", "HEAD"),
        "protocol_version": get(doc, "protocol.protocol_version"),
        "protocol_hash": protocol_hash,
        "protocol_hash_verified": True,
        "test_accessed": False,
        "read_only_audit": True,
        "original_gates": {
            "source": rel(P7 / "acceptance.json"),
            "note": "G71-G88 are preserved exactly as recorded in PREREG-07; they are NOT "
                    "rewritten and they did NOT check split consistency (that is exactly why "
                    "G89 exists).",
            "gates": original_gates,
            "n_failed": original.get("n_failed"),
            "n_blocked": original.get("n_blocked"),
            "final_status_as_recorded": original.get("final_status"),
        },
        "gates": gates,
        "n_gates": len(gates),
        "n_failed": sum(1 for g in gates if g["status"] == "FAIL"),
        "n_blocked": sum(1 for g in gates if g["status"] == "BLOCKED"),
        "final_status": final,
        "owner_decision": "PENDING",
        "governance": {
            "experiment_authorisation": get(doc, "governance.experiment_authorisation"),
            "seal_status": get(doc, "protocol.seal_status"),
            "g18_fpr_non_inferiority": get(doc, "evaluation.fpr_non_inferiority.status"),
            "fpr_margin": get(doc, "evaluation.fpr_non_inferiority.margin"),
        },
        "test_isolation": {
            "n_training_run_records": len(run_records),
            "n_h1_records": len(h1_payloads),
            "all_test_accessed_false": test_isolated,
        },
        "blocked": [
            "formal Test access remains NOT_GRANTED",
            "H2-A/D/E/CAP and H3/H4 remain NOT_RUN",
            "G18 FPR non-inferiority margin remains BLOCKED_PENDING_OWNER_DECISION",
            "the protocol split conflict (G89 FAIL) must be reconciled by the project owner "
            "before any Test authorisation",
        ],
        "outputs": [
            rel(P7 / "final_audit_acceptance.json"),
            rel(P7 / "g89_split_consistency.json"),
            rel(P7 / "split_provenance_audit.csv"),
            rel(P7 / "split_provenance_audit.json"),
        ],
    }
    out = P7 / "final_audit_acceptance.json"
    out.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({"final_status": final, "gates": {g["gate"]: g["status"] for g in gates},
                      "n_failed": payload["n_failed"], "n_blocked": payload["n_blocked"]},
                     ensure_ascii=False, indent=2))
    return 0 if final == "TRAINING_STAGE_COMPLETE_PENDING_TEST_AUTHORIZATION" else 1


if __name__ == "__main__":
    raise SystemExit(main())
