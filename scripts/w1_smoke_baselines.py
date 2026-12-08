"""W1.5 — baseline interface verification and GPU smoke test.

Two things are produced:

1. **Interface verification** for every registered baseline: construct from config, fit on a
   small slice, run a one-batch forward, check the output contract (shape / finite /
   non-degenerate), and run the causality probes:
     * prefix invariance  — scores are unchanged when only past rows are available;
     * future perturbation — modifying future rows must not change past scores.
2. **GPU smoke test** of one light model (AE) end-to-end on SWaT / PSM / MSL, with the full
   frozen evaluation bundle at the primary calibration FPR plus a small FPR sweep.

This is a smoke test, not the W2+ full experiment suite.
"""
from __future__ import annotations

import csv
import json
import sys
import time
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402

from src.baselines.base import BaseBaseline, get_torch_device  # noqa: E402
from src.baselines.registry import build_baseline, list_baselines  # noqa: E402
from src.common.config import get, load_config  # noqa: E402
from src.common.logging_utils import get_logger  # noqa: E402
from src.common.paths import AUDIT, LOGS, TABLES, ensure_dir  # noqa: E402
from src.common.runctx import RunContext, atomic_write_json  # noqa: E402
from src.common.seeding import set_global_seed  # noqa: E402
from src.data.dataset import prepare_dataset  # noqa: E402
from src.evaluation.report import RESULT_COLUMNS, evaluate_at_fprs, evaluate_scores, flatten_result  # noqa: E402

INTERFACE_JSON = AUDIT / "w1_baseline_interface.json"
INTERFACE_MD = AUDIT / "w1_baseline_interface.md"
SMOKE_CSV = TABLES / "w1_smoke_results.csv"
SWEEP_CSV = TABLES / "w1_smoke_fpr_sweep.csv"


# --------------------------------------------------------------------------- probes
def _close_enough(a: np.ndarray, b: np.ndarray, rel: float = 1e-6) -> tuple:
    """Scale-aware comparison for scores spanning many orders of magnitude."""
    a = np.asarray(a, dtype=np.float64)
    b = np.asarray(b, dtype=np.float64)
    if not (np.isfinite(a).all() and np.isfinite(b).all()):
        return False, float("inf")
    scale = max(1.0, float(np.max(np.abs(a))), float(np.max(np.abs(b))))
    max_abs = float(np.max(np.abs(a - b)))
    return bool(max_abs <= rel * scale), max_abs


def causality_probes(model: BaseBaseline, X: np.ndarray) -> dict:
    """Prefix invariance + future perturbation on a short slice."""
    k = max(int(len(X) // 2), 10)
    base = np.asarray(X[: 2 * k], dtype=np.float32)

    # 1) prefix invariance: score(X[:k]) must equal score(X)[:k]
    s_full = model.score(base)
    s_pref = model.score(base[:k])
    pref_ok, pref_diff = _close_enough(s_full[:k], s_pref)

    # 2) future perturbation: modifying rows >= k must not change scores < k
    pert = base.copy()
    pert[k:] = pert[k:] + 5.0
    s_pert = model.score(pert)
    fut_ok, fut_diff = _close_enough(s_full[:k], s_pert[:k])

    return {
        "prefix_invariance": pref_ok,
        "future_perturbation_past_unchanged": fut_ok,
        "max_abs_diff_prefix": pref_diff,
        "max_abs_diff_future": fut_diff,
        "probe_tolerance": "max_abs_diff <= 1e-6 * max(1, max|score|)",
    }


def interface_check(bundle, device: str, fit_rows: int, score_rows: int, pypots_override: dict) -> list:
    rows = []
    for name in list_baselines():
        entry = {"baseline": name, "status": "FAIL", "error": None}
        t0 = time.perf_counter()
        try:
            cfg = load_config(f"baselines/{name}.yaml")
            bcfg = dict(get(cfg, "baseline.config", {}) or {})
            if name == "pypots":
                bcfg.update(pypots_override or {})
            model = build_baseline(name, bcfg, device=device, seed=42)
            X_fit = bundle.X_fit[:fit_rows]
            X_eval = bundle.X_test[:score_rows]
            model.fit(X_fit)
            t_fit = time.perf_counter() - t0
            scores = np.asarray(model.score(X_eval), dtype=np.float64)
            entry.update({
                "requires_training": model.requires_training,
                "supports_gpu": model.supports_gpu,
                "online_capable_declared": model.online_capable,
                "device_used": str(getattr(model, "device_", model.device)),
                "n_scores": int(scores.size),
                "score_shape_ok": bool(scores.shape == (len(X_eval),)),
                "all_finite": bool(np.isfinite(scores).all()),
                "score_std": float(np.nanstd(scores)),
                "non_degenerate": bool(np.nanstd(scores) > 1e-12),
                "fit_seconds": round(t_fit, 3),
            })
            probes = causality_probes(model, X_eval[: min(len(X_eval), 2000)])
            entry.update(probes)
            entry["online_capable_measured"] = bool(
                probes["prefix_invariance"] and probes["future_perturbation_past_unchanged"]
            )
            ok = (entry["score_shape_ok"] and entry["all_finite"] and entry["non_degenerate"])
            entry["status"] = "PASS" if ok else "FAIL"
        except Exception as exc:
            entry["error"] = f"{type(exc).__name__}: {exc}"
            entry["traceback"] = traceback.format_exc()
            entry["total_seconds"] = round(time.perf_counter() - t0, 3)
            rows.append(entry)
            continue
        entry["total_seconds"] = round(time.perf_counter() - t0, 3)
        rows.append(entry)
    return rows


# --------------------------------------------------------------------------- smoke
def run_light_model(config, run: RunContext, log) -> list:
    device = get(config, "runtime.device", "cuda")
    dev = get_torch_device(device)
    seed = int(get(config, "experiment.seed", 42))
    light = get(config, "experiment.light_model", {})
    name = light.get("name", "ae")
    bcfg = dict(light.get("config", {}) or {})
    primary_fpr = float(get(config, "evaluation.primary_fpr", 0.01))
    fprs = list(get(config, "evaluation.target_fprs", [0.001, 0.005, 0.01, 0.02, 0.05]))
    merge_gap = int(get(config, "evaluation.merge_gap", 0))
    split_cfg = dict(get(config, "data.split", {}) or {})

    rows, sweep_rows = [], []
    for ds in light.get("datasets", []) or get(config, "experiment.datasets", []):
        log.info("=== dataset %s ===", ds)
        bundle = prepare_dataset(ds, split_config=split_cfg)
        set_global_seed(seed)
        model = build_baseline(name, bcfg, device=str(dev), seed=seed)
        t0 = time.perf_counter()
        model.fit(bundle.X_fit)
        t_fit = time.perf_counter() - t0
        t0 = time.perf_counter()
        calib_scores = np.asarray(model.score(bundle.X_calib), dtype=np.float64)
        test_scores = np.asarray(model.score(bundle.X_test), dtype=np.float64)
        t_score = time.perf_counter() - t0
        if len(test_scores) != len(bundle.y_test):
            raise RuntimeError(f"{ds}: score length {len(test_scores)} != test rows {len(bundle.y_test)}")

        res = evaluate_scores(bundle.y_test, test_scores, calib_scores=calib_scores,
                              target_fpr=primary_fpr, merge_gap=merge_gap)
        sweep = evaluate_at_fprs(bundle.y_test, test_scores, calib_scores, fprs=fprs,
                                 merge_gap=merge_gap)

        ds_dir = run.dir / ds
        ensure_dir(ds_dir)
        np.savez_compressed(ds_dir / "scores.npz", calib=calib_scores, test=test_scores,
                            y_test=bundle.y_test)
        payload = {
            "dataset": ds,
            "baseline": name,
            "baseline_config": bcfg,
            "seed": seed,
            "device": str(dev),
            "bundle": bundle.summary(),
            "timing": {"fit_seconds": round(t_fit, 3), "score_seconds": round(t_score, 3)},
            "metrics_primary": res,
            "metrics_by_fpr": sweep,
            "online_capable": model.online_capable,
        }
        atomic_write_json(Path(ds_dir) / "metrics.json", payload)

        row = flatten_result(ds, name, seed, res)
        row["device"] = str(dev)
        row["fit_seconds"] = round(t_fit, 3)
        row["score_seconds"] = round(t_score, 3)
        row["online_capable"] = model.online_capable
        rows.append(row)
        for key, r in sweep.items():
            srow = flatten_result(ds, name, seed, r)
            srow["fpr_key"] = key
            sweep_rows.append(srow)

        log.info(
            "%s %s | AUROC %.4f AP %.4f F1 %.4f eventRecall %.3f FAR/10k %.2f | fit %.1fs score %.1fs",
            ds, name, res["auroc"], res["auprc_ap"], res["f1"], res["event_recall"],
            res["far_per_10k_normal"], t_fit, t_score,
        )
    run.write_json("smoke_rows.json", rows)
    return rows, sweep_rows


def write_csv(path: Path, rows: list, extra_cols: list) -> None:
    ensure_dir(path.parent)
    cols = list(RESULT_COLUMNS) + [c for c in extra_cols if c not in RESULT_COLUMNS]
    with open(path, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow(r)


def render_interface_md(rows, gpu_info) -> str:
    lines = [
        "# W1.5 — Baseline interface verification",
        "",
        f"- GPU: {gpu_info}",
        "",
        "| baseline | status | device | output shape ok | finite | non-degenerate | online measured | prefix inv. | future-perturb. | fit s | total s |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        lines.append(
            f"| {r['baseline']} | **{r['status']}** | {r.get('device_used', '—')} | "
            f"{r.get('score_shape_ok')} | {r.get('all_finite')} | {r.get('non_degenerate')} | "
            f"{r.get('online_capable_measured')} | {r.get('prefix_invariance')} | "
            f"{r.get('future_perturbation_past_unchanged')} | {r.get('fit_seconds', '—')} | "
            f"{r.get('total_seconds', '—')} |"
        )
    lines += ["", "## Notes", ""]
    for r in rows:
        if r.get("error"):
            lines.append(f"- **{r['baseline']}** FAILED: `{r['error']}`")
    non_causal = [r["baseline"] for r in rows
                  if r.get("online_capable_measured") is False and r["status"] == "PASS"]
    if non_causal:
        lines.append(
            "- Causality probes failed for: "
            + ", ".join(non_causal)
            + ". These models are declared non-online; the flag is stored with every result row "
              "and they must not be used for online claims."
        )
    lines.append("")
    return "\n".join(lines)


def main() -> int:
    ensure_dir(AUDIT)
    ensure_dir(TABLES)
    ensure_dir(LOGS)
    config = load_config("smoke.yaml")
    log = get_logger("w1_smoke", LOGS / "w1_smoke.log")
    device = get(config, "runtime.device", "cuda")
    dev = get_torch_device(device)
    gpu_info = f"{dev} (CUDA available)"
    log.info("starting W1.5 smoke on device %s", dev)

    run = RunContext("w1_gpu_smoke", config=config)
    log.info("run id %s -> %s", run.run_id, run.dir)
    try:
        # 1) interface verification on the highest-dimensional dataset
        bundle = prepare_dataset("msl", split_config=dict(get(config, "data.split", {}) or {}))
        ic = get(config, "experiment.interface_check", {}) or {}
        rows = interface_check(
            bundle, str(dev),
            fit_rows=int(ic.get("fit_rows", 3000)),
            score_rows=int(ic.get("score_rows", 2000)),
            pypots_override=dict(ic.get("pypots", {}) or {}),
        )
        atomic_write_json(INTERFACE_JSON, {"gpu": gpu_info, "checks": rows})
        (INTERFACE_MD).write_text(render_interface_md(rows, gpu_info), encoding="utf-8")
        n_pass = sum(1 for r in rows if r["status"] == "PASS")
        log.info("interface check: %d/%d PASS", n_pass, len(rows))

        # 2) light-model GPU smoke on the three datasets
        smoke_rows, sweep_rows = run_light_model(config, run, log)
        write_csv(SMOKE_CSV, smoke_rows,
                  ["device", "fit_seconds", "score_seconds", "online_capable"])
        write_csv(SWEEP_CSV, sweep_rows,
                  ["device", "fit_seconds", "score_seconds", "online_capable", "fpr_key"])
        run.finish(n_interface_pass=n_pass, n_interface=len(rows), n_smoke=len(smoke_rows))
        log.info("smoke complete; %s", run.dir)
        print(json.dumps({
            "run_id": run.run_id,
            "device": str(dev),
            "interface_pass": f"{n_pass}/{len(rows)}",
            "smoke_datasets": [r["dataset"] for r in smoke_rows],
            "tables": [str(SMOKE_CSV), str(SWEEP_CSV)],
        }, ensure_ascii=False))
        return 0 if n_pass == len(rows) and len(smoke_rows) == 3 else 1
    except Exception as exc:
        run.fail(exc)
        log.exception("smoke failed")
        return 2


if __name__ == "__main__":
    sys.exit(main())
