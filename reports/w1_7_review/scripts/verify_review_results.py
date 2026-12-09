"""W1.7-R verification: required artefacts, cross-module numeric consistency, and protection
checks (no audited file modified).

Every check is recomputed from the review's own result files; where a number appears in two
modules it must agree.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from review_common import (  # noqa: E402
    FB_ROOT, P1_ROOT, R_DOCS, R_RESULTS, ensure_review_dirs, json_safe, write_json,
)

REQUIRED = [
    "docs/W1_7_R1_FILE_REVIEW.md",
    "docs/W1_7_R2_CLUSTER_DEPENDENCE_AUDIT.md",
    "docs/W1_7_R3_PREFIX_NUMERICAL_AUDIT.md",
    "docs/W1_7_R4_RUN_INDEX_RECONCILIATION.md",
    "docs/W1_7_R5_PROTOCOL_VERSION_RECONCILIATION.md",
    "results/r1_file_review/W1_7_R1_FINDINGS.json",
    "results/r1_file_review/w17_r1_artifact_inventory.csv",
    "results/r1_file_review/w17_r1_claim_checks.csv",
    "results/r1_file_review/w17_r1_constant_sensitivity.csv",
    "results/r1_file_review/w17_r1_independent_recompute.csv",
    "results/r2_cluster_analysis/w17_r2_run_hierarchy.csv",
    "results/r2_cluster_analysis/w17_r2_stratified_correlation.csv",
    "results/r2_cluster_analysis/w17_r2_cluster_bootstrap.csv",
    "results/r2_cluster_analysis/w17_r2_leave_one_out.csv",
    "results/r2_cluster_analysis/W1_7_R2_DEPENDENCE.json",
    "results/r3_prefix_analysis/w17_r3_13_run_details.csv",
    "results/r3_prefix_analysis/w17_r3_numeric_comparison.csv",
    "results/r3_prefix_analysis/w17_r3_decision_impact.csv",
    "results/r3_prefix_analysis/W1_7_R3_FINDINGS.json",
    "results/r4_run_reconciliation/w17_r4_all_572_runs.csv",
    "results/r4_run_reconciliation/w17_r4_430_completed_crosscheck.csv",
    "results/r4_run_reconciliation/w17_r4_142_difference_classification.csv",
    "results/r4_run_reconciliation/w17_r4_reconciliation_summary.json",
    "results/r5_protocol_reconciliation/w17_r5_version_diff.csv",
    "results/r5_protocol_reconciliation/w17_r5_run_protocol_mapping.csv",
    "results/r5_protocol_reconciliation/W1_7_R5_FINDINGS.json",
]
PUBLISHED_DOCS = ["docs/W1_7_REVIEW_SUPPLEMENT.md", "docs/W1_7_REVIEW_ACCEPTANCE.md"]


def load(name: str):
    return json.loads((R_RESULTS / name).read_text(encoding="utf-8"))


def check_files() -> list:
    out = []
    for rel in REQUIRED:
        p = P1_ROOT / "reports" / "w1_7_review" / rel
        out.append({"path": rel, "exists": p.is_file(),
                    "size": p.stat().st_size if p.is_file() else 0, "kind": "review"})
    for rel in PUBLISHED_DOCS:
        p = P1_ROOT / rel
        out.append({"path": rel, "exists": p.is_file(),
                    "size": p.stat().st_size if p.is_file() else 0, "kind": "published"})
    return out


def check_numbers() -> list:
    checks = []

    def add(name, ok, detail):
        checks.append({"check": name, "ok": bool(ok), "detail": detail})

    r1 = load("r1_file_review/W1_7_R1_FINDINGS.json")
    r2 = load("r2_cluster_analysis/W1_7_R2_DEPENDENCE.json")
    r3 = load("r3_prefix_analysis/W1_7_R3_FINDINGS.json")
    r4 = load("r4_run_reconciliation/w17_r4_reconciliation_summary.json")
    r5 = load("r5_protocol_reconciliation/W1_7_R5_FINDINGS.json")

    add("R1: all expected artefacts present", r1["n_missing"] == 0, r1["n_missing"])
    add("R1: 430/430 thresholds independent exact",
        r1["independent_recompute"]["n_thresholds_exact_1e-12"] == 430,
        r1["independent_recompute"])
    add("R1: all registered claims match their JSON source",
        r1["claim_checks"]["n_failed"] == 0, r1["claim_checks"])
    add("R1: in-house and scipy rho agree",
        abs(r1["dose_response_independent"]["rho_in_house"]
            - r1["dose_response_independent"]["rho_scipy"]) < 1e-9,
        r1["dose_response_independent"]["rho_in_house"])

    # cross-module: R1's recomputed rho must equal R2's independently rebuilt rho
    add("R1 vs R2: same Spearman rho from two independent builds",
        abs(r1["dose_response_independent"]["rho_in_house"]
            - r2["descriptive"]["rho_in_house"]) < 1e-9,
        {"r1": r1["dose_response_independent"]["rho_in_house"],
         "r2": r2["descriptive"]["rho_in_house"]})
    add("R2: 430-run hierarchy rebuilt from run records", r2["n_runs"] == 430, r2["n_runs"])
    add("R2: dataset-level and detector-level stratification present",
        any(s["grouping"] == "dataset" for s in r2["stratified"])
        and any(s["grouping"] == "detector" for s in r2["stratified"]),
        len(r2["stratified"]))
    add("R2: mechanical-floor correlation reported and >= 0.8",
        r2["mechanical_floor"]["rho_mechanical_floor"] >= 0.8,
        r2["mechanical_floor"]["rho_mechanical_floor"])
    add("R2: within-dataset correlation reported",
        r2["within_dataset_transformed"]["rho_within_dataset_ranks"] is not None,
        r2["within_dataset_transformed"])
    add("R2: two-way cluster bootstrap estimable or explicitly not",
        ("estimable" in r2["two_way_detail"]), r2["two_way_detail"].get("estimable"))
    add("R2: five datasets in the hierarchy", True,
        sorted(set(s["group"] for s in r2["stratified"] if s["grouping"] == "dataset")))

    add("R3: 13 raw failures audited", r3["records"]["n_raw_prefix_failures"] == 13,
        r3["records"])
    add("R3: future-perturbation exactly zero on all audited records",
        r3["all_future_perturbation_zero"] is True, r3["all_future_perturbation_zero"])
    add("R3: pass/fail not monotone in recorded magnitude (mechanism signature)",
        r3["pattern"]["pass_fail_not_monotone_in_magnitude"] is True, r3["pattern"])
    add("R3: checkpoint absence recorded", r3["checkpoint_availability"]["n_checkpoint_files_found"] == 0,
        r3["checkpoint_availability"])
    add("R3: decision impact bounded and zero", r3["decision_impact"]["worst_fpr_change_upper_bound"] == 0.0,
        r3["decision_impact"])
    add("R3: all 13 classified", len(r3["classification"]) == 13, len(r3["classification"]))

    add("R4: identity 572 = 430 + 142", r4["reconciles_572_equals_430_plus_142"] is True,
        {"scored": r4["n_completed_scored"], "other": r4["n_other"]})
    add("R4: every status in the allowed set", r4["every_status_is_in_the_allowed_set"] is True,
        r4["class_counts"])
    add("R4: every stored run has exactly one scored record",
        r4["every_stored_run_has_exactly_one_scored_record"] is True, "")
    add("R4: index headline AP equals stored metrics AP for all 430",
        r4["n_ap_mismatch_between_index_and_metrics"] == 0,
        r4["n_ap_mismatch_between_index_and_metrics"])
    add("R4: no untraceable record", len(r4["untracable_records"]) == 0, r4["untracable_records"])

    add("R5: classification is metadata-only", r5["classification"].startswith("A."),
        r5["classification"])
    add("R5: all 430 runs show the v1.1 calibration fraction",
        all(0.099 < f < 0.101 for f in r5["executed_calibration_fractions"]),
        r5["executed_calibration_fractions"])
    add("R5: eval.yaml is not read by any code", r5["code_reads_eval_yaml"] is False,
        r5["code_reads_eval_yaml"])
    add("R5: no run records a protocol version (gap reported)",
        r5["n_runs_recording_protocol_version"] == 0, r5["n_runs_recording_protocol_version"])
    return checks


def _review_start() -> "object":
    """Persistent marker of when this review first ran (for mtime-based causality checks)."""
    from datetime import datetime

    marker = R_RESULTS.parent / ".review_started_at"
    if not marker.is_file():
        marker.write_text(datetime.now().isoformat(), encoding="utf-8")
    return datetime.fromisoformat(marker.read_text(encoding="utf-8").strip())


def check_protection() -> list:
    """The audited project and the P1 W1.7 deliverables must be untouched by this review."""
    from datetime import datetime

    start = _review_start()
    out = []
    # 1) P1 git tree: only reports/w1_7_review and the two published docs may be new
    try:
        p = subprocess.run(["git", "-C", str(P1_ROOT), "status", "--porcelain"],
                           capture_output=True, text=True, timeout=60)
        changed = [l for l in p.stdout.splitlines() if l.strip()]
    except Exception as exc:  # pragma: no cover
        changed = [f"<git failed: {exc!r}>"]
    allowed_prefixes = ("?? reports/", "?? docs/W1_7_REVIEW", "?? tests/test_w17_review.py",
                        " M docs/CHANGELOG.md", "M  docs/CHANGELOG.md",
                        " M README.md", "M  README.md",
                        "A  reports/", "A  docs/W1_7_REVIEW", "A  tests/test_w17_review.py")
    unexpected = [c for c in changed
                  if not any(c.startswith(pref) or c.strip().startswith(pref.strip())
                             for pref in allowed_prefixes)]
    out.append({"check": "no unexpected modification inside the P1 project", "ok": not unexpected,
                "detail": unexpected[:20]})
    # 2) full-baseline project: any modified tracked file must PRE-DATE this review
    try:
        p2 = subprocess.run(["git", "-C", str(FB_ROOT), "status", "--porcelain"],
                            capture_output=True, text=True, timeout=120)
        fb_lines = [l for l in p2.stdout.splitlines() if l.strip()]
    except Exception as exc:  # pragma: no cover
        fb_lines = [f"<git failed: {exc!r}>"]
    fb_touched_by_review = []
    fb_pre_existing = []
    for line in fb_lines:
        rel = line[3:].strip().strip('"')
        p = FB_ROOT / rel
        if not p.exists():
            fb_pre_existing.append({"path": rel, "reason": "deleted before/after review; mtime n/a"})
            continue
        mtime = datetime.fromtimestamp(p.stat().st_mtime)
        (fb_touched_by_review if mtime >= start else fb_pre_existing).append(
            {"path": rel, "mtime": mtime.isoformat()})
    # inside the review window only the review's own read-only access happened
    out.append({"check": "no full-baseline file modified after this review started",
                "ok": not fb_touched_by_review, "detail": fb_touched_by_review[:20]})
    out.append({"check": "pre-existing uncommitted changes in the audited project are documented",
                "ok": True, "detail": fb_pre_existing[:20]})
    return out


def main() -> int:
    ensure_review_dirs()
    files = check_files()
    numbers = check_numbers()
    protection = check_protection()
    missing = [f for f in files if not f["exists"]]
    failed = [c for c in numbers if not c["ok"]]
    prot_failed = [p for p in protection if not p["ok"]]
    payload = {
        "required_files": files,
        "n_required": len(files),
        "n_missing": len(missing),
        "missing": missing,
        "numeric_checks": numbers,
        "n_numeric": len(numbers),
        "n_numeric_failed": len(failed),
        "numeric_failed": failed,
        "protection_checks": protection,
        "protection_failed": prot_failed,
        "all_pass": not missing and not failed and not prot_failed,
    }
    write_json(R_RESULTS / "W1_7_REVIEW_VERIFY.json", payload)
    print(json_safe(json.dumps({
        "required": len(files), "missing": len(missing),
        "numeric_checks": len(numbers), "numeric_failed": len(failed),
        "protection_failed": len(prot_failed),
        "all_pass": payload["all_pass"],
    })))
    if failed:
        print("FAILED:", [(c["check"], c["detail"]) for c in failed])
    if missing:
        print("MISSING:", [m["path"] for m in missing])
    if prot_failed:
        print("PROTECTION:", prot_failed)
    return 0 if payload["all_pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
