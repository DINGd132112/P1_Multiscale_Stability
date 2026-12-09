"""Build PREREG-06 result tables from training runs, H1 results and recompute evidence."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.common.runctx import atomic_write_json  # noqa: E402

RUNS = ROOT / "results/runs"
PREREG = ROOT / "results/prereg06"
GROUPS = ["A1", "A2", "A_cap", "B1", "B2", "C1", "C2", "D1", "D2", "D3", "D4", "D4p", "E",
          "B2_w32", "B2_w512", "H3_joint_32_512", "H4_joint_32_128_512"]


def main() -> int:
    rows = []
    for run in sorted(RUNS.glob("prereg06_*")):
        rj = run / "run.json"
        dj = run / "diagnostics.json"
        if not rj.is_file() or not dj.is_file():
            continue
        rec = json.loads(rj.read_text(encoding="utf-8"))
        diag = json.loads(dj.read_text(encoding="utf-8"))
        for g in GROUPS:
            if g not in diag:
                continue
            d = diag[g]
            rows.append({
                "dataset": rec["dataset"], "run_id": rec["run_id"], "group": g,
                "device": rec["device"], "window": rec.get("window"),
                "val_mean": d["val"].get("mean"), "val_q99": d["val"].get("q99"),
                "calib_mean": d["calib"].get("mean"),
                "ks_calib_val": d.get("ks_calib_vs_val"),
                "ess_calib": d.get("ess_calib"),
                "val_exceedance_alpha_0.01": (d.get("val_exceedance") or {}).get("alpha_0.01"),
                "calib_threshold_alpha_0.01": (d.get("calib_thresholds") or {}).get("alpha_0.01"),
                "finite_fraction_val": d["val"].get("finite_fraction"),
            })
    h1 = []
    for p in sorted((PREREG / "h1").glob("*/h1.json")):
        payload = json.loads(p.read_text(encoding="utf-8"))
        res = payload["result"]
        h1.append({"dataset": payload["dataset"], "seconds": payload["seconds"],
                   "status": res.get("status"), "empirical_p": res.get("empirical_p"),
                   "denominator": res.get("p_value_denominator"),
                   "effective": res.get("n_permutations_effective"),
                   "failed": res.get("n_permutations_failed"),
                   "observed_stability": (res.get("observed") or {}).get("mean_spearman"),
                   "null_mean": (res.get("null") or {}).get("mean"),
                   "null_q95": (res.get("null") or {}).get("q95"),
                   "block_len": res.get("block_len"),
                   "shift_min": res.get("shift_min"),
                   "shift_max": res.get("shift_max")})
    crosses = {}
    for run in sorted(RUNS.glob("prereg06_*")):
        dj = run / "diagnostics.json"
        if dj.is_file():
            diag = json.loads(dj.read_text(encoding="utf-8"))
            cross = diag.get("_cross_group_rank_corr_val") or {}
            rec = json.loads((run / "run.json").read_text(encoding="utf-8"))
            crosses[rec["dataset"]] = cross
    payload = {"phase": "PREREG-06", "groups": GROUPS, "rows": rows, "h1": h1,
               "cross_group_rank_corr_val": crosses}
    atomic_write_json(PREREG / "tables.json", payload)
    print(json.dumps({"n_rows": len(rows), "datasets": sorted({r['dataset'] for r in rows}),
                      "h1": h1}, ensure_ascii=False)[:2000])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
