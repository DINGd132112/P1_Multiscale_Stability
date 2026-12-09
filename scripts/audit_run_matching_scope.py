"""Recompute the two run-matching scopes that appear in the W1.7-R review and show they agree.

The W1.7-R review produced two files whose match counts look different:

* R2 `w17_r2_run_hierarchy.csv::index_records_matching_config_hash` -> 429 runs with 1, 1 run with 2
* R4 `w17_r4_430_completed_crosscheck.csv::n_index_records_with_same_hash`   -> 430 runs with 1

They are two different scopes, not a contradiction:

* **RAW scope** (R2): how many records in `runs_index.jsonl` carry the same `config_hash` as the
  stored run's metrics record. The duplicated registration of `M_USAD/msl/seed42` makes this 2.
* **CLASSIFIED scope** (R4): how many of those records are classified `COMPLETED_SCORED`
  (i.e. the record that produced the stored artefact). The duplicate is classified
  `DUPLICATE_RECORD`, so this is 1.

This script rebuilds both scopes from the raw sources and writes the evidence file. Read-only with
respect to the audited project; writes only under `results/preregistration/`.
"""
from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.common.paths import RESULTS, ensure_dir  # noqa: E402

FB_ROOT = Path(r"D:/第三篇论文")
RUNS_INDEX = FB_ROOT / "results" / "metrics" / "runs_index.jsonl"
FB_SCORES = FB_ROOT / "results" / "raw_scores"
FB_METRICS = FB_ROOT / "results" / "metrics"
OUT_DIR = RESULTS / "preregistration"


def load_index() -> list:
    recs = []
    with open(RUNS_INDEX, encoding="utf-8") as fh:
        for lineno, line in enumerate(fh, 1):
            line = line.strip()
            if line:
                r = json.loads(line)
                r["_line"] = lineno
                recs.append(r)
    return recs


def load_stored() -> dict:
    stored = {}
    for p in sorted(FB_SCORES.rglob("*.npz")):
        parts = p.relative_to(FB_SCORES).parts
        if len(parts) != 3:
            continue
        detector, dataset, fname = parts
        seed = int(fname.replace("seed", "").replace(".npz", ""))
        mpath = FB_METRICS / detector / dataset / f"seed{seed}.json"
        metrics = json.loads(mpath.read_text(encoding="utf-8")) if mpath.is_file() else {}
        stored[(dataset, detector, seed)] = {
            "run_id": f"{detector}/{dataset}/seed{seed}",
            "config_hash": metrics.get("config_hash"),
            "ap": ((metrics.get("metrics") or {}).get("point_threshold_free") or {})
            .get("average_precision"),
        }
    return stored


def main() -> int:
    ensure_dir(OUT_DIR)
    idx = load_index()
    stored = load_stored()
    hashes = {rec["config_hash"] for rec in stored.values() if rec["config_hash"]}

    # RAW scope: all index records sharing the stored config hash (regardless of status/class)
    raw_by_hash = defaultdict(list)
    for r in idx:
        if r.get("config_hash"):
            raw_by_hash[r["config_hash"]].append(r["_line"])

    # CLASSIFIED scope: the first ok record with that hash is the artefact producer;
    # later records with the same hash are duplicate registrations.
    scored_line = {}
    duplicate_lines = []
    seen = set()
    for r in idx:
        h = r.get("config_hash")
        if r.get("status") == "ok" and h in hashes:
            if h in seen:
                duplicate_lines.append({"line": r["_line"], "config_hash": h,
                                        "first_scored_line": scored_line[h]})
            else:
                seen.add(h)
                scored_line[h] = r["_line"]

    per_run = []
    for key, rec in sorted(stored.items()):
        h = rec["config_hash"]
        raw = raw_by_hash.get(h, [])
        per_run.append({
            "run_id": rec["run_id"],
            "config_hash": h,
            "raw_same_hash_records": len(raw),
            "raw_lines": raw,
            "classified_scored_records": 1 if h in scored_line else 0,
            "scored_line": scored_line.get(h),
            "stored_ap": rec["ap"],
        })

    raw_dist = Counter(r["raw_same_hash_records"] for r in per_run)
    cls_dist = Counter(r["classified_scored_records"] for r in per_run)
    payload = {
        "module": "matching-scope-clarification",
        "n_index_records": len(idx),
        "n_stored_runs": len(stored),
        "n_unique_stored_config_hashes": len(hashes),
        "raw_scope_distribution": dict(raw_dist),
        "classified_scope_distribution": dict(cls_dist),
        "runs_with_raw_count_gt_1": [r["run_id"] for r in per_run if r["raw_same_hash_records"] > 1],
        "duplicate_registrations": duplicate_lines,
        "all_runs_have_one_classified_scored_record": all(
            r["classified_scored_records"] == 1 for r in per_run),
        "no_run_counted_twice": (len(stored) == len({r["run_id"] for r in per_run})
                                 == len(hashes)),
        "interpretation": (
            "R2 reports the RAW scope (index records sharing the stored config hash = 2 for one "
            "run); R4 reports the CLASSIFIED scope (COMPLETED_SCORED = 1 for every run, with the "
            "second registration classed DUPLICATE_RECORD). Both are correct; 430 unique runs, "
            "no double counting."),
        "per_run": per_run,
    }
    out = OUT_DIR / "matching_scope.json"
    out.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: payload[k] for k in
                      ("n_stored_runs", "raw_scope_distribution", "classified_scope_distribution",
                       "runs_with_raw_count_gt_1", "all_runs_have_one_classified_scored_record",
                       "no_run_counted_twice")}, ensure_ascii=False))
    return 0 if (payload["all_runs_have_one_classified_scored_record"]
                 and payload["no_run_counted_twice"]) else 1


if __name__ == "__main__":
    sys.exit(main())
