"""PREREG-08 / W5: multiscale false-alarm (FPR/FAR) research on normal calibration data.

This is an exploratory protocol study.  It uses only **Calibration** score series of the
PREREG-08 runs (all normal by construction) and never reads Test arrays or Test labels.  It
answers:

* is a fixed point-level FPR enough to describe the operational false-alarm burden?
* how do point FPR, alarm-episode FAR and their uncertainty behave across physical time scales?
* which time scales are statistically identifiable from the available normal history?
* how do a fixed threshold (Arm A), a strictly causal rolling threshold (Arm B) and a
  regime-aware threshold (Arm C, unavailable without regime labels) compare?

Outputs
-------
``results/prereg08/multiscale_fpr_summary.json``
``results/prereg08/multiscale_fpr_summary.csv``
``results/prereg08/timescale_identifiability.json``
"""
from __future__ import annotations

import datetime as _dt
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.common.paths import RESULTS  # noqa: E402
from src.data.specs import get_spec  # noqa: E402
from src.evaluation import multiscale_fpr as mf  # noqa: E402

P8 = RESULTS / "prereg08"
RUNS = RESULTS / "runs"
DATASETS = ["swat", "psm", "msl", "smap", "wadi"]
ALPHAS = [0.001, 0.005, 0.01, 0.02, 0.05]
PRIMARY_ALPHA = 0.01


def read_json(path: Path, default=None):
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else default


def latest_run(dataset: str):
    for run_dir in sorted(RUNS.glob(f"prereg08_{dataset}_w128__*"), reverse=True):
        if (run_dir / "run.json").is_file():
            return run_dir
    return None


def load_calib_scores(run_dir: Path, group: str = "B2") -> np.ndarray:
    with np.load(run_dir / "scores.npz") as z:
        key = f"{group}__calib"
        if key not in z:
            raise KeyError(f"{key} missing in {run_dir}")
        return np.asarray(z[key], dtype=np.float64)


def analyse_arm_a(scores: np.ndarray, sampling: float | None, alpha: float) -> dict:
    n = int(scores.size)
    half = n // 2
    fit_scores, eval_scores = scores[:half], scores[half:]
    threshold = mf.fixed_threshold(fit_scores, alpha)
    flags = eval_scores > threshold if threshold is not None else np.zeros(eval_scores.size, bool)
    n_eval = int(eval_scores.size)
    episodes = mf.alarm_episodes(flags)
    k = int(np.sum(flags))
    return {
        "threshold": threshold,
        "threshold_source": "first half of Calibration (normal only)",
        "n_eval_steps": n_eval,
        "point_fpr": mf.point_fpr(flags),
        "fpr_upper_95": mf.fpr_upper_bound(k, n_eval),
        "block_fpr": mf.block_fpr(flags, 10),
        "episodes": mf.episode_stats(episodes, flags),
        "far": mf.far_summary(episodes, n_eval, sampling),
        "effective_sample_size": mf.effective_sample_size(flags),
        "effective_tail": mf.effective_tail_points(eval_scores, alpha),
        "threshold_drift": mf.threshold_drift(fit_scores, alpha, 10),
    }


def analyse_arm_b(scores: np.ndarray, sampling: float | None, alpha: float,
                  merge_gap: int = 5) -> dict:
    n = int(scores.size)
    window = max(100, min(5000, n // 5))
    fallback = mf.fixed_threshold(scores[:max(1, window)], alpha)
    thresholds = mf.causal_rolling_threshold(scores, alpha, window=window,
                                             min_history=window, fallback=fallback)
    flags = mf.rolling_alarm_flags(scores, thresholds)
    # only evaluate where a real past-based threshold exists (drop the cold-start block)
    eval_flags = flags[window:]
    eval_scores = scores[window:]
    n_eval = int(eval_flags.size)
    episodes = mf.alarm_episodes(eval_flags, merge_gap=merge_gap)
    k = int(np.sum(eval_flags))
    return {
        "window": int(window),
        "cold_start_steps_excluded": int(window),
        "n_eval_steps": n_eval,
        "point_fpr": mf.point_fpr(eval_flags),
        "fpr_upper_95": mf.fpr_upper_bound(k, n_eval),
        "episodes": mf.episode_stats(episodes, eval_flags),
        "far": mf.far_summary(episodes, n_eval, sampling),
        "effective_sample_size": mf.effective_sample_size(eval_flags),
        "causality": "threshold at t uses scores strictly before t; cold-start uses a frozen "
                     "fallback estimated on the first window; no future data",
    }


def analyse_arm_c() -> dict:
    status = mf.regime_aware_status(regime_labels_available=False)
    return {"status": status["status"], "reason": status["reason"]}


def multiscale_metrics(flags: np.ndarray, sampling: float | None,
                       table: list) -> list:
    rows = []
    n = int(flags.size)
    duration = float(n) * float(sampling) if sampling else None
    for entry in table:
        row = {"timescale": entry["timescale"], "scale_seconds": entry["scale_seconds"],
               "status": entry["status"]}
        if entry["status"] == "IDENTIFIABLE":
            steps = max(1, int(round(float(entry["steps_per_scale"]))))
            blocks = mf.multiscale_alarm_blocks(flags, steps)
            block_fprs = []
            for i in range(blocks["n_blocks"]):
                block = flags[i * steps:(i + 1) * steps]
                if block.size:
                    block_fprs.append(float(block.mean()))
            n_episodes = int(blocks["n_episodes_at_scale"])
            row.update({
                "steps_per_block": steps,
                "n_blocks": blocks["n_blocks"],
                "block_fpr_mean": float(np.mean(block_fprs)) if block_fprs else None,
                "block_fpr_max": float(np.max(block_fprs)) if block_fprs else None,
                "n_alarm_blocks": blocks["n_alarm_blocks"],
                "n_episodes_at_scale": n_episodes,
                "far_at_scale_per_hour": (n_episodes * 3600.0 / duration
                                          if duration else None),
                "far_at_scale_per_day": (n_episodes * 24 * 3600.0 / duration
                                         if duration else None),
                "far_at_scale_per_week": (n_episodes * 7 * 24 * 3600.0 / duration
                                          if duration else None),
                "normal_duration_seconds": duration,
            })
        else:
            row["reason"] = entry.get("reason")
        rows.append(row)
    return rows


def main() -> int:
    summary = {"phase": "PREREG-08", "work_package": "W5",
               "generated_utc": _dt.datetime.now(_dt.timezone.utc).isoformat(),
               "test_accessed": False, "label_free": True,
               "data_scope": "Calibration scores of the PREREG-08 90/10 runs (normal only); "
                             "no Test array or Test label is read",
               "primary_alpha": PRIMARY_ALPHA, "alphas": ALPHAS,
               "alarm_merge_gap_steps": mf.ALARM_MERGE_GAP_STEPS,
               "datasets": {}, "csv_rows": []}
    identifiability = {"phase": "PREREG-08", "work_package": "W5",
                       "generated_utc": summary["generated_utc"], "datasets": {}}
    for ds in DATASETS:
        spec = get_spec(ds)
        sampling = spec.documented_sampling_seconds
        run_dir = latest_run(ds)
        if run_dir is None:
            summary["datasets"][ds] = {"status": "NOT_AVAILABLE",
                                       "reason": "no PREREG-08 training run"}
            continue
        scores = load_calib_scores(run_dir, "B2")
        n = int(scores.size)
        table = mf.timescale_table(n, sampling)
        arm_a = analyse_arm_a(scores, sampling, PRIMARY_ALPHA)
        identifiability["datasets"][ds] = {
            "sampling_seconds": sampling,
            "sampling_source": "src/data/specs.py documented_sampling_seconds; canonical "
                               "arrays carry no timestamps (timestamps_present=False)",
            "n_calibration_steps": n,
            "normal_duration_seconds": (float(n) * float(sampling) if sampling else None),
            "n_identifiable_scales": sum(1 for e in table if e["status"] == "IDENTIFIABLE"),
            "n_total_scales": len(table),
            "scales": table,
            "timescale_selection": mf.select_timescale(
                table, n, PRIMARY_ALPHA,
                observed_point_fpr=arm_a["point_fpr"]),
        }
        arms = {
            "A_fixed": arm_a,
            "B_rolling_causal": analyse_arm_b(scores, sampling, PRIMARY_ALPHA),
            "C_regime_aware": analyse_arm_c(),
        }
        base_flags = (scores > mf.fixed_threshold(scores[: n // 2], PRIMARY_ALPHA))
        multi = multiscale_metrics(base_flags, sampling, table)
        summary["datasets"][ds] = {
            "status": "OK",
            "run_id": json.loads((run_dir / "run.json").read_text(encoding="utf-8"))["run_id"],
            "split_id": "FB_v1.1_90_10",
            "sampling_seconds": sampling,
            "n_calibration_steps": n,
            "alpha_sweep": {
                f"alpha_{a}": {
                    "threshold": mf.fixed_threshold(scores[: n // 2], a),
                    "point_fpr_first_half_threshold_on_second_half":
                        analyse_arm_a(scores, sampling, a)["point_fpr"],
                    "fpr_upper_95": analyse_arm_a(scores, sampling, a)["fpr_upper_95"],
                } for a in ALPHAS},
            "threshold_ci": mf.threshold_bootstrap_ci(scores, PRIMARY_ALPHA),
            "arms": arms,
            "multiscale": multi,
        }
        for a in ALPHAS:
            analysis = analyse_arm_a(scores, sampling, a)
            summary["csv_rows"].append({
                "dataset": ds, "alpha": a, "sampling_seconds": sampling,
                "n_calibration_steps": n,
                "threshold": analysis["threshold"],
                "point_fpr": analysis["point_fpr"],
                "fpr_upper_95": analysis["fpr_upper_95"],
                "block_fpr_max": (analysis["block_fpr"] or {}).get("max"),
                "n_episodes": analysis["episodes"]["n_episodes"],
                "far_per_hour": analysis["far"]["per_hour"],
                "far_per_day": analysis["far"]["per_day"],
                "far_per_week": analysis["far"]["per_week"],
                "ess": analysis["effective_sample_size"],
            })
        print(f"[{ds}] sampling={sampling}s n_calib={n} "
              f"identifiable_scales={identifiability['datasets'][ds]['n_identifiable_scales']}"
              f"/{len(table)} armA_fpr={arms['A_fixed']['point_fpr']}")
    P8.mkdir(parents=True, exist_ok=True)
    (P8 / "multiscale_fpr_summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    (P8 / "timescale_identifiability.json").write_text(
        json.dumps(identifiability, indent=2, ensure_ascii=False), encoding="utf-8")

    columns = ["dataset", "alpha", "sampling_seconds", "n_calibration_steps", "threshold",
               "point_fpr", "fpr_upper_95", "block_fpr_max", "n_episodes",
               "far_per_hour", "far_per_day", "far_per_week", "ess"]
    csv_path = P8 / "multiscale_fpr_summary.csv"
    with open(csv_path, "w", encoding="utf-8", newline="") as fh:
        fh.write(",".join(columns) + "\n")
        for row in summary["csv_rows"]:
            fh.write(",".join("" if row.get(c) is None else str(row.get(c))
                              for c in columns) + "\n")
    print(json.dumps({"outputs": ["results/prereg08/multiscale_fpr_summary.json",
                                  "results/prereg08/multiscale_fpr_summary.csv",
                                  "results/prereg08/timescale_identifiability.json"],
                      "n_datasets": len(summary["datasets"])}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
