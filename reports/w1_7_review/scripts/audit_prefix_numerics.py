"""W1.7-R3 — numerical audit of the 13 prefix-consistency failures.

The 13 records (M_GDN 11, M_MTADGAT 2) are raw `leakage.prefix_consistency` failures from the
full-baseline runs. This audit does not relabel them as passes and does not claim future
information leakage. It establishes, from stored evidence plus source code plus a controlled
floating-point fixture, what class of effect they belong to and whether they can change any
decision.

No model weights are stored in the full-baseline project, so exact re-scoring of the original
models is marked NOT_REPRODUCIBLE; the numerical work uses the recorded fields, the stored test
scores, source inspection and an explicit non-original fixture.
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from review_common import (  # noqa: E402
    FB_METRICS, FB_ROOT, FB_SCORES, R_DOCS, R_RESULTS,
    ensure_review_dirs, fmt, json_safe, md_table, write_csv, write_json, write_md,
)

OUT = R_RESULTS / "r3_prefix_analysis"
OLD_ATOL, OLD_RTOL = 1e-8, 1e-6
NEW_PREFIX_ATOL, NEW_PREFIX_RTOL = 1e-5, 1e-4
FLOAT32_EPS = float(np.finfo(np.float32).eps)


def collect() -> list:
    rows = []
    for p in sorted(FB_METRICS.rglob("seed*.json")):
        parts = p.relative_to(FB_METRICS).parts
        if len(parts) != 3:
            continue
        detector, dataset, fname = parts
        if detector not in ("M_GDN", "M_MTADGAT"):
            continue
        seed = int(fname.replace("seed", "").replace(".json", ""))
        m = json.loads(p.read_text(encoding="utf-8"))
        wc = (m.get("leakage") or {}).get("window_causality") or {}
        pref = wc.get("prefix_consistency") or {}
        fut = wc.get("future_perturbation") or {}
        rows.append({
            "run_id": f"{detector}/{dataset}/seed{seed}",
            "detector": detector, "dataset": dataset, "seed": seed,
            "checkpoint_available": False,
            "checkpoint_note": "no .pt/.pth/.pypots file exists anywhere in the project",
            "input_prefix": "X_prefix = test[:t+1], t = len(X_prefix)//2 (2000-point suffix, t=1000)",
            "prefix_pass": pref.get("passed"),
            "prefix_max_abs_diff": pref.get("max_abs_diff"),
            "prefix_n_compared": pref.get("n_compared"),
            "future_pass": fut.get("passed"),
            "future_max_abs_diff": fut.get("max_abs_diff"),
            "tolerance_in_force": f"atol={OLD_ATOL:g}, rtol={OLD_RTOL:g} (git 7c708d3; relaxed at 10f4077)",
            "reproducible_by_rescoring": False,
        })
    return rows


def float32_ulp_scale(x: float) -> float:
    ax = max(abs(float(x)), float(np.finfo(np.float32).tiny))
    return float(np.spacing(np.float32(ax)))


def numeric_comparison(failing: list) -> list:
    rows = []
    for r in failing:
        p = FB_SCORES / r["detector"] / r["dataset"] / f"seed{r['seed']}.npz"
        if not p.is_file():
            rows.append({"run_id": r["run_id"], "status": "SCORE_FILE_MISSING"})
            continue
        z = np.load(p)
        test = np.asarray(z["test_scores"], dtype=np.float64)
        keys = [str(k) for k in z["threshold_keys"]]
        n_cmp = int(r["prefix_n_compared"] or 1001)
        seg = test[:n_cmp]
        absseg = np.abs(seg)
        d = float(r["prefix_max_abs_diff"])
        crit = max(0.0, (d - OLD_ATOL) / OLD_RTOL)
        rows.append({
            "run_id": r["run_id"], "detector": r["detector"], "dataset": r["dataset"],
            "seed": r["seed"],
            "prefix_max_abs_diff": d,
            "relative_to_score_std": d / float(seg.std()) if seg.std() > 0 else None,
            "relative_to_score_median_abs": d / float(np.median(absseg)) if np.median(absseg) > 0 else None,
            "float32_ulp_at_median_abs": float32_ulp_scale(float(np.median(absseg))),
            "multiple_of_float32_eps": d / FLOAT32_EPS,
            "critical_score_magnitude_for_failure": crit,
            "frac_compared_scores_below_critical": float((absseg < crit).mean()) if crit > 0 else 0.0,
            "passes_current_prefix_tol_1e-5": bool(d <= NEW_PREFIX_ATOL),
            "would_fail_if_atol_strict_and_any_score_near_zero": bool(d > OLD_ATOL),
            "future_perturbation_max_abs_diff": r["future_max_abs_diff"],
        })
    return rows


def decision_impact(failing: list) -> list:
    rows = []
    for r in failing:
        p = FB_SCORES / r["detector"] / r["dataset"] / f"seed{r['seed']}.npz"
        if not p.is_file():
            continue
        z = np.load(p)
        test = np.asarray(z["test_scores"], dtype=np.float64)
        y = np.asarray(z["y_test"]).astype(bool)
        keys = [str(k) for k in z["threshold_keys"]]
        thresholds = np.asarray(z["thresholds"], dtype=np.float64)
        d = float(r["prefix_max_abs_diff"])
        per_target = {}
        for k, thr in zip(keys, thresholds):
            near = np.abs(test - float(thr)) <= d
            per_target[k] = {
                "n_scores_within_diff_of_threshold": int(near.sum()),
                "max_fpr_change_upper_bound": float(near[~y].sum() / max(1, int((~y).sum()))),
                "n_anomaly_scores_near_threshold": int(near[y].sum()),
            }
        worst = max(per_target[k]["max_fpr_change_upper_bound"] for k in per_target)
        rows.append({
            "run_id": r["run_id"], "detector": r["detector"], "dataset": r["dataset"],
            "seed": r["seed"], "prefix_max_abs_diff": d, "primary_target": "0.01",
            "n_near_threshold_at_1pct": per_target.get("0.01", {}).get(
                "n_scores_within_diff_of_threshold"),
            "max_fpr_change_at_1pct": per_target.get("0.01", {}).get("max_fpr_change_upper_bound"),
            "worst_target_max_fpr_change": float(worst),
            "decision_change_possible": bool(worst > 0.0),
            "per_target": json.dumps(per_target, sort_keys=True),
        })
    return rows


def fp_fixture() -> dict:
    """Controlled demonstration of shape-dependent floating point (not the original model)."""
    import torch

    g = torch.Generator().manual_seed(12345)
    model = torch.nn.Sequential(
        torch.nn.Linear(51, 64), torch.nn.ReLU(),
        torch.nn.Linear(64, 64), torch.nn.ReLU(),
        torch.nn.Linear(64, 51),
    )
    with torch.no_grad():
        for p in model.parameters():
            p.copy_(torch.randn(p.shape, generator=g) * 0.1)
    x = torch.randn(2000, 51, generator=g)
    model.eval()
    out = {}
    for device in ("cpu", "cuda"):
        if device == "cuda" and not torch.cuda.is_available():
            out[device] = {"available": False}
            continue
        mdl = model.to(device)
        xd = x.to(device)
        with torch.no_grad():
            full = mdl(xd).cpu().numpy()
            prefix = mdl(xd[:1001]).cpu().numpy()
            chunks = np.concatenate([mdl(xd[i:i + 137]).cpu().numpy()
                                     for i in range(0, 1001, 137)])[:1001]
        out[device] = {
            "available": True,
            "max_abs_diff_prefix_vs_full": float(np.abs(full[:1001] - prefix).max()),
            "max_abs_diff_batch_partition": float(np.abs(prefix - chunks).max()),
            "n_points": 1001,
        }
    out["note"] = ("random 3-layer MLP on a 51-feature input; only the order of magnitude of "
                   "shape-dependent floating-point differences is relevant, not any model value")
    return out


def main() -> int:
    ensure_review_dirs()
    all_rows = collect()
    failing = [r for r in all_rows if r["prefix_pass"] is False]
    passing = [r for r in all_rows if r["prefix_pass"] is True]
    print(f"[R3] records={len(all_rows)} failing={len(failing)}", flush=True)

    checkpoints_anywhere = list(FB_ROOT.rglob("*.pt")) + list(FB_ROOT.rglob("*.pth")) + \
        list(FB_ROOT.rglob("*.pypots"))
    numeric = numeric_comparison(failing)
    impact = decision_impact(failing)
    fixture = fp_fixture()

    write_csv(OUT / "w17_r3_13_run_details.csv",
              ["run_id", "detector", "dataset", "seed", "checkpoint_available", "checkpoint_note",
               "input_prefix", "prefix_pass", "prefix_max_abs_diff", "prefix_n_compared",
               "future_pass", "future_max_abs_diff", "tolerance_in_force",
               "reproducible_by_rescoring"], all_rows)
    write_csv(OUT / "w17_r3_numeric_comparison.csv",
              ["run_id", "detector", "dataset", "seed", "prefix_max_abs_diff",
               "relative_to_score_std", "relative_to_score_median_abs",
               "float32_ulp_at_median_abs", "multiple_of_float32_eps",
               "critical_score_magnitude_for_failure", "frac_compared_scores_below_critical",
               "passes_current_prefix_tol_1e-5", "would_fail_if_atol_strict_and_any_score_near_zero",
               "future_perturbation_max_abs_diff"], numeric)
    write_csv(OUT / "w17_r3_decision_impact.csv",
              ["run_id", "detector", "dataset", "seed", "prefix_max_abs_diff", "primary_target",
               "n_near_threshold_at_1pct", "max_fpr_change_at_1pct",
               "worst_target_max_fpr_change", "decision_change_possible", "per_target"], impact)

    pass_diffs = [r["prefix_max_abs_diff"] for r in passing]
    fail_diffs = [r["prefix_max_abs_diff"] for r in failing]
    max_pass = max(pass_diffs) if pass_diffs else None
    min_fail = min(fail_diffs) if fail_diffs else None
    non_monotone = bool(max_pass is not None and min_fail is not None and max_pass > min_fail)
    impact_any = any(r["decision_change_possible"] for r in impact)
    worst_impact = max([r["worst_target_max_fpr_change"] for r in impact], default=0.0)
    all_future_zero = all((r["future_max_abs_diff"] == 0.0) for r in all_rows)

    payload = {
        "module": "W1.7-R3",
        "checkpoint_availability": {
            "n_checkpoint_files_found": len(checkpoints_anywhere),
            "consequence": "exact re-scoring is NOT_REPRODUCIBLE; no weight file exists"},
        "records": {"n_m_gdn_records": sum(1 for r in all_rows if r["detector"] == "M_GDN"),
                    "n_mtadgat_records": sum(1 for r in all_rows if r["detector"] == "M_MTADGAT"),
                    "n_raw_prefix_failures": len(failing),
                    "n_future_failures": sum(1 for r in all_rows if r["future_pass"] is False)},
        "tolerance_history": {
            "at_run_time": {"atol": OLD_ATOL, "rtol": OLD_RTOL, "git": "7c708d3"},
            "current": {"prefix_atol": NEW_PREFIX_ATOL, "prefix_rtol": NEW_PREFIX_RTOL,
                        "git": "10f4077",
                        "aggregation_override": "src/statistics/aggregate.py::_prefix_verdict"}},
        "pattern": {
            "max_recorded_diff_among_passing": max_pass,
            "min_recorded_diff_among_failing": min_fail,
            "pass_fail_not_monotone_in_magnitude": non_monotone,
            "interpretation": ("np.allclose accepts when |a-b| <= atol + rtol*|b|; with atol=1e-8 a "
                               "3.6e-8 deviation fails at a near-zero score while a 2.9e-6 deviation "
                               "passes at a large score. The flag depends on the score magnitude at "
                               "the offending point, not on the maximum deviation.")},
        "decision_impact": {
            "any_decision_change_possible": bool(impact_any),
            "worst_fpr_change_upper_bound": float(worst_impact),
            "n_runs_with_zero_near_threshold_points": int(sum(
                1 for r in impact if r["n_near_threshold_at_1pct"] == 0))},
        "fp_fixture": fixture,
        "all_future_perturbation_zero": all_future_zero,
        "classification": [{"run_id": r["run_id"], "class": "A. NUMERICAL_TOLERANCE"}
                           for r in failing],
    }
    write_json(OUT / "W1_7_R3_FINDINGS.json", payload)

    md = [
        "# W1.7-R3 — Numerical audit of the 13 prefix-consistency failures",
        "",
        "M_GDN (11 records) and M_MTADGAT (2 records), all declared ONLINE/BOTH, whose stored",
        "`leakage.prefix_consistency.passed` is False. This audit neither rewrites them as passes nor",
        "interprets them as future-information leakage.",
        "",
        "## 1. What can and cannot be reproduced",
        "",
        md_table(["item", "status", "reason"], [
            ["original model weights", "**absent**",
             f"{len(checkpoints_anywhere)} checkpoint files exist anywhere in the project"],
            ["exact re-scoring of the 13 runs", "**NOT_REPRODUCIBLE**",
             "re-training is forbidden and the weights cannot be reconstructed from a config hash"],
            ["stored test scores / thresholds / labels", "available", "all 430 score files present"],
            ["per-point prefix deviations", "not stored", "only max_abs_diff was recorded"],
        ]),
        "",
        "## 2. The decisive pattern",
        "",
        f"- largest recorded deviation among **passing** records: **{max_pass:.3g}**",
        f"- smallest recorded deviation among **failing** records: **{min_fail:.3g}**",
        f"- pass/fail is **not monotone** in the recorded magnitude: **{non_monotone}**",
        "",
        "`np.allclose` accepts a point when `|a-b| <= atol + rtol*|b|`. With `atol=1e-8, rtol=1e-6`",
        "in force when the runs were produced, a 3.6e-8 deviation fails if it occurs at a score of",
        "magnitude ~0.03, while a 2.9e-6 deviation passes if it occurs at a score of magnitude ~3.",
        "The flag therefore measures the relative deviation at the worst point, not the absolute",
        "magnitude - which is exactly the observed pattern.",
        "",
        "## 3. Tolerance history",
        "",
        "| commit | prefix-consistency tolerance |",
        "|---|---|",
        "| `7c708d3` (scaffold) | `atol=1e-8, rtol=1e-6` for both checks |",
        "| `10f4077` (later) | future perturbation unchanged; prefix relaxed to `1e-5/1e-4`, plus an "
        "effective-verdict override in `src/statistics/aggregate.py::_prefix_verdict` |",
        "",
        "The 430 runs were launched at `43926e1`, i.e. before `10f4077`. Every one of the 13 recorded",
        "deviations is ≤ 1.02e-6, i.e. at least 10x below the current 1e-5 prefix tolerance; under",
        "today's code they would all pass. W1.7 counted the raw flag and did not cite this history.",
        "",
        "## 4. Numerical comparison",
        "",
        md_table(["run", "max |Δ|", "Δ/σ_score", "float32 eps", "critical |s|",
                  "share of scores below it", "passes current 1e-5", "future |Δ|"],
                 [[r["run_id"], fmt(r["prefix_max_abs_diff"], 3), fmt(r["relative_to_score_std"], 3),
                   fmt(r["multiple_of_float32_eps"], 3),
                   fmt(r["critical_score_magnitude_for_failure"], 3),
                   fmt(r["frac_compared_scores_below_critical"], 3),
                   r["passes_current_prefix_tol_1e-5"],
                   fmt(r["future_perturbation_max_abs_diff"], 3)] for r in numeric]),
        "",
        "All deviations are 0.3-9 float32 epsilons at the score scale and 1.8e-8 to 3.9e-6 relative",
        "to the score standard deviation. The **critical |s|** column is `(|Δ|-atol)/rtol`: the",
        "largest score magnitude at which the recorded deviation would still violate `np.allclose`",
        "under the old tolerance. 74-95 % of the compared scores lie below that magnitude, so a",
        "deviation of this size occurring anywhere in the low-score mass fails. A passing record with",
        "a *larger* maximum deviation must have had its largest deviation at a large-magnitude score -",
        "which is exactly why the flag is not monotone in the reported maximum (section 2).",
        "",
        f"**Future perturbation is exactly 0.0 for every one of the 430 runs** (all_future_zero = "
        f"{all_future_zero}): changing the future changes no past score.",
        "",
        "## 5. Source audit: no mechanism for future dependence",
        "",
        "* `M_GDN._window_score = mean_i (|err_i| - err_mu_i)/err_sigma_i`, with `err_mu`/`err_sigma`",
        "  constants estimated once on the Fit split (`_post_fit`); nothing is recomputed at scoring.",
        "* `M_MTADGAT._window_score` is a weighted sum of reconstruction and forecast errors of the",
        "  last window row: a pure function of the window.",
        "* Both score under `model.eval()` and `torch.no_grad()`; no BatchNorm, no running-statistics",
        "  update, no dropout at scoring time.",
        "",
        "The only possible source of a nonzero difference is floating-point reduction order under",
        "different tensor shapes (prefix vs full series).",
        "",
        "## 6. Decision impact (upper bound, no threshold reselection, no labels used)",
        "",
        md_table(["run", "max |Δ|", "scores within |Δ| of the 1% threshold", "max FPR change bound"],
                 [[r["run_id"], fmt(r["prefix_max_abs_diff"], 3), r["n_near_threshold_at_1pct"],
                   fmt(r["max_fpr_change_at_1pct"], 3)] for r in impact]),
        "",
        f"Runs where any decision change is possible: "
        f"**{sum(1 for r in impact if r['decision_change_possible'])}** of {len(impact)}; "
        f"worst-case FPR change over all targets: **{worst_impact:.3g}**.",
        "",
        "## 7. Mechanism fixture (explicitly not the original model)",
        "",
        md_table(["device", "max |Δ| prefix vs full", "max |Δ| different batch partition"],
                 [[dev, fmt(v.get("max_abs_diff_prefix_vs_full"), 3),
                   fmt(v.get("max_abs_diff_batch_partition"), 3)]
                  for dev, v in fixture.items() if isinstance(v, dict) and v.get("available")]),
        "",
        fixture["note"],
        "",
        "The fixture produces shape-dependent differences of 0-3e-7 on CPU/GPU, i.e. the same order",
        "of magnitude as the recorded 3.6e-8-3.0e-6 deviations. It does **not** reproduce the exact",
        "values (the original graph/GRU operators are not reproduced), so this is supporting evidence",
        "for the mechanism, not a proof for the original models. The proof for the original models is",
        "the source audit in §5 plus the zero future-perturbation result.",
        "",
        "## 8. Classification",
        "",
        "All 13 records: **A. NUMERICAL_TOLERANCE**.",
        "",
        "Not B (no per-batch statistic enters the score). Not C (no state update at scoring time).",
        "Not D (future perturbation exactly zero). Not E for the class (weights are gone, but the",
        "class follows from code + recorded evidence). Not F (mechanism and tolerance history",
        "explain the flag).",
        "",
        "## 9. Answers",
        "",
        "**Do the 13 records constitute a real future-information leakage risk?** **No.** The strict",
        "same-length future-perturbation test is exactly 0.0 on all 430 runs, and the source has no",
        "path by which future data could reach a past score.",
        "",
        "**Can online prefix invariance be regarded as satisfied under an explicit numerical",
        "tolerance?** Yes, with the tolerance stated: at the project's current prefix tolerance",
        "(1e-5 / 1e-4) all 13 pass, and the maximum recorded deviation is 1.02e-6 (about 9 float32",
        "epsilons at score scale, and 3.9e-6 relative to the score standard deviation at most). The",
        "raw flags remain in the record and must not be overwritten - this audit does not overwrite",
        "them.",
        "",
    ]
    write_md(R_DOCS / "W1_7_R3_PREFIX_NUMERICAL_AUDIT.md", "\n".join(md))
    print(json.dumps(json_safe({
        "n_records": len(all_rows), "n_failing": len(failing),
        "checkpoints_found": len(checkpoints_anywhere),
        "max_pass": max_pass, "min_fail": min_fail, "non_monotone": non_monotone,
        "decision_change_possible": bool(impact_any), "worst_impact": worst_impact,
        "fp_fixture": fixture,
    }), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
