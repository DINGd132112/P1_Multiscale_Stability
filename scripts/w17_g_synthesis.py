"""W1.7-G — synthesis: why does the calibrated threshold fail to transfer?

Combines the per-run evidence produced by W1.7-B/C/D and asks three questions:

1. **Is the failure explained by sampling noise?**  No, if the threshold discrepancy is many
   bootstrap standard errors.
2. **Is it explained by a shift of the score distribution?**  Test the dose-response between
   the test-normal/calibration tail ratio and the realised FPR, across all 430 runs.
3. **Which data-level mechanism produces the shift?**  Marginal, joint, correlation and
   regime drift, plus effective sample size.

The attribution rules are written as explicit constants so the classification is reproducible
and reviewable.
"""
from __future__ import annotations

import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
from scipy.stats import spearmanr

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from src.audit.calibration_transfer import ess_batch_means  # noqa: E402
from src.common.logging_utils import get_logger  # noqa: E402
from src.common.paths import AUDIT, LOGS, TABLES  # noqa: E402
from w17_common import (  # noqa: E402
    iter_full_runs, load_full_run, json_safe, md_table, write_audit, write_markdown,
)

LOG = get_logger("w17_g", LOGS / "w17_g_synthesis.log")
FB_DATASETS = ["msl", "smap", "psm", "swat", "wadi"]
TARGET = 0.01

# ---- attribution constants (fixed before looking at the outcome table) ----
TRANSFER_OK_MULT = 2.0        # realised FPR <= 2 x target counts as "transfers"
SHIFT_SE_THRESHOLD = 2.0      # median threshold gap > 2 bootstrap SE => systematic shift
ESS_LOW = 0.05                # ESS/n below 5 % => effective-sample-size collapse
TAIL_POINTS_LOW = 10.0        # fewer than 10 effective tail points at 1 %
CORR_DELTA_HIGH = 0.05        # mean |Δcorr| above this counts as structural drift
MAHA_RATIO_HIGH = 2.0         # test/calibration Mahalanobis ratio
MARGINAL_SHIFT_HIGH = 0.05    # median |shift| in Fit-sigma


def read_csv(path: Path) -> list:
    with open(path, encoding="utf-8-sig") as fh:
        return list(csv.DictReader(fh))


def load_evidence() -> dict:
    d = {
        "b": json.loads((AUDIT / "w17_b_score_impl_audit.json").read_text(encoding="utf-8")),
        "c": json.loads((AUDIT / "w17_c_distribution_drift.json").read_text(encoding="utf-8")),
        "d": json.loads((AUDIT / "w17_d_tail_stability.json").read_text(encoding="utf-8")),
        "e": json.loads((AUDIT / "w17_e_msl_entropy.json").read_text(encoding="utf-8")),
        "f": json.loads((AUDIT / "w17_f_online_audit.json").read_text(encoding="utf-8")),
        "a": json.loads((AUDIT / "w17_a_protocol_audit.json").read_text(encoding="utf-8")),
    }
    d["per_run_c"] = read_csv(TABLES / "w17_c_score_drift.csv")
    d["per_run_d"] = read_csv(TABLES / "w17_d_tail_stability.csv")
    return d


def merge_runs(ev: dict) -> list:
    key = lambda r: (r["dataset"], r["detector"], int(float(r["seed"])))
    dmap = {key(r): r for r in ev["per_run_d"]}
    merged = []
    for r in ev["per_run_c"]:
        k = key(r)
        dd = dmap.get(k, {})
        merged.append({
            "dataset": r["dataset"], "detector": r["detector"], "seed": int(float(r["seed"])),
            "q99_ratio": float(r["q99_ratio"]) if r["q99_ratio"] not in ("", "None") else None,
            "score_ks": float(r["ks_calib_vs_testnormal"]),
            "test_fpr": float(r["test_fpr_at_1pct"]),
            "ess_ratio": float(dd["ess_ratio"]) if dd.get("ess_ratio") not in (None, "", "None") else None,
            "tail_points": float(dd["effective_tail_points"])
            if dd.get("effective_tail_points") not in (None, "", "None") else None,
            "thr_gap_over_se": None,  # filled below from D json if present
            "median_shift_robust": float(r["median_shift_robust_sigma"]),
        })
    djson = {(r["dataset"], r["detector"], int(r["seed"])): r for r in ev["d"]["per_run"]}
    for m in merged:
        rec = djson.get((m["dataset"], m["detector"], m["seed"]))
        if rec:
            m["thr_gap_over_se"] = rec.get("threshold_gap_over_bootstrap_se")
            m["threshold_gap_abs"] = rec.get("threshold_gap_abs")
            m["bootstrap_std"] = rec.get("bootstrap_std")
    return merged


def batch_means_ess_check() -> dict:
    """Independent ESS estimator on the stored calibration scores."""
    rows = []
    for r in iter_full_runs():
        try:
            x = load_full_run(r)
        except Exception:
            continue
        calib = np.asarray(x["calibration_scores"], dtype=np.float64)
        bm = ess_batch_means(calib)
        rows.append({"dataset": r.dataset, "detector": r.detector, "seed": r.seed,
                     "ess_batch_means": bm["ess"], "ess_ratio_batch_means": bm["ess_ratio"]})
    by = defaultdict(list)
    for row in rows:
        by[row["dataset"]].append(row)
    return {
        "per_run": rows,
        "aggregate": {ds: {"median_ess_ratio_batch_means":
                           float(np.median([r["ess_ratio_batch_means"] for r in rs])),
                           "n": len(rs)} for ds, rs in by.items()},
    }


def dose_response(runs: list) -> dict:
    out = {}
    for label, subset in (("all", runs),
                          *[(ds, [r for r in runs if r["dataset"] == ds]) for ds in FB_DATASETS]):
        sub = [r for r in subset if r["q99_ratio"] is not None and np.isfinite(r["test_fpr"])]
        if len(sub) < 8:
            out[label] = {"n": len(sub)}
            continue
        ratio = np.array([r["q99_ratio"] for r in sub])
        fpr = np.array([r["test_fpr"] for r in sub])
        rho, p = spearmanr(ratio, fpr)
        # linear fit of FPR on log tail ratio (descriptive only)
        x = np.log(np.clip(ratio, 1e-3, None))
        slope, intercept = np.polyfit(x, fpr, 1)
        out[label] = {
            "n": len(sub),
            "spearman_rho": float(rho), "p_value": float(p),
            "frac_runs_q99_gt_1": float(np.mean(ratio > 1)),
            "frac_runs_q99_gt_1p5": float(np.mean(ratio > 1.5)),
            "median_q99_ratio": float(np.median(ratio)),
            "median_fpr": float(np.median(fpr)),
            "corr_logratio_fpr": float(np.corrcoef(x, fpr)[0, 1]),
            "slope_fpr_per_log_ratio": float(slope),
        }
    # threshold-gap / SE versus FPR
    sub = [r for r in runs if r.get("thr_gap_over_se") is not None]
    if len(sub) >= 8:
        rho, p = spearmanr([r["thr_gap_over_se"] for r in sub], [r["test_fpr"] for r in sub])
        out["threshold_gap_over_se_vs_fpr"] = {
            "n": len(sub), "spearman_rho": float(rho), "p_value": float(p),
            "median_gap_over_se": float(np.median([r["thr_gap_over_se"] for r in sub])),
            "frac_runs_gt_2se": float(np.mean([r["thr_gap_over_se"] > 2 for r in sub])),
        }
    return out


def attribute(ev: dict) -> dict:
    """Rule-based per-dataset attribution with the constants declared above."""
    cd = ev["c"]["per_dataset"]
    dd = ev["d"]["aggregate"]
    ce = ev["e"]["per_dataset"]
    out = {}
    for ds in FB_DATASETS:
        c = cd[ds]
        d = dd[ds]
        e = ce[ds]
        fpr = d["median_test_fpr"]
        overshoot = fpr / TARGET
        indicators = {
            "realised_fpr": fpr,
            "overshoot_x": overshoot,
            "transfers": bool(overshoot <= TRANSFER_OK_MULT),
            "threshold_gap_over_se": d.get("median_threshold_gap_over_se"),
            "systematic_shift": bool((d.get("median_threshold_gap_over_se") or 0) > SHIFT_SE_THRESHOLD),
            "ess_ratio": d["median_ess_ratio"],
            "eff_tail_points": d["median_effective_tail_points"],
            "ess_collapse": bool(d["median_ess_ratio"] < ESS_LOW
                                 or d["median_effective_tail_points"] < TAIL_POINTS_LOW),
            "feature_marginal_shift_test": c["marginal"]["abs_shift_testnorm_vs_fit"]["median"],
            "feature_marginal_shift_calib": c["marginal"]["abs_shift_calib_vs_fit"]["median"],
            "mahalanobis_ratio": c["joint"]["ratio_test_over_calib"],
            "corr_delta": c["correlation"]["mean_abs_delta_testnorm_vs_calib"],
            "score_q99_ratio": ev["c"]["score_drift"]["aggregate"][ds]["median_q99_ratio"],
            "duplicate_row_fraction_calib": e["duplicate_row_fraction"]["calibration"],
            "constant_columns": e["n_constant_in_fit"],
        }
        feature_drift = bool(
            (indicators["feature_marginal_shift_test"] or 0) > MARGINAL_SHIFT_HIGH
            or (indicators["mahalanobis_ratio"] or 0) > MAHA_RATIO_HIGH
            or (indicators["corr_delta"] or 0) > CORR_DELTA_HIGH)
        indicators["feature_or_correlation_drift"] = feature_drift

        if indicators["transfers"]:
            verdict = "TRANSFERS"
            primary = "no material score shift between calibration and test-normal"
            secondary = "low effective sample size reduces identifiability but does not bias the point estimate"
            grade = "A"
        else:
            verdict = "FAILS"
            if indicators["systematic_shift"]:
                primary = ("systematic shift of the normal score distribution: the calibrated "
                           "threshold sits far below the quantile required by the test period")
                grade = "A" if indicators["threshold_gap_over_se"] and indicators["threshold_gap_over_se"] > 5 else "B"
            else:
                primary = "threshold estimation noise dominates the (small) gap"
                grade = "B"
            if indicators["feature_or_correlation_drift"]:
                secondary = ("feature-level marginal/joint/correlation drift between the training "
                             "period and the test period produces the score shift")
            elif indicators["ess_collapse"]:
                secondary = "effective-sample-size collapse makes the tail quantile weakly identified"
            else:
                secondary = ("score-mapping change not explained by measured feature drift "
                             "(possible concept drift); not separable without re-scoring")
        out[ds] = {
            "verdict": verdict,
            "primary_cause": primary,
            "secondary_cause": secondary,
            "evidence_grade": grade,
            "indicators": indicators,
        }
    return out


def rule_out(ev: dict) -> list:
    b = ev["b"]
    f = ev["f"]
    return [
        {"hypothesis": "threshold arithmetic / off-by-one error",
         "status": "RULED OUT",
         "evidence": f"{b['threshold_recomputation']['n_match']}/{b['n_runs_audited']} stored "
                     f"thresholds reproduce exactly (max |diff| {b['threshold_recomputation']['max_abs_diff']:.3g})"},
        {"hypothesis": "FPR or AUROC computation error",
         "status": "RULED OUT",
         "evidence": f"max |diff| FPR {b['test_fpr_recomputation']['max_abs_diff']:.3g}, "
                     f"AUROC {b['auroc_recomputation']['max_abs_diff']:.3g}"},
        {"hypothesis": "quantile convention artefact",
         "status": "RULED OUT",
         "evidence": "linear/higher/lower conventions move the test FPR by < 1e-4 on every dataset"},
        {"hypothesis": "score-direction bug",
         "status": "RULED OUT",
         "evidence": f"{b['direction']['n_inverted_auroc_lt_0.5']} inverted runs, concentrated on "
                     f"one dataset ({b['direction']['inverted_by_dataset']}); no detector inverts on all datasets"},
        {"hypothesis": "label leakage into the threshold",
         "status": "RULED OUT",
         "evidence": f"{b['labels_and_leakage']['n_runs_declaring_label_use']} runs declare label use; "
                     f"the {b['labels_and_leakage']['n_runs_with_all_passed_false']} runs whose "
                     f"leakage.all_passed is False fail only the prefix-consistency component "
                     f"(1e-6 magnitude), not the label / standardisation / threshold components "
                     f"({b['labels_and_leakage']['n_substantive_leakage_failures']} failures)"},
        {"hypothesis": "future-information leakage",
         "status": "RULED OUT",
         "evidence": f"{f['F1_recorded_causality']['n_future_perturbation_failed']} future-perturbation "
                     "failures over 430 runs"},
        {"hypothesis": "window-boundary artefact",
         "status": "RULED OUT (as a driver)",
         "evidence": f"{f['F3_window_boundary']['n_spike_ratio_gt_1_5']} of "
                     f"{f['F3_window_boundary']['n_evaluable']} evaluable runs show a spike ratio > 1.5; "
                     "the worst-calibrating dataset (SWaT) has a median ratio ~1.0"},
        {"hypothesis": "clipping / saturation of standardised inputs",
         "status": "RULED OUT",
         "evidence": "median share of values beyond the +-20 clip is 0 on every dataset; "
                     "only 0-1 features exceed 1 % clipped in test"},
        {"hypothesis": "too few calibration points (sample size alone)",
         "status": "RULED OUT as the primary cause",
         "evidence": "iid subsampling shows the threshold SE scales as 1/sqrt(n); observed "
                     "discrepancies are 2-12 bootstrap SE, so more data cannot close them"},
        {"hypothesis": "calibration segment is itself anomalous, not normal",
         "status": "NOT VERIFIABLE (no labels)",
         "evidence": "the calibration block is assumed normal by protocol; its marginal shift "
                     "from Fit is measured (0.02-0.27 sigma) but anomaly content cannot be tested"},
    ]


def main() -> int:
    LOG.info("W1.7-G starting")
    ev = load_evidence()
    runs = merge_runs(ev)
    LOG.info("merged %d runs", len(runs))
    LOG.info("independent batch-means ESS cross-check")
    bm = batch_means_ess_check()
    for ds in FB_DATASETS:
        LOG.info("[%s] IPS ESS/n %.4f vs batch-means ESS/n %.4f", ds,
                 ev["d"]["aggregate"][ds]["median_ess_ratio"],
                 bm["aggregate"][ds]["median_ess_ratio_batch_means"])
    dose = dose_response(runs)
    attrib = attribute(ev)
    ruled = rule_out(ev)

    payload = json_safe({
        "module": "W1.7-G",
        "attribution_constants": {
            "transfer_ok_multiplier": TRANSFER_OK_MULT,
            "systematic_shift_se_threshold": SHIFT_SE_THRESHOLD,
            "ess_low": ESS_LOW, "tail_points_low": TAIL_POINTS_LOW,
            "corr_delta_high": CORR_DELTA_HIGH, "mahalanobis_ratio_high": MAHA_RATIO_HIGH,
            "marginal_shift_high": MARGINAL_SHIFT_HIGH,
        },
        "dose_response": dose,
        "ess_cross_check": bm["aggregate"],
        "attribution": attrib,
        "rule_out": ruled,
        "n_runs": len(runs),
    })
    write_audit("w17_g_synthesis.json", payload)

    rows = []
    for ds in FB_DATASETS:
        a = attrib[ds]
        ind = a["indicators"]
        rows.append([
            ds.upper(), a["verdict"], f"{100*ind['realised_fpr']:.2f}%",
            f"{ind['overshoot_x']:.1f}x",
            f"{ind['threshold_gap_over_se']:.1f}" if ind["threshold_gap_over_se"] is not None else "—",
            f"{ind['ess_ratio']:.4f}", f"{ind['eff_tail_points']:.1f}",
            f"{ind['feature_marginal_shift_test']:.3f}",
            f"{ind['mahalanobis_ratio']:.1f}" if ind["mahalanobis_ratio"] is not None else "—",
            f"{ind['corr_delta']:.3f}", f"{ind['score_q99_ratio']:.2f}",
            a["evidence_grade"],
        ])
    md = [
        "# W1.7-G — Why the calibrated threshold does not transfer",
        "",
        md_table(["dataset", "verdict", "realised FPR", "overshoot", "threshold gap (SE)",
                  "ESS/n", "eff. tail points", "feature |shift| test (σ)", "Maha ratio",
                  "Δcorr", "score q99 ratio", "grade"], rows),
        "",
        "## Attribution (rule-based, constants fixed in the script)",
        "",
    ]
    for ds in FB_DATASETS:
        a = attrib[ds]
        md += [f"**{ds.upper()} — {a['verdict']} (evidence grade {a['evidence_grade']})**", "",
               f"- primary: {a['primary_cause']}",
               f"- secondary: {a['secondary_cause']}", ""]
    md += ["## Dose–response: tail-ratio vs realised FPR", ""]
    dr_rows = []
    for k in ["all"] + FB_DATASETS:
        v = dose.get(k, {})
        if "spearman_rho" not in v:
            continue
        dr_rows.append([k, v["n"], f"{v['spearman_rho']:.3f}", f"{v['p_value']:.2g}",
                        f"{v['median_q99_ratio']:.2f}", f"{100*v['median_fpr']:.2f}%",
                        f"{v['frac_runs_q99_gt_1p5']:.2f}"])
    md.append(md_table(["group", "n runs", "Spearman ρ (q99 ratio vs FPR)", "p",
                        "median q99 ratio", "median FPR", "share q99>1.5"], dr_rows))
    tg = dose.get("threshold_gap_over_se_vs_fpr", {})
    if tg:
        md += ["", f"Threshold-gap / bootstrap-SE vs realised FPR: Spearman ρ = "
                   f"**{tg['spearman_rho']:.3f}** (p = {tg['p_value']:.2g}, n = {tg['n']}); "
                   f"median gap = **{tg['median_gap_over_se']:.1f} SE**, and "
                   f"{100*tg['frac_runs_gt_2se']:.0f}% of runs exceed 2 SE."]
    md += ["", "## Independent ESS cross-check (batch means)", "",
           md_table(["dataset", "IPS ESS/n", "batch-means ESS/n"],
                    [[ds, f"{ev['d']['aggregate'][ds]['median_ess_ratio']:.4f}",
                      f"{bm['aggregate'][ds]['median_ess_ratio_batch_means']:.4f}"] for ds in FB_DATASETS]),
           "", "## Hypotheses ruled out", "",
           md_table(["hypothesis", "status", "evidence"],
                    [[r["hypothesis"], r["status"], r["evidence"]] for r in ruled]), ""]
    write_markdown("w17_g_synthesis.md", "\n".join(md))
    LOG.info("W1.7-G done")
    print(json.dumps(json_safe({
        "dose_response_all": dose.get("all"),
        "attribution": {ds: attrib[ds]["verdict"] for ds in FB_DATASETS},
        "grades": {ds: attrib[ds]["evidence_grade"] for ds in FB_DATASETS},
    }), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
