"""PREREG-07 W3: five-dataset comparison tables and B2 diagnostic summary."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.common.paths import RESULTS, ensure_dir  # noqa: E402
from src.common.runctx import atomic_write_json  # noqa: E402

OUT = RESULTS / "prereg07"
RUNS = RESULTS / "runs"
DATASETS = ["swat", "psm", "msl", "smap", "wadi"]
SCORERS = ["A2", "B1", "B2", "B2_w32", "B2_w512", "D1", "D2", "D3", "D4", "D4p", "E"]


def main() -> int:
    ensure_dir(OUT)
    records = {}
    for run in sorted(RUNS.glob("prereg06_*")):
        rj, dj = run / "run.json", run / "diagnostics.json"
        if not rj.is_file() or not dj.is_file():
            continue
        rec = json.loads(rj.read_text(encoding="utf-8"))
        records[rec["dataset"]] = {"record": rec,
                                   "diag": json.loads(dj.read_text(encoding="utf-8"))}

    rows = []
    b2 = {}
    for ds in DATASETS:
        if ds not in records:
            continue
        rec, diag = records[ds]["record"], records[ds]["diag"]
        row = {"dataset": ds, "run_id": rec["run_id"], "device": rec["device"],
               "gpu_model": rec["gpu_model"], "train": rec["train_samples"],
               "val": rec["val_samples"], "calib": rec["calib_samples"],
               "test_accessed": rec["test_accessed"],
               "protocol_hash": rec["protocol_hash"], "git_commit": rec["git_commit"]}
        for g in SCORERS:
            d = diag.get(g, {})
            row[f"{g}_val_mean"] = (d.get("val") or {}).get("mean")
            row[f"{g}_ks"] = d.get("ks_calib_vs_val")
            row[f"{g}_ess"] = d.get("ess_calib")
            row[f"{g}_exceed_0.01"] = (d.get("val_exceedance") or {}).get("alpha_0.01")
        cross = diag.get("_cross_group_rank_corr_val") or {}
        for other in ("A2", "B1", "D1", "D2", "D3", "D4", "D4p", "E"):
            row[f"B2_vs_{other}"] = cross.get(f"B2_vs_{other}", cross.get(f"{other}_vs_B2"))
        rows.append(row)
        b2[ds] = {
            "run_id": rec["run_id"],
            "b2_val_mean": row["B2_val_mean"], "b2_ks": row["B2_ks"],
            "b2_span_means": {w: row.get(f"B2_w{w}_val_mean") for w in (32, 128, 512)},
            "rank_corr_with_B2": {o: row.get(f"B2_vs_{o}")
                                  for o in ("A2", "B1", "D1", "D2", "D3", "D4", "D4p", "E")},
            "ks_d1": row.get("D1_ks"), "ks_d4p": row.get("D4p_ks"), "ks_e": row.get("E_ks"),
            "b2_exceedance_alpha_0.01": row.get("B2_exceed_0.01"),
        }

    h1 = []
    for p in sorted((RESULTS / "prereg06/h1").glob("*/h1.json")):
        payload = json.loads(p.read_text(encoding="utf-8"))
        res = payload["result"]
        h1.append({"dataset": payload["dataset"], "status": res.get("status"),
                   "p": res.get("empirical_p"), "denominator": res.get("p_value_denominator"),
                   "effective": res.get("n_permutations_effective"),
                   "failed": res.get("n_permutations_failed"),
                   "observed": (res.get("observed") or {}).get("mean_spearman"),
                   "null_q95": (res.get("null") or {}).get("q95"),
                   "block_len": res.get("block_len"), "seconds": payload["seconds"]})

    # CSV (one row per dataset)
    if rows:
        cols = list(rows[0].keys())
        lines = [",".join(cols)]
        for r in rows:
            vals = []
            for c in cols:
                v = r.get(c)
                if isinstance(v, float):
                    vals.append(f"{v:.6g}")
                else:
                    vals.append(str(v))
            lines.append(",".join(vals))
        (OUT / "five_dataset_comparison.csv").write_text("\n".join(lines) + "\n",
                                                         encoding="utf-8")

    atomic_write_json(OUT / "training_summary.json", {
        "phase": "PREREG-07",
        "n_datasets_trained": len(rows),
        "datasets": [r["dataset"] for r in rows],
        "devices": sorted({r["device"] for r in rows}),
        "all_test_accessed_false": all(r["test_accessed"] is False for r in rows),
        "runs": rows,
        "h1": h1,
        "h1_all_complete": len(h1) >= 5 and all(x["status"] == "OK" for x in h1),
    })
    atomic_write_json(OUT / "b2_diagnostic_summary.json", {
        "phase": "PREREG-07",
        "question": ("Does B2 track the correct reference structure or mainly window covariance "
                     "magnitude? Evidence from D2/D3/D4'/E controls on Fit/Val/Calib only."),
        "datasets": b2,
        "protocol_unchanged": True,
        "no_test_access": True,
    })
    print(json.dumps({"rows": len(rows), "datasets": list(b2), "h1": len(h1),
                      "h1_all_complete": len(h1) >= 5}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
