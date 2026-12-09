"""PREREG-08: build the five processed caches on the frozen protocol 90/10 split.

Reads raw data read-only, builds Fit (90%) / Calibration (10%) / official Test arrays and
records the split id, row counts, array shapes, cache keys and SHA-256 into
``results/prereg08/cache_build.json``.  The historical 60/20/20 caches stay untouched
(different cache keys because the split definition is part of the key).

This script never reads a Test label for analysis; the Test array is transformed with the
Fit-fitted preprocessor exactly as before and only the row count is recorded here.
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import json
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.common.paths import PROCESSED  # noqa: E402
from src.data.dataset import CACHE_VERSION, prepare_dataset  # noqa: E402
from src.protocol import get, load_protocol  # noqa: E402

P8 = ROOT / "results" / "prereg08"
DATASETS = ["swat", "psm", "msl", "smap", "wadi"]
TARGET = {"swat": (426060, 47340), "psm": (119233, 13248), "msl": (52485, 5832),
          "smap": (121665, 13518), "wadi": (706114, 78457)}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(8 * 1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_json(obj) -> str:
    blob = json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


def main() -> int:
    doc = load_protocol(verify=True)
    out = {"phase": "PREREG-08", "work_package": "W1-caches",
           "generated_utc": _dt.datetime.now(_dt.timezone.utc).isoformat(),
           "protocol_version": get(doc, "protocol.protocol_version"),
           "protocol_hash": get(doc, "protocol.protocol_hash"),
           "cache_version": CACHE_VERSION, "datasets": {}, "test_accessed": False}
    stopped = []
    for ds in DATASETS:
        t0 = time.time()
        bundle = prepare_dataset(ds, verbose=True)
        n_fit = int(len(bundle.X_fit))
        n_cal = int(len(bundle.X_calib))
        n_val = int(len(bundle.X_val))
        target = TARGET[ds]
        ok = (n_fit, n_cal) == target and n_val == 0
        cache_file = str(bundle.meta.get("cache_file"))
        cache_path = PROCESSED / cache_file
        entry = {
            "split_id": bundle.split.split_id,
            "raw_train_rows": int(bundle.split.n_train_effective + bundle.split.warmup_drop),
            "warmup_drop_rows": int(bundle.split.warmup_drop),
            "n_train_effective": int(bundle.split.n_train_effective),
            "fit_rows": n_fit, "calibration_rows": n_cal, "val_rows": n_val,
            "test_rows": int(bundle.split.n_test),
            "target_fit_rows": target[0], "target_calibration_rows": target[1],
            "target_check": "PASS" if ok else "MISMATCH_STOP",
            "shapes": {"X_fit": list(bundle.X_fit.shape),
                       "X_calib": list(bundle.X_calib.shape),
                       "X_val": list(bundle.X_val.shape),
                       "X_test": list(bundle.X_test.shape)},
            "cache_hit": bool(bundle.meta.get("cache_hit")),
            "cache_file": cache_file,
            "cache_key": bundle.meta.get("cache_key"),
            "cache_sha256": sha256_file(cache_path) if cache_path.is_file() else None,
            "cache_size_bytes": cache_path.stat().st_size if cache_path.is_file() else None,
            "preprocess_config_sha256": sha256_json(meta_pre := json.loads(
                (PROCESSED / cache_file.replace(".npz", ".meta.json"))
                .read_text(encoding="utf-8"))["preprocessor"]),
            "raw_sha256": bundle.meta.get("raw_sha256"),
            "seconds": round(time.time() - t0, 3),
        }
        out["datasets"][ds] = entry
        if not ok:
            stopped.append(ds)
            print(f"[{ds}] TARGET MISMATCH: got fit={n_fit} calib={n_cal} val={n_val} "
                  f"target={target}; STOP")
        else:
            print(f"[{ds}] OK fit={n_fit} calib={n_cal} test={bundle.split.n_test} "
                  f"cache={cache_file} ({entry['seconds']}s)")
    out["all_targets_ok"] = not stopped
    out["stopped_datasets"] = stopped
    P8.mkdir(parents=True, exist_ok=True)
    path = P8 / "cache_build.json"
    path.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({"all_targets_ok": out["all_targets_ok"],
                      "stopped": stopped, "output": str(path)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
