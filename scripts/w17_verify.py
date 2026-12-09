"""W1.7 verification: deliverables, numeric consistency between modules, and read-only safety.

Checks that every W1.7 artefact exists, that the modules agree with each other where they must,
and that no W1.7 script writes into the full-baseline project.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.common.paths import AUDIT, DOCS, LOGS, TABLES, ensure_dir  # noqa: E402
from src.common.runctx import atomic_write_json  # noqa: E402

REQUIRED = [
    "results/audit/w17_a_protocol_audit.json",
    "results/audit/w17_a_protocol_audit.md",
    "results/audit/w17_b_score_impl_audit.json",
    "results/audit/w17_b_score_impl_audit.md",
    "results/audit/w17_c_distribution_drift.json",
    "results/audit/w17_c_distribution_drift.md",
    "results/audit/w17_d_tail_stability.json",
    "results/audit/w17_d_tail_stability.md",
    "results/audit/w17_e_msl_entropy.json",
    "results/audit/w17_e_msl_entropy.md",
    "results/audit/w17_f_online_audit.json",
    "results/audit/w17_f_online_audit.md",
    "results/audit/w17_g_synthesis.json",
    "results/audit/w17_g_synthesis.md",
    "results/audit/w17_h_protocol_option.json",
    "results/audit/w17_h_protocol_option.md",
    "results/tables/w17_a_file_inventory.csv",
    "results/tables/w17_b_run_level_audit.csv",
    "results/tables/w17_c_feature_drift.csv",
    "results/tables/w17_c_score_drift.csv",
    "results/tables/w17_d_tail_stability.csv",
    "docs/W1.7_CALIBRATION_TRANSFER_DIAGNOSIS.md",
    "docs/W1.7_PROTOCOL_RECOMMENDATION.md",
    "docs/W1.7_ACCEPTANCE.md",
]

FB_DATASETS = ["msl", "smap", "psm", "swat", "wadi"]


def load(name: str):
    return json.loads((ROOT / name).read_text(encoding="utf-8"))


def check_files() -> list:
    out = []
    for f in REQUIRED:
        p = ROOT / f
        out.append({"path": f, "exists": p.is_file(), "size": p.stat().st_size if p.is_file() else 0})
    return out


def check_numbers() -> list:
    checks = []

    def add(name, ok, detail):
        checks.append({"check": name, "ok": bool(ok), "detail": detail})

    a = load("results/audit/w17_a_protocol_audit.json")
    b = load("results/audit/w17_b_score_impl_audit.json")
    c = load("results/audit/w17_c_distribution_drift.json")
    d = load("results/audit/w17_d_tail_stability.json")
    e = load("results/audit/w17_e_msl_entropy.json")
    f = load("results/audit/w17_f_online_audit.json")
    g = load("results/audit/w17_g_synthesis.json")
    h = load("results/audit/w17_h_protocol_option.json")

    add("A: 430 runs / 26 detectors / 5 datasets",
        a["full_protocol_checks"]["n_runs"] == 430
        and len(a["full_protocol_checks"]["detectors"]) == 26
        and len(a["full_protocol_checks"]["datasets"]) == 5,
        {"runs": a["full_protocol_checks"]["n_runs"]})
    add("A: calibration lengths match 90/10 split",
        all(ch["match"] for ch in a["full_protocol_checks"]["checks"]), "5 datasets")
    add("A: documented realised-FPR medians reproduce",
        all(v is True for v in a["headline_reproduction"]["runs_median_fpr_at_1pct_agrees_with_report"].values()),
        a["headline_reproduction"]["runs_median_fpr_at_1pct"])
    add("A: documented best-AP reproduces",
        all(v is True for v in a["headline_reproduction"]["best_ap_agrees_with_report"].values()),
        a["headline_reproduction"]["best_ap_agrees_with_report"])

    add("B: all stored thresholds reproduced",
        b["threshold_recomputation"]["n_match"] == b["n_runs_audited"] == 430,
        b["threshold_recomputation"])
    add("B: FPR recomputation exact", b["test_fpr_recomputation"]["max_abs_diff"] == 0.0,
        b["test_fpr_recomputation"])
    add("B: AUROC recomputation exact", b["auroc_recomputation"]["max_abs_diff"] == 0.0,
        b["auroc_recomputation"])
    add("B: no label use and no substantive leakage failure",
        b["labels_and_leakage"]["n_runs_declaring_label_use"] == 0
        and b["labels_and_leakage"]["n_substantive_leakage_failures"] == 0,
        b["labels_and_leakage"])
    add("B: the 13 all_passed=False runs are explained by the prefix-consistency component only",
        b["labels_and_leakage"]["n_runs_with_all_passed_false"]
        == b["labels_and_leakage"]["leakage_component_failures"].get("window_causality", -1),
        b["labels_and_leakage"]["leakage_component_failures"])
    add("B: alert-budget thresholds are test quantiles (transductive, documented)",
        b["alert_budget_protocol"]["all_budget_thresholds_are_test_quantiles"],
        b["alert_budget_protocol"]["note"])

    add("C: five datasets analysed with score drift",
        all(ds in c["per_dataset"] for ds in FB_DATASETS)
        and all(ds in c["score_drift"]["aggregate"] for ds in FB_DATASETS),
        sorted(c["per_dataset"]))

    add("D: five datasets aggregated",
        all(ds in d["aggregate"] for ds in FB_DATASETS), sorted(d["aggregate"]))
    add("D: ESS/n below 5% on the three failing datasets",
        all(d["aggregate"][ds]["median_ess_ratio"] < 0.05 for ds in ("psm", "swat", "wadi")),
        {ds: d["aggregate"][ds]["median_ess_ratio"] for ds in ("psm", "swat", "wadi")})
    add("D: threshold gap > 2 SE on the three failing datasets",
        all(d["aggregate"][ds]["median_threshold_gap_over_se"] > 2
            for ds in ("psm", "swat", "wadi")),
        {ds: d["aggregate"][ds]["median_threshold_gap_over_se"] for ds in ("psm", "swat", "wadi")})
    add("D: independent batch-means ESS agrees in magnitude",
        all(abs(d["aggregate"][ds]["median_ess_ratio"]
                - g["ess_cross_check"][ds]["median_ess_ratio_batch_means"]) < 0.3
            for ds in FB_DATASETS),
        {ds: (d["aggregate"][ds]["median_ess_ratio"],
              g["ess_cross_check"][ds]["median_ess_ratio_batch_means"]) for ds in FB_DATASETS})

    add("E: entropy fractions within [0,1] for five datasets",
        all(0.0 <= e["per_dataset"][ds]["entropy"]["calibration"]["w1"]["unique_fraction"] <= 1.0
            for ds in FB_DATASETS),
        {ds: e["per_dataset"][ds]["entropy"]["calibration"]["w1"]["unique_fraction"] for ds in FB_DATASETS})
    add("E: MSL calibration duplicate fraction > 0.9",
        e["per_dataset"]["msl"]["duplicate_row_fraction"]["calibration"] > 0.9,
        e["per_dataset"]["msl"]["duplicate_row_fraction"]["calibration"])

    add("F: zero future-perturbation failures",
        f["F1_recorded_causality"]["n_future_perturbation_failed"] == 0,
        f["F1_recorded_causality"]["n_future_perturbation_failed"])
    add("F: P1 interface probes reproduce stored evidence",
        f["F2_p1_reprobe"]["all_reproduced"] is True,
        [x["baseline"] for x in f["F2_p1_reprobe"]["checks"]])

    add("G: dose-response Spearman rho > 0.8",
        g["dose_response"]["all"]["spearman_rho"] > 0.8,
        round(g["dose_response"]["all"]["spearman_rho"], 4))
    verdicts = {ds: g["attribution"][ds]["verdict"] for ds in FB_DATASETS}
    expected = {"msl": "TRANSFERS", "smap": "TRANSFERS",
                "psm": "FAILS", "swat": "FAILS", "wadi": "FAILS"}
    add("G: attribution consistent with measured realised FPR",
        verdicts == expected, verdicts)

    add("H: four candidate rules evaluated on five datasets",
        len(h["protocols"]) == 4 and all(ds in h["per_dataset"] for ds in FB_DATASETS),
        sorted(h["protocols"]))
    add("H: P-CAL declared causal+label-free, P-BUDGET declared non-causal",
        h["protocols"]["P-CAL"]["causal"] is True
        and h["protocols"]["P-CAL"]["label_free"] is True
        and h["protocols"]["P-BUDGET"]["causal"] is False,
        {k: {"causal": v["causal"], "label_free": v["label_free"]} for k, v in h["protocols"].items()})
    return checks


def check_read_only() -> list:
    """AST check: no W1.7 script may write to anything that references the FB project."""
    import ast

    WRITE_METHODS = {"write_text", "write_bytes", "to_csv", "to_json", "savez",
                     "savez_compressed", "save", "mkdir", "unlink", "replace", "rename"}
    bad = []
    for p in sorted((ROOT / "scripts").glob("w17_*.py")):
        src = p.read_text(encoding="utf-8")
        tree = ast.parse(src)
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            fn = node.func
            name = fn.id if isinstance(fn, ast.Name) else (fn.attr if isinstance(fn, ast.Attribute) else None)
            args_src = " ".join(ast.unparse(a) for a in node.args)
            if name == "open":
                mode = None
                if len(node.args) >= 2:
                    mode = ast.unparse(node.args[1])
                for kw in node.keywords:
                    if kw.arg == "mode":
                        mode = ast.unparse(kw.value)
                writing = mode is not None and any(ch in mode for ch in "wax+")
                if writing and "FULL" in args_src:
                    bad.append({"script": p.name, "line": node.lineno,
                                "pattern": f"open(..., {mode}) on FB path"})
            elif name in WRITE_METHODS and "FULL" in args_src:
                bad.append({"script": p.name, "line": node.lineno,
                            "pattern": f"{name} on FB path"})
    return bad


def main() -> int:
    ensure_dir(AUDIT)
    files = check_files()
    numbers = check_numbers()
    read_only = check_read_only()
    missing = [f for f in files if not f["exists"]]
    failed = [c for c in numbers if not c["ok"]]
    payload = {
        "required_files": files,
        "n_required": len(files),
        "n_missing": len(missing),
        "missing": missing,
        "numeric_checks": numbers,
        "n_numeric": len(numbers),
        "n_numeric_failed": len(failed),
        "numeric_failed": failed,
        "read_only_violations": read_only,
        "all_pass": not missing and not failed and not read_only,
    }
    atomic_write_json(AUDIT / "w17_verify.json", payload)
    print(json.dumps({
        "required": len(files), "missing": len(missing),
        "numeric_checks": len(numbers), "numeric_failed": len(failed),
        "read_only_violations": len(read_only),
        "all_pass": payload["all_pass"],
    }, ensure_ascii=False))
    if failed:
        print("FAILED CHECKS:", [(c["check"], c["detail"]) for c in failed])
    if missing:
        print("MISSING:", [m["path"] for m in missing])
    return 0 if payload["all_pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
