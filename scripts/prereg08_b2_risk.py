"""PREREG-08 / W4.1: re-audit the B2 negative-control correlation risk on 90/10 runs.

Training-stage diagnostic only: Spearman rank correlation between the B2 score series and the
D2 (wrong reference), D3 (time-misaligned), D4' (fixed-margin break) and E (random graph)
control score series, computed directly from the stored Calibration scores.  These numbers are
descriptive training-stage evidence; they are **not** H2 evidence and cannot substitute for
the frozen H2-D/H2-E Test comparisons.

Output: ``results/prereg08/b2_diagnostic_summary.json``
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

P8 = RESULTS / "prereg08"
RUNS = RESULTS / "runs"
DATASETS = ["swat", "psm", "msl", "smap", "wadi"]
CONTROLS = {"D2": "wrong_reference", "D3": "time_misaligned", "D4p": "fixed_margin_break",
            "E": "random_graph"}


def rank_corr(a: np.ndarray, b: np.ndarray, max_n: int = 200_000):
    a = np.asarray(a, dtype=np.float64)
    b = np.asarray(b, dtype=np.float64)
    fin = np.isfinite(a) & np.isfinite(b)
    if fin.sum() < 10:
        return None, 0
    idx = np.where(fin)[0]
    if idx.size > max_n:
        idx = idx[np.linspace(0, idx.size - 1, max_n).astype(int)]
    from scipy.stats import spearmanr
    return float(spearmanr(a[idx], b[idx]).statistic), int(idx.size)


def latest(dataset: str):
    for run_dir in sorted(RUNS.glob(f"prereg08_{dataset}_w128__*"), reverse=True):
        if (run_dir / "scores.npz").is_file():
            return run_dir
    return None


def main() -> int:
    summary = {"phase": "PREREG-08", "work_package": "W4.1",
               "generated_utc": _dt.datetime.now(_dt.timezone.utc).isoformat(),
               "test_accessed": False, "scope": "Calibration scores of the PREREG-08 90/10 "
                                                  "runs (normal only); descriptive only",
               "note": "rank correlations are training-stage diagnostics, NOT H2 evidence; "
                       "H2-D/H2-E are decided only by the frozen Test comparisons",
               "datasets": {}}
    for ds in DATASETS:
        run_dir = latest(ds)
        if run_dir is None:
            summary["datasets"][ds] = {"status": "NOT_AVAILABLE"}
            continue
        with np.load(run_dir / "scores.npz") as z:
            b2 = np.asarray(z["B2__calib"], dtype=np.float64)
            row = {"status": "OK", "run_id": run_dir.name, "n_calib": int(b2.size),
                   "correlations": {}}
            for group, label in CONTROLS.items():
                key = f"{group}__calib"
                if key not in z:
                    row["correlations"][group] = {"status": "MISSING"}
                    continue
                rho, n = rank_corr(b2, z[key])
                row["correlations"][group] = {"label": label, "spearman": rho,
                                              "n_compared": n}
            rho_e = (row["correlations"].get("E") or {}).get("spearman")
            rho_d2 = (row["correlations"].get("D2") or {}).get("spearman")
            rho_d3 = (row["correlations"].get("D3") or {}).get("spearman")
            rho_d4p = (row["correlations"].get("D4p") or {}).get("spearman")
            flags = {
                "high_corr_with_wrong_reference": bool(rho_d2 is not None and rho_d2 >= 0.8),
                "high_corr_with_time_misaligned": bool(rho_d3 is not None and rho_d3 >= 0.8),
                "high_corr_with_random_graph": bool(rho_e is not None and rho_e >= 0.8),
                "near_zero_with_fixed_margin": bool(rho_d4p is not None
                                                    and abs(rho_d4p) <= 0.2),
                "reversed_sign_vs_wrong_reference": bool(rho_d2 is not None and rho_d2 < 0),
            }
            row["risk_flags"] = flags
            row["risk_level"] = ("HIGH" if flags["high_corr_with_wrong_reference"]
                                 or flags["high_corr_with_time_misaligned"]
                                 else "LOW_OR_MIXED")
            summary["datasets"][ds] = row
            print(ds.upper(), {k: (round(v["spearman"], 4) if v.get("spearman") is not None
                                   else None) for k, v in row["correlations"].items()},
                  row["risk_level"])
    P8.mkdir(parents=True, exist_ok=True)
    (P8 / "b2_diagnostic_summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({"output": "results/prereg08/b2_diagnostic_summary.json"}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
