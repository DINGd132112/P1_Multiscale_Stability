"""Independent recomputation entry point (W0.4 / W1.6).

Reads the stored raw scores of a run and recomputes every reported metric with a
*separately written* code path (scikit-learn + plain loops), then diffs against the stored
``metrics.json``.  Any divergence indicates a metric bug or a non-deterministic step.

Usage
-----
    python scripts/w1_recompute_metrics.py [--run <run dir>] [--tol 1e-9]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402
from sklearn.metrics import average_precision_score, roc_auc_score  # noqa: E402

from src.common.paths import AUDIT, RAW_RESULTS, ensure_dir  # noqa: E402
from src.common.runctx import atomic_write_json  # noqa: E402

OUT_JSON = AUDIT / "w1_recompute.json"
OUT_MD = AUDIT / "w1_recompute.md"


def independent_metrics(y: np.ndarray, scores: np.ndarray, calib: np.ndarray,
                        target_fpr: float) -> dict:
    """Reference implementation, deliberately independent of src/evaluation."""
    y = np.asarray(y).astype(np.int64)
    s = np.asarray(scores, dtype=np.float64)
    c = np.asarray(calib, dtype=np.float64)

    thr = float(np.percentile(c, 100.0 * (1.0 - target_fpr), method="higher"))
    alarms = (s >= thr).astype(np.int64)

    tp = int(((y == 1) & (alarms == 1)).sum())
    fp = int(((y == 0) & (alarms == 1)).sum())
    fn = int(((y == 1) & (alarms == 0)).sum())
    n_normal = int((y == 0).sum())
    n_pos = int((y == 1).sum())

    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) else 0.0

    # events = maximal runs of ones, implemented with a plain index loop
    events = []
    start = None
    for i, v in enumerate(y):
        if v == 1 and start is None:
            start = i
        elif v == 0 and start is not None:
            events.append((start, i - 1))
            start = None
    if start is not None:
        events.append((start, len(y) - 1))

    detected = 0
    delays = []
    for (a, b) in events:
        hit = np.flatnonzero(alarms[a: b + 1])
        if hit.size:
            detected += 1
            delays.append(int(hit[0]))

    far = 1e4 * fp / n_normal if n_normal else float("nan")
    realized_calib_fpr = float((c >= thr).mean())
    return {
        "auroc": float(roc_auc_score(y, s)),
        "auprc_ap": float(average_precision_score(y, s)),
        "threshold": thr,
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "fp_steps": fp,
        "far_per_10k_normal": far,
        "n_events": len(events),
        "n_detected": detected,
        "event_recall": (detected / len(events)) if events else float("nan"),
        "mean_first_detection_delay": float(np.mean(delays)) if delays else float("nan"),
        "realized_calibration_fpr": realized_calib_fpr,
    }


def compare(stored: dict, ref: dict, tol: float) -> list:
    fields = list(ref.keys())
    rows = []
    for f in fields:
        a = stored.get(f, None)
        b = ref[f]
        if a is None:
            rows.append({"field": f, "stored": None, "recomputed": b, "abs_diff": None,
                         "match": False})
            continue
        if isinstance(b, float) and np.isnan(b):
            ok = bool(isinstance(a, float) and np.isnan(a))
            diff = 0.0 if ok else None
        else:
            diff = abs(float(a) - float(b))
            ok = bool(diff <= tol)
        rows.append({"field": f, "stored": float(a), "recomputed": float(b),
                     "abs_diff": (float(diff) if diff is not None else None), "match": ok})
    return rows


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", default=None, help="specific run dir; default = newest smoke run")
    ap.add_argument("--tol", type=float, default=1e-9)
    args = ap.parse_args()

    ensure_dir(AUDIT)
    if args.run:
        run_dir = Path(args.run)
    else:
        runs = sorted(RAW_RESULTS.glob("w1_gpu_smoke__*"), key=lambda p: p.stat().st_mtime)
        if not runs:
            print("no smoke run found", file=sys.stderr)
            return 2
        run_dir = runs[-1]

    cases = []
    for ds_dir in sorted(p for p in run_dir.iterdir() if p.is_dir()):
        scores_path = ds_dir / "scores.npz"
        metrics_path = ds_dir / "metrics.json"
        if not (scores_path.is_file() and metrics_path.is_file()):
            continue
        z = np.load(scores_path)
        stored = json.loads(metrics_path.read_text(encoding="utf-8"))
        primary = stored["metrics_primary"]
        target = float(primary["target_fpr"])
        ref = independent_metrics(z["y_test"], z["test"], z["calib"], target)
        rows = compare(primary, ref, args.tol)
        cases.append({
            "dataset": ds_dir.name,
            "baseline": stored.get("baseline"),
            "target_fpr": target,
            "all_match": all(r["match"] for r in rows),
            "max_abs_diff": max((r["abs_diff"] or 0.0) for r in rows),
            "fields": rows,
        })

    payload = {
        "run_dir": str(run_dir),
        "tolerance": args.tol,
        "n_cases": len(cases),
        "all_pass": all(c["all_match"] for c in cases),
        "cases": cases,
    }
    atomic_write_json(OUT_JSON, payload)

    lines = [
        "# W1.6 — Independent recomputation of stored metrics",
        "",
        f"- run: `{run_dir.name}`",
        f"- tolerance (absolute): `{args.tol}`",
        f"- cases: {len(cases)}",
        f"- result: **{'PASS' if payload['all_pass'] else 'FAIL'}**",
        "",
        "The recomputation uses scikit-learn and plain Python loops, i.e. a code path that is",
        "independent of `src/evaluation`. Labels are only used here for verification.",
        "",
        "| dataset | baseline | max abs diff | fields matched | status |",
        "|---|---|---|---|---|",
    ]
    for c in cases:
        n_ok = sum(1 for r in c["fields"] if r["match"])
        lines.append(
            f"| {c['dataset']} | {c['baseline']} | {c['max_abs_diff']:.3e} | "
            f"{n_ok}/{len(c['fields'])} | {'PASS' if c['all_match'] else 'FAIL'} |"
        )
    lines += ["", "## Field-level detail", ""]
    for c in cases:
        lines.append(f"### {c['dataset']} / {c['baseline']}")
        lines.append("")
        lines.append("| field | stored | recomputed | abs diff | match |")
        lines.append("|---|---|---|---|---|")
        for r in c["fields"]:
            sv = r["stored"]
            rv = r["recomputed"]
            diff = r["abs_diff"]
            sv_s = "n/a" if sv is None else f"{sv:.10g}"
            rv_s = "n/a" if rv is None else f"{rv:.10g}"
            if diff is None:
                diff_s = "n/a"
            elif diff == 0:
                diff_s = "exact"
            else:
                diff_s = f"{diff:.3e}"
            lines.append(f"| {r['field']} | {sv_s} | {rv_s} | {diff_s} | {r['match']} |")
        lines.append("")
    OUT_MD.write_text("\n".join(lines), encoding="utf-8")

    print(json.dumps({"run": run_dir.name, "cases": len(cases),
                      "all_pass": payload["all_pass"], "out": str(OUT_JSON)}, ensure_ascii=False))
    return 0 if payload["all_pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
