"""W1.7-C — normal-distribution, joint-distribution, correlation and regime drift diagnosis.

Uses the **exact canonical arrays** the full-baseline experiments consumed
(`data/canonical/<dataset>/{train,test,test_label}.npy`, read-only), so the drift numbers refer
to the same pixels the detectors saw.

For each dataset:
* marginal drift: per-feature mean shift in Fit-sigma units (Fit vs Calib, Fit vs test-normal,
  Calib vs test-normal), KS statistics, and the fraction of values that the frozen FB
  preprocessing would clip at +-20;
* joint drift: Mahalanobis distance of block means using the Fit covariance;
* correlation-structure change: mean absolute change of the pairwise correlation matrix;
* regime trajectory: the official train split cut into 10 temporal blocks (shows whether the
  calibration tail is atypical) and the test split cut into 10 blocks (shows how far the test
  period moves);
* constant-in-Fit-but-varying-in-test features (a direct mechanism for exploding scores);
* score-level drift: Calib vs test-normal score distributions for every stored run.
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from src.audit.calibration_transfer import (  # noqa: E402
    ks_two_sample, realized_fpr, threshold_at_fpr,
)
from src.common.logging_utils import get_logger  # noqa: E402
from src.common.paths import LOGS  # noqa: E402
from w17_common import (  # noqa: E402
    FULL_ROOT, iter_full_runs, load_full_run, json_safe, md_table,
    write_audit, write_markdown, write_table,
)

LOG = get_logger("w17_c", LOGS / "w17_c_distribution_drift.log")
FB_DATASETS = ["msl", "smap", "psm", "swat", "wadi"]
CANONICAL = FULL_ROOT / "data" / "canonical"
CLIP = 20.0                    # frozen FB global clip
KS_SUBSAMPLE = 20000
CORR_SUBSAMPLE = 200000
N_BLOCKS = 10


def load_canonical(ds: str):
    d = CANONICAL / ds
    x_tr = np.load(d / "train.npy", mmap_mode="r")
    x_te = np.load(d / "test.npy", mmap_mode="r")
    y = np.load(d / "test_label.npy")
    return np.asarray(x_tr, dtype=np.float32), np.asarray(x_te, dtype=np.float32), np.asarray(y).astype(bool)


def subsample_rows(n: int, k: int) -> np.ndarray:
    if n <= k:
        return np.arange(n)
    return np.linspace(0, n - 1, k).astype(int)


def feature_stats(fit, calib, test_normal):
    """Per-feature Fit statistics and shift of the other two blocks."""
    mu = np.nanmean(fit.astype(np.float64), axis=0)
    sd = np.nanstd(fit.astype(np.float64), axis=0)
    sd_safe = np.where(sd > 0, sd, np.nan)
    out = {"mu": mu, "sd": sd, "sd_safe": sd_safe}

    def block_shift(block):
        m = np.nanmean(block.astype(np.float64), axis=0)
        with np.errstate(invalid="ignore", divide="ignore"):
            return (m - mu) / sd_safe

    out["calib_shift_sigma"] = block_shift(calib)
    out["testnorm_shift_sigma"] = block_shift(test_normal)

    idx_fit = subsample_rows(len(fit), KS_SUBSAMPLE)
    idx_cal = subsample_rows(len(calib), KS_SUBSAMPLE)
    idx_te = subsample_rows(len(test_normal), KS_SUBSAMPLE)
    n_feat = fit.shape[1]
    fit_s = fit[idx_fit]
    cal_s = calib[idx_cal]
    te_s = test_normal[idx_te]
    out["ks_fit_calib"] = np.array([
        ks_two_sample(fit_s[:, j], cal_s[:, j])["ks"] for j in range(n_feat)])
    out["ks_fit_testnorm"] = np.array([
        ks_two_sample(fit_s[:, j], te_s[:, j])["ks"] for j in range(n_feat)])
    out["ks_calib_testnorm"] = np.array([
        ks_two_sample(cal_s[:, j], te_s[:, j])["ks"] for j in range(n_feat)])

    def clip_frac(block):
        z = np.abs((block.astype(np.float64) - mu) / np.where(sd > 0, sd, np.nan))
        return np.nanmean(z > CLIP, axis=0)

    out["clip_frac_calib"] = clip_frac(calib)
    out["clip_frac_testnorm"] = clip_frac(test_normal)
    out["const_in_fit"] = sd <= 1e-12
    return out


def mahalanobis_block_means(fit, blocks, names):
    """Mahalanobis distance of each block's mean vector from the Fit mean."""
    fit_d = fit.astype(np.float64)
    mu = np.nanmean(fit_d, axis=0)
    idx = subsample_rows(len(fit_d), CORR_SUBSAMPLE)
    sub = fit_d[idx]
    # pairwise-complete covariance is overkill here; columns with NaN are imputed by the block mean
    sub = np.where(np.isfinite(sub), sub, np.nanmean(sub, axis=0))
    cov = np.cov(sub, rowvar=False)
    d = cov.shape[0]
    ridge = 1e-6 * max(np.trace(cov) / d, 1e-12)
    cov = cov + ridge * np.eye(d)
    try:
        inv = np.linalg.inv(cov)
    except np.linalg.LinAlgError:  # pragma: no cover
        inv = np.linalg.pinv(cov)
    out = {}
    for name, blk in zip(names, blocks):
        m = np.nanmean(blk.astype(np.float64), axis=0)
        m = np.where(np.isfinite(m), m, mu)
        delta = m - mu
        out[name] = float(np.sqrt(max(delta @ inv @ delta, 0.0)))
    return out


def corr_matrix(block):
    import pandas as pd

    idx = subsample_rows(len(block), CORR_SUBSAMPLE)
    df = pd.DataFrame(block[idx].astype(np.float64))
    c = df.corr().to_numpy()
    return np.nan_to_num(c, nan=0.0, posinf=0.0, neginf=0.0)


def block_curve(train, test, n_blocks=N_BLOCKS):
    """Median |z-shift| trajectory across temporal blocks (train, then test)."""
    mu = np.nanmean(train.astype(np.float64), axis=0)
    sd = np.nanstd(train.astype(np.float64), axis=0)
    sd = np.where(sd > 0, sd, np.nan)

    def curve(x):
        edges = np.linspace(0, len(x), n_blocks + 1).astype(int)
        vals = []
        for a, b in zip(edges[:-1], edges[1:]):
            seg = x[a:b]
            if len(seg) < 10:
                vals.append(np.nan)
                continue
            m = np.nanmean(seg.astype(np.float64), axis=0)
            with np.errstate(invalid="ignore"):
                z = np.abs((m - mu) / sd)
            vals.append(float(np.nanmedian(z)))
        return vals

    return {"train": curve(train), "test": curve(test)}


def analyse_dataset(ds: str):
    LOG.info("[%s] loading canonical arrays", ds)
    x_tr, x_te, y = load_canonical(ds)
    # columns with fewer than 10 finite Fit values cannot carry statistics (WADI has 4 all-NaN)
    finite_fit = np.isfinite(x_tr[: int(round(len(x_tr) * 0.9))]).sum(axis=0)
    ok = finite_fit >= 10
    n_invalid = int((~ok).sum())
    if n_invalid:
        LOG.info("[%s] dropping %d degenerate (all-NaN) columns from drift statistics", ds, n_invalid)
        x_tr = x_tr[:, ok]
        x_te = x_te[:, ok]
    n_fit = int(round(len(x_tr) * 0.9))
    fit, calib = x_tr[:n_fit], x_tr[n_fit:]
    test_normal = x_te[~y]
    feat = feature_stats(fit, calib, test_normal)

    maha = mahalanobis_block_means(
        fit, [calib, test_normal], ["calibration", "test_normal"])
    c_fit = corr_matrix(fit)
    c_cal = corr_matrix(calib)
    c_te = corr_matrix(test_normal)
    iu = np.triu_indices(c_fit.shape[0], k=1)
    d_cal_fit = np.abs(c_cal - c_fit)[iu]
    d_te_fit = np.abs(c_te - c_fit)[iu]
    d_te_cal = np.abs(c_te - c_cal)[iu]
    largest_pairs = []
    diff = np.abs(c_te - c_cal)
    flat_order = np.argsort(diff[iu])[::-1][:5]
    for k in flat_order:
        i, j = iu[0][k], iu[1][k]
        largest_pairs.append({"i": int(i), "j": int(j),
                              "corr_calib": float(c_cal[i, j]), "corr_test": float(c_te[i, j]),
                              "abs_delta": float(diff[i, j])})

    curve = block_curve(x_tr, x_te)

    # constant-in-Fit but varying in test
    const = np.flatnonzero(feat["const_in_fit"])
    varying_after = []
    for j in const:
        te_col = test_normal[:, j]
        if np.nanstd(te_col) > 0:
            varying_after.append({"index": int(j),
                                  "test_std": float(np.nanstd(te_col)),
                                  "test_min": float(np.nanmin(te_col)),
                                  "test_max": float(np.nanmax(te_col))})

    def agg(a):
        a = np.asarray(a, dtype=np.float64)
        a = a[np.isfinite(a)]
        return {"median": float(np.median(a)) if a.size else None,
                "p90": float(np.quantile(a, 0.9)) if a.size else None,
                "max": float(a.max()) if a.size else None} if a.size else {}

    return {
        "dataset": ds,
        "n_train": int(len(x_tr)),
        "n_fit": int(n_fit),
        "n_calib": int(len(calib)),
        "n_test": int(len(x_te)),
        "n_test_normal": int(len(test_normal)),
        "n_features": int(x_tr.shape[1]),
        "n_degenerate_columns_dropped": n_invalid,
        "marginal": {
            "abs_shift_calib_vs_fit": agg(np.abs(feat["calib_shift_sigma"])),
            "abs_shift_testnorm_vs_fit": agg(np.abs(feat["testnorm_shift_sigma"])),
            "signed_shift_calib_median": float(np.nanmedian(feat["calib_shift_sigma"])),
            "signed_shift_testnorm_median": float(np.nanmedian(feat["testnorm_shift_sigma"])),
            "ks_fit_calib": agg(feat["ks_fit_calib"]),
            "ks_fit_testnorm": agg(feat["ks_fit_testnorm"]),
            "ks_calib_testnorm": agg(feat["ks_calib_testnorm"]),
            "clip_fraction_calib_median": float(np.nanmedian(feat["clip_frac_calib"])),
            "clip_fraction_testnorm_median": float(np.nanmedian(feat["clip_frac_testnorm"])),
            "n_features_clip_frac_gt_1pct_testnorm":
                int(np.nansum(feat["clip_frac_testnorm"] > 0.01)),
        },
        "joint": {
            "mahalanobis_calib": maha["calibration"],
            "mahalanobis_test_normal": maha["test_normal"],
            "ratio_test_over_calib": (maha["test_normal"] / maha["calibration"]
                                      if maha["calibration"] > 0 else None),
        },
        "correlation": {
            "mean_abs_delta_calib_vs_fit": float(np.mean(d_cal_fit)),
            "mean_abs_delta_testnorm_vs_fit": float(np.mean(d_te_fit)),
            "mean_abs_delta_testnorm_vs_calib": float(np.mean(d_te_cal)),
            "frobenius_testnorm_vs_calib": float(np.sqrt(np.sum(d_te_cal ** 2))),
            "largest_changed_pairs": largest_pairs,
        },
        "regime_trajectory": curve,
        "constant_in_fit": {
            "n_constant": int(len(const)),
            "n_constant_but_varying_in_test": int(len(varying_after)),
            "examples": varying_after[:10],
        },
        "feature_table": [
            {
                "dataset": ds, "feature_index": j,
                "fit_mean": float(feat["mu"][j]),
                "fit_std": float(feat["sd"][j]),
                "calib_shift_sigma": float(feat["calib_shift_sigma"][j]),
                "testnorm_shift_sigma": float(feat["testnorm_shift_sigma"][j]),
                "ks_fit_calib": float(feat["ks_fit_calib"][j]),
                "ks_fit_testnorm": float(feat["ks_fit_testnorm"][j]),
                "ks_calib_testnorm": float(feat["ks_calib_testnorm"][j]),
                "clip_frac_calib": float(feat["clip_frac_calib"][j]),
                "clip_frac_testnorm": float(feat["clip_frac_testnorm"][j]),
                "constant_in_fit": bool(feat["const_in_fit"][j]),
            }
            for j in range(x_tr.shape[1])
        ],
    }


def score_drift() -> dict:
    """Calib vs test-normal score distribution, per stored run."""
    rows = []
    by_dataset = defaultdict(list)
    for r in iter_full_runs():
        try:
            x = load_full_run(r)
        except Exception:
            continue
        y = x["y_test"].astype(bool)
        calib = x["calibration_scores"]
        test_normal = x["test_scores"][~y]
        ks = ks_two_sample(calib, test_normal)
        q25, q75 = np.quantile(calib, [0.25, 0.75])
        robust_scale = (q75 - q25) / 1.349
        if not np.isfinite(robust_scale) or robust_scale <= 0:
            robust_scale = calib.std() if calib.std() > 0 else 1.0
        mean_shift = (test_normal.mean() - calib.mean()) / (calib.std() if calib.std() > 0 else 1.0)
        median_shift = (np.median(test_normal) - np.median(calib)) / robust_scale
        q95_c, q99_c = np.quantile(calib, [0.95, 0.99])
        q95_t, q99_t = np.quantile(test_normal, [0.95, 0.99])
        keys = x["threshold_keys"]
        idx = keys.index("0.01") if "0.01" in keys else min(2, len(keys) - 1)
        thr = float(x["thresholds"][idx])
        fpr = realized_fpr(x["y_test"], x["test_scores"], thr)["fpr"]
        rec = {
            "dataset": r.dataset, "detector": r.detector, "seed": r.seed,
            "ks_calib_vs_testnormal": ks["ks"],
            "mean_shift_sigma": float(mean_shift),
            "median_shift_robust_sigma": float(median_shift),
            "q95_ratio": float(q95_t / q95_c) if q95_c != 0 else None,
            "q99_ratio": float(q99_t / q99_c) if q99_c != 0 else None,
            "test_fpr_at_1pct": fpr,
        }
        rows.append(rec)
        by_dataset[r.dataset].append(rec)

    agg = {}
    for ds, rs in by_dataset.items():
        agg[ds] = {
            "n_runs": len(rs),
            "median_ks_calib_vs_testnormal": float(np.median([r["ks_calib_vs_testnormal"] for r in rs])),
            "median_mean_shift_sigma": float(np.median([r["mean_shift_sigma"] for r in rs])),
            "median_median_shift_robust_sigma":
                float(np.median([r["median_shift_robust_sigma"] for r in rs])),
            "median_q95_ratio": float(np.median([r["q95_ratio"] for r in rs if r["q95_ratio"] is not None])),
            "median_q99_ratio": float(np.median([r["q99_ratio"] for r in rs if r["q99_ratio"] is not None])),
            "frac_runs_q99_ratio_gt_1p5":
                float(np.mean([r["q99_ratio"] is not None and r["q99_ratio"] > 1.5 for r in rs])),
            "median_test_fpr_at_1pct": float(np.median([r["test_fpr_at_1pct"] for r in rs])),
            "frac_runs_overshooting_2x": float(np.mean([r["test_fpr_at_1pct"] > 0.02 for r in rs])),
        }
    return {"per_run": rows, "aggregate": agg}


def main() -> int:
    LOG.info("W1.7-C starting")
    ds_results = {}
    feature_rows = []
    for ds in FB_DATASETS:
        res = analyse_dataset(ds)
        ds_results[ds] = res
        feature_rows.extend(res.pop("feature_table"))
        LOG.info("[%s] marginal median |shift| calib=%.3f sigma test=%.3f sigma; "
                 "KS(calib,testnorm) median=%.3f; corr delta=%.3f",
                 ds,
                 res["marginal"]["abs_shift_calib_vs_fit"]["median"],
                 res["marginal"]["abs_shift_testnorm_vs_fit"]["median"],
                 res["marginal"]["ks_calib_testnorm"]["median"],
                 res["correlation"]["mean_abs_delta_testnorm_vs_calib"])

    LOG.info("score-level drift over stored runs")
    sdrift = score_drift()

    payload = json_safe({
        "module": "W1.7-C",
        "data_source": "data/canonical/<dataset>/{train,test,test_label}.npy (read-only, same arrays as FB)",
        "clip_constant": CLIP,
        "protocol": "FB: Fit = first 90% of official train (after documented warm-up trim), Calib = last 10%",
        "per_dataset": ds_results,
        "score_drift": sdrift,
    })
    write_audit("w17_c_distribution_drift.json", payload)
    write_table("w17_c_feature_drift.csv",
                ["dataset", "feature_index", "fit_mean", "fit_std", "calib_shift_sigma",
                 "testnorm_shift_sigma", "ks_fit_calib", "ks_fit_testnorm", "ks_calib_testnorm",
                 "clip_frac_calib", "clip_frac_testnorm", "constant_in_fit"],
                feature_rows)
    write_table("w17_c_score_drift.csv",
                ["dataset", "detector", "seed", "ks_calib_vs_testnormal", "mean_shift_sigma",
                 "median_shift_robust_sigma", "q95_ratio", "q99_ratio", "test_fpr_at_1pct"],
                sdrift["per_run"])

    rows = []
    for ds in FB_DATASETS:
        r = ds_results[ds]
        sd = sdrift["aggregate"].get(ds, {})
        rows.append([
            ds.upper(),
            f"{r['marginal']['abs_shift_calib_vs_fit']['median']:.3f}",
            f"{r['marginal']['abs_shift_testnorm_vs_fit']['median']:.3f}",
            f"{r['marginal']['ks_calib_testnorm']['median']:.3f}",
            f"{r['joint']['mahalanobis_calib']:.2f}" if r['joint']['mahalanobis_calib'] is not None else "—",
            f"{r['joint']['mahalanobis_test_normal']:.2f}" if r['joint']['mahalanobis_test_normal'] is not None else "—",
            f"{r['correlation']['mean_abs_delta_testnorm_vs_calib']:.3f}",
            f"{r['constant_in_fit']['n_constant']}/{r['constant_in_fit']['n_constant_but_varying_in_test']}",
            f"{sd.get('median_ks_calib_vs_testnormal', float('nan')):.3f}",
            f"{sd.get('median_median_shift_robust_sigma', float('nan')):+.2f}",
            f"{sd.get('median_q99_ratio', float('nan')):.2f}",
            f"{100*sd.get('median_test_fpr_at_1pct', float('nan')):.1f}%",
            f"{100*sd.get('frac_runs_overshooting_2x', float('nan')):.0f}%",
        ])
    md = [
        "# W1.7-C — Normal / joint / correlation / regime drift",
        "",
        "Computed from the canonical arrays the full-baseline detectors actually consumed.",
        "Feature shifts are in **Fit-sigma** units. The last four columns describe the **scores**",
        "the detectors produced: Calib vs test-normal, which is the quantity the threshold is",
        "supposed to transfer across.",
        "",
        md_table(["dataset", "median |shift| Calib vs Fit", "median |shift| TestNormal vs Fit",
                  "median KS(Calib,TestNormal)", "Mahalanobis Calib", "Mahalanobis TestNormal",
                  "mean |Δcorr| TestNormal vs Calib", "const/varies",
                  "score KS", "score median shift (σ)", "score q99 ratio",
                  "median test FPR @1%", "runs > 2x target"],
                 rows),
        "",
        "Kolmogorov–Smirnov alone does **not** predict the FPR failure: MSL has the second-highest",
        "score KS yet undershoots its target, because its test scores are *lower* than the","calibration scores (q99 ratio < 1). The sign and the tail ratio matter, not the shape change.",
        "",
        "## Regime trajectory (median |z-shift| vs Fit, 10 temporal blocks)",
        "",
        "Train blocks show how atypical the calibration tail is; test blocks show how the test",
        "period moves relative to the training period.",
        "",
    ]
    traj_header = ["dataset"] + [f"train[{i}]" for i in range(N_BLOCKS)] + \
                  [f"test[{i}]" for i in range(N_BLOCKS)]
    traj_rows = []
    for ds in FB_DATASETS:
        t = ds_results[ds]["regime_trajectory"]
        traj_rows.append([ds.upper()] + [f"{v:.2f}" for v in t["train"]] +
                         [f"{v:.2f}" for v in t["test"]])
    md.append(md_table(traj_header, traj_rows))
    md += ["", "## Largest correlation-structure changes (TestNormal vs Calib)", ""]
    for ds in FB_DATASETS:
        pairs = ds_results[ds]["correlation"]["largest_changed_pairs"]
        md.append(f"- **{ds.upper()}**: " + "; ".join(
            f"({p['i']},{p['j']}) {p['corr_calib']:.2f}->{p['corr_test']:.2f}" for p in pairs[:3]))
    md.append("")
    write_markdown("w17_c_distribution_drift.md", "\n".join(md))
    LOG.info("W1.7-C done")
    print(json.dumps(json_safe({
        ds: {
            "marginal_calib_shift": ds_results[ds]["marginal"]["abs_shift_calib_vs_fit"]["median"],
            "marginal_test_shift": ds_results[ds]["marginal"]["abs_shift_testnorm_vs_fit"]["median"],
            "ks_calib_test": ds_results[ds]["marginal"]["ks_calib_testnorm"]["median"],
            "corr_delta": ds_results[ds]["correlation"]["mean_abs_delta_testnorm_vs_calib"],
            "score_ks": sdrift["aggregate"][ds]["median_ks_calib_vs_testnormal"],
            "score_median_shift": sdrift["aggregate"][ds]["median_median_shift_robust_sigma"],
            "score_q99_ratio": sdrift["aggregate"][ds]["median_q99_ratio"],
            "fpr_at_1pct": sdrift["aggregate"][ds]["median_test_fpr_at_1pct"],
        } for ds in FB_DATASETS
    }), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
