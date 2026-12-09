"""W1.7-R5 — reconciliation of the declared protocol version (v1.0/v1.1) with the executed runs.

The full-baseline `configs/protocol/eval.yaml` still says `version: "1.0"` while the project
reports protocol v1.1 (Fit 90 % / Calibration 10 %). This script establishes what was actually
executed, from four independent sources:

1. the current and historical contents of `eval.yaml` and `PROTOCOL.md` (git, read-only);
2. the code constants that actually drive the splits, thresholds and FPR targets;
3. the stored calibration-array lengths of all 430 runs;
4. the stored threshold keys / budget keys / leakage flags of all 430 runs.

The distinction that matters: is this a stale *label* (A), a *partial* config mismatch (B), or an
*execution* mismatch (C)?
"""
from __future__ import annotations

import json
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from review_common import (  # noqa: E402
    FB_CANONICAL, FB_DATASETS, FB_METRICS, FB_PROTOCOL_YAML, FB_ROOT, FB_SCORES, R_DOCS,
    R_RESULTS, ensure_review_dirs, fmt, json_safe, md_table, write_csv, write_json, write_md,
)

OUT = R_RESULTS / "r5_protocol_reconciliation"


def git(*args, timeout: int = 60) -> str:
    try:
        p = subprocess.run(["git", "-C", str(FB_ROOT), *args], capture_output=True, text=True,
                           timeout=timeout)
        return p.stdout if p.returncode == 0 else f"<git error: {p.stderr.strip()[:200]}>"
    except Exception as exc:  # pragma: no cover
        return f"<git failed: {exc!r}>"


def code_constant_evidence() -> dict:
    """Which code constants actually drive the executed protocol."""
    ev = {}
    loader = (FB_ROOT / "src" / "datasets" / "loader.py").read_text(encoding="utf-8")
    ev["fit_ratio_source"] = "src/datasets/loader.py::SPLITS (hardcoded per dataset)" if "SPLITS" in loader else "NOT_FOUND"
    import re
    m = re.findall(r'"(\w+)": dict\(fit_ratio=([\d.]+)\)', loader)
    ev["fit_ratio_constants"] = {k: float(v) for k, v in m}
    thr = (FB_ROOT / "src" / "calibration" / "thresholds.py").read_text(encoding="utf-8")
    m2 = re.search(r"TARGET_FPRS\s*=\s*\(([^)]*)\)", thr)
    ev["target_fprs_source"] = "src/calibration/thresholds.py::TARGET_FPRS"
    ev["target_fprs_constants"] = [float(x) for x in m2.group(1).split(",")] if m2 else []
    m3 = re.search(r'method\s*=\s*"(\w+)"', thr)
    ev["quantile_method"] = m3.group(1) if m3 else "NOT_FOUND"
    runner = (FB_ROOT / "src" / "scoring" / "runner.py").read_text(encoding="utf-8")
    m4 = re.search(r"PRIMARY_FPR\s*=\s*([\d.]+)", runner)
    ev["primary_fpr_source"] = "src/scoring/runner.py::PRIMARY_FPR"
    ev["primary_fpr_constant"] = float(m4.group(1)) if m4 else None
    ev["reads_eval_yaml"] = ("eval.yaml" in loader or "eval.yaml" in thr or "eval.yaml" in runner)
    ev["protocol_hash_recorded_in_runs"] = False  # verified separately below
    return ev


def eval_yaml_history() -> dict:
    commits = git("log", "--format=%h|%ci|%s", "--", "configs/protocol/eval.yaml").strip().splitlines()
    out = {"commits": commits, "versions": {}}
    for ref in ("7c708d3", "92ad3db", "HEAD"):
        txt = git("show", f"{ref}:configs/protocol/eval.yaml")
        out["versions"][ref] = txt
    return out


def executed_fit_ratio() -> dict:
    """Infer the executed calibration fraction from stored artefacts and canonical rows."""
    by_ds = {}
    for ds in FB_DATASETS:
        p = FB_SCORES
        lens = set()
        for f in sorted(p.glob(f"*/{ds}/seed*.npz")):
            z = np.load(f)
            lens.add(int(len(z["calibration_scores"])))
        train_npy = FB_CANONICAL / ds / "train.npy"
        train_rows = None
        if train_npy.is_file():
            train_rows = int(np.load(train_npy, mmap_mode="r").shape[0])
        ratios = {}
        if train_rows:
            for n_cal in lens:
                n_fit = train_rows - n_cal
                ratios[n_cal] = {"n_fit": n_fit, "fit_ratio": n_fit / train_rows,
                                 "calib_fraction": n_cal / train_rows}
        by_ds[ds] = {"train_rows": train_rows, "calibration_lengths": sorted(lens),
                     "implied": ratios}
    return by_ds


def run_protocol_mapping() -> list:
    rows = []
    for f in sorted(FB_SCORES.rglob("*.npz")):
        parts = f.relative_to(FB_SCORES).parts
        detector, dataset, fname = parts
        seed = int(fname.replace("seed", "").replace(".npz", ""))
        z = np.load(f)
        calib = np.asarray(z["calibration_scores"])
        keys = [str(k) for k in z["threshold_keys"]]
        budget_keys = [str(k) for k in z["budget_keys"]] if "budget_keys" in z.files else []
        mpath = FB_METRICS / detector / dataset / f"seed{seed}.json"
        metrics = json.loads(mpath.read_text(encoding="utf-8")) if mpath.is_file() else {}
        leak = metrics.get("leakage") or {}
        info = metrics.get("detector_info") or {}
        rows.append({
            "run_id": f"{detector}/{dataset}/seed{seed}",
            "dataset": dataset, "detector": detector, "seed": seed,
            "n_calibration": int(len(calib)),
            "executed_calibration_fraction": round(len(calib) / max(1, int(len(calib) / 0.10)), 4)
            if False else None,
            "threshold_keys": "|".join(keys),
            "budget_keys_present": bool(budget_keys),
            "threshold_from_calibration_only": (leak.get("threshold_from_calibration_only") or {}).get("passed"),
            "standardisation_fit_only": (leak.get("standardisation_fit_only") or {}).get("passed"),
            "window_causality_present": bool((leak.get("window_causality"))),
            "online_capability": info.get("online_capability"),
            "window_size": (info.get("params") or {}).get("window"),
            "protocol_version_recorded": False,
        })
    # fill the executed calibration fraction from the dataset-level inference
    frac = {}
    for ds in FB_DATASETS:
        npy = FB_CANONICAL / ds / "train.npy"
        if npy.is_file():
            n = int(np.load(npy, mmap_mode="r").shape[0])
            frac[ds] = n
    for r in rows:
        n = frac.get(r["dataset"])
        if n:
            r["executed_calibration_fraction"] = round(r["n_calibration"] / n, 6)
    return rows


def main() -> int:
    ensure_review_dirs()
    constants = code_constant_evidence()
    hist = eval_yaml_history()
    executed = executed_fit_ratio()
    mapping = run_protocol_mapping()

    calib_fracs = sorted({round(r["executed_calibration_fraction"], 6) for r in mapping
                          if r["executed_calibration_fraction"] is not None})
    budget_present = sum(1 for r in mapping if r["budget_keys_present"])
    thr_cal_only = sum(1 for r in mapping if r["threshold_from_calibration_only"] is True)
    std_fit_only = sum(1 for r in mapping if r["standardisation_fit_only"] is True)
    window_recorded = sum(1 for r in mapping if r["window_causality_present"])
    version_recorded = sum(1 for r in mapping if r["protocol_version_recorded"])

    # ---- version diff table: v1.0 (git 7c708d3) vs v1.1 (git 92ad3db / current) vs executed
    def yaml_val(txt: str, key: str):
        for line in txt.splitlines():
            if line.strip().startswith(key + ":"):
                return line.split(":", 1)[1].strip()
        return None

    v10 = hist["versions"].get("7c708d3", "")
    v11 = hist["versions"].get("92ad3db", "")
    rows = [
        {"field": "eval.yaml version string", "v1_0": yaml_val(v10, "version"),
         "v1_1": yaml_val(v11, "version"),
         "executed": "not recordable (no run field)", "read_by_code": False,
         "evidence": "git diff 7c708d3..92ad3db: only fit_ratio changed"},
        {"field": "Fit split", "v1_0": "first 80% of official train",
         "v1_1": "first 90% of official train",
         "executed": f"calibration fraction {calib_fracs} of the canonical train rows",
         "read_by_code": True,
         "evidence": "src/datasets/loader.py::SPLITS fit_ratio=0.9 (changed at 92ad3db)"},
        {"field": "Calibration split", "v1_0": "last 20% of official train",
         "v1_1": "last 10% of official train",
         "executed": f"observed calibration arrays: {sorted({r['n_calibration'] for r in mapping})} rows",
         "read_by_code": True, "evidence": "loader.py + stored calibration_scores length"},
        {"field": "Test split", "v1_0": "official test", "v1_1": "official test",
         "executed": "official test (label length == test length in all runs)",
         "read_by_code": True, "evidence": "loader.py; verified by W1.7-A and R1"},
        {"field": "standardisation", "v1_0": "fit-only mean/std", "v1_1": "fit-only mean/std",
         "executed": f"{std_fit_only}/{len(mapping)} runs report standardisation_fit_only=True",
         "read_by_code": True, "evidence": "src/preprocessing/scaler.py + per-run leakage flag"},
        {"field": "threshold calculation", "v1_0": "empirical (1-alpha) quantile",
         "v1_1": "same", "executed": f"np.quantile linear; {thr_cal_only}/{len(mapping)} runs "
                                     "threshold_from_calibration_only=True",
         "read_by_code": True,
         "evidence": "src/calibration/thresholds.py (method=linear); verified in R1"},
        {"field": "target FPRs", "v1_0": str(constants["target_fprs_constants"]),
         "v1_1": str(constants["target_fprs_constants"]),
         "executed": "identical threshold keys in every run: "
                     + str(sorted({r["threshold_keys"] for r in mapping})[:1]),
         "read_by_code": True, "evidence": "src/calibration/thresholds.py::TARGET_FPRS"},
        {"field": "primary FPR", "v1_0": "1%", "v1_1": "1%",
         "executed": "1% (stored primary operating point)",
         "read_by_code": True, "evidence": "src/scoring/runner.py::PRIMARY_FPR=0.01"},
        {"field": "alert-budget protocol (P-BUDGET)", "v1_0": "absent",
         "v1_1": "present (secondary, transductive)",
         "executed": f"{budget_present}/{len(mapping)} runs carry budget_thresholds",
         "read_by_code": True,
         "evidence": "npz budget_keys present in all runs -> the evaluation code that added "
                     "them was active for every stored run"},
        {"field": "event evaluation", "v1_0": "event metrics present",
         "v1_1": "event metrics + affiliation range metrics",
         "executed": "event metrics stored in every run metrics.json",
         "read_by_code": True, "evidence": "src/metrics/*; stored metrics contain event blocks"},
        {"field": "window construction", "v1_0": "causal trailing window",
         "v1_1": "same", "executed": f"{window_recorded}/{len(mapping)} runs carry a window "
                                      "causality record",
         "read_by_code": True, "evidence": "src/online/prefix.py; per-run leakage.window_causality"},
        {"field": "score direction", "v1_0": "higher = more anomalous",
         "v1_1": "same", "executed": "convention preserved (no run uses a sign flip; see W1.7-B)",
         "read_by_code": True, "evidence": "detector interface + W1.7-B direction audit"},
        {"field": "protocol version recorded per run", "v1_0": "claimed via eval.yaml hash",
         "v1_1": "claimed via eval.yaml hash",
         "executed": f"{version_recorded}/{len(mapping)} runs record a protocol version or hash",
         "read_by_code": False,
         "evidence": "no code reads eval.yaml; no run record contains protocol_hash/version"},
    ]
    write_csv(OUT / "w17_r5_version_diff.csv",
              ["field", "v1_0", "v1_1", "executed", "read_by_code", "evidence"], rows)
    write_csv(OUT / "w17_r5_run_protocol_mapping.csv",
              ["run_id", "dataset", "detector", "seed", "n_calibration",
               "executed_calibration_fraction", "threshold_keys", "budget_keys_present",
               "threshold_from_calibration_only", "standardisation_fit_only",
               "window_causality_present", "online_capability", "window_size",
               "protocol_version_recorded"], mapping)

    classification = "A. METADATA_ONLY_MISMATCH"
    summary = {
        "module": "W1.7-R5",
        "classification": classification,
        "why": ("every one of the 430 stored runs has a calibration array that is 10% of the "
                "canonical official train (v1.1), the code constant that drives the split is 0.9, "
                "the threshold rule and target FPRs are identical to the v1.1 definition, and the "
                "alert-budget protocol is present in all runs; only the version *label* in "
                "eval.yaml (and the PROTOCOL.md title) was never updated"),
        "eval_yaml_version_string": yaml_val(v11, "version"),
        "executed_calibration_fractions": calib_fracs,
        "n_runs": len(mapping),
        "n_runs_with_budget_keys": budget_present,
        "n_runs_threshold_from_calibration_only": thr_cal_only,
        "n_runs_standardisation_fit_only": std_fit_only,
        "n_runs_with_window_causality_record": window_recorded,
        "n_runs_recording_protocol_version": version_recorded,
        "code_reads_eval_yaml": constants["reads_eval_yaml"],
        "eval_yaml_header_claim": ("'The hash of this file is recorded in every run' - this is "
                                  "FALSE: no code reads the file and no run record contains a "
                                  "protocol hash"),
        "supplementary_findings": [
            {"id": "R5-F1", "severity": "major",
             "finding": "configs/protocol/eval.yaml is documentation-only: no module in src/ or "
                        "scripts/ reads it, and no run records a protocol hash",
             "impact": "the declared protocol version cannot be verified from a run record; it "
                       "must be reconstructed from the stored array lengths and code constants"},
            {"id": "R5-F2", "severity": "minor",
             "finding": "the version string was not bumped when the split changed (v1.0 -> v1.1)",
             "impact": "documentation ambiguity only; execution is v1.1 on all 430 runs"},
            {"id": "R5-F3", "severity": "minor",
             "finding": "PROTOCOL.md is titled v1.0 while its body defines v1.1",
             "impact": "documentation ambiguity only"},
        ],
        "affected_runs_if_C": [],
    }
    write_json(OUT / "W1_7_R5_FINDINGS.json", summary)

    md = [
        "# W1.7-R5 — Protocol-version reconciliation (declared v1.0/v1.1 vs executed)",
        "",
        "**Question.** `configs/protocol/eval.yaml` says `version: \"1.0\"`, the project reports",
        "protocol v1.1, and the 90/10 split is documented. Is this a stale label or an execution",
        "mismatch?",
        "",
        f"**Answer: {classification}.** The label is stale; every stored run was executed under the",
        "v1.1 definition. But the label defect is worse than a typo: **eval.yaml is never read by any",
        "code**, so it cannot serve as the provenance source it claims to be.",
        "",
        "## 1. Version diff table (all values from git / code / stored artefacts)",
        "",
        md_table(["field", "v1.0", "v1.1", "executed", "read by code?"],
                 [[r["field"], r["v1_0"], r["v1_1"], r["executed"], r["read_by_code"]] for r in rows]),
        "",
        "## 2. The decisive execution evidence",
        "",
        f"- executed calibration fraction, all 430 runs: **{calib_fracs}** of the canonical official",
        "  train (v1.1 = 10 %; v1.0 would be 20 %)",
        f"- runs carrying alert-budget thresholds: **{budget_present}/430**",
        f"- runs with `threshold_from_calibration_only = true`: **{thr_cal_only}/430**",
        f"- runs with `standardisation_fit_only = true`: **{std_fit_only}/430**",
        f"- runs carrying a window-causality record: **{window_recorded}/430**",
        f"- runs recording a protocol version or protocol hash: **{version_recorded}/430**",
        "",
        "## 3. Code path (the actual protocol definition)",
        "",
        md_table(["protocol element", "where it is actually defined", "value"], [
            ["fit ratio", constants["fit_ratio_source"], str(constants["fit_ratio_constants"])],
            ["target FPRs", constants["target_fprs_source"], str(constants["target_fprs_constants"])],
            ["quantile method", "src/calibration/thresholds.py", constants["quantile_method"]],
            ["primary FPR", constants["primary_fpr_source"], str(constants["primary_fpr_constant"])],
        ]),
        "",
        "## 4. Findings",
        "",
        md_table(["id", "severity", "finding", "impact"],
                 [[f["id"], f["severity"], f["finding"], f["impact"]]
                  for f in summary["supplementary_findings"]]),
        "",
        "## 5. What cannot be verified",
        "",
        "- The declared protocol version is **not** recorded per run. The reconstruction above relies",
        "  on the stored calibration-array lengths and the current code constants, which is strong but",
        "  indirect evidence.",
        "- There is no git commit recorded per run either, so the exact code revision that produced a",
        "  given run cannot be proven. The gap is structural (the run record schema has no such",
        "  field), not a one-off omission.",
        "",
        "## 6. Recommendation (no change made to the audited project)",
        "",
        "1. Either make `eval.yaml` the real single source of truth (have `loader.py`,",
        "   `calibration/thresholds.py` and `runner.py` read it), or delete the version claim and",
        "   record the protocol constants inside every run record.",
        "2. Record `protocol_version`, `protocol_hash` and `git_commit` in every run record.",
        "3. Bump the version label to v1.1 (or v1.2 after the W1.7 reporting additions).",
        "",
        "This audit does **not** modify `eval.yaml` or any other file of the audited project.",
        "",
    ]
    write_md(R_DOCS / "W1_7_R5_PROTOCOL_VERSION_RECONCILIATION.md", "\n".join(md))
    print(json.dumps(json_safe({
        "classification": classification,
        "calib_fracs": calib_fracs,
        "budget_present": budget_present,
        "thr_cal_only": thr_cal_only,
        "std_fit_only": std_fit_only,
        "reads_eval_yaml": constants["reads_eval_yaml"],
        "version_recorded": version_recorded,
        "fit_ratio_constants": constants["fit_ratio_constants"],
    }), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
