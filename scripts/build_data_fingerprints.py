"""Compute and record the data fingerprints and split boundaries for the Paper 1 prereg.

For each of the five datasets this writes:
* SHA-256 of the canonical arrays actually consumed by the baselines
  (`data/canonical/<ds>/{train,test,test_label}.npy`, read-only);
* the raw-file SHA-256 recorded in the full-baseline dataset manifest;
* the exact Fit / Calibration / Test row boundaries under the FB v1.1 90/10 protocol,
  using the same formula as `src/datasets/loader.py` (int(round(n_train * 0.9)));
* label counts and anomaly rates (audit only, never used for model selection).

The output (`results/preregistration/data_fingerprints.json`) is the fingerprint source of the
preregistration protocol.  This script never writes to the audited project.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.common.paths import RESULTS, ensure_dir  # noqa: E402

FB_ROOT = Path(r"D:/第三篇论文")
CANON = FB_ROOT / "data" / "canonical"
FB_MANIFEST = FB_ROOT / "manifests" / "dataset_manifest.json"
OUT = RESULTS / "preregistration" / "data_fingerprints.json"
DATASETS = ["msl", "smap", "psm", "swat", "wadi"]


def sha256_file(path: Path, chunk: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        while True:
            b = fh.read(chunk)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def sha256_array(arr: np.ndarray) -> str:
    a = np.ascontiguousarray(arr)
    h = hashlib.sha256()
    h.update(str(a.dtype).encode())
    h.update(str(a.shape).encode())
    h.update(a.tobytes())
    return h.hexdigest()


def main() -> int:
    ensure_dir(OUT.parent)
    manifest = json.loads(FB_MANIFEST.read_text(encoding="utf-8")) if FB_MANIFEST.is_file() else {}
    out = {"protocol": "FB_v1.1_90_10", "datasets": {}}
    for ds in DATASETS:
        d = CANON / ds
        rec = {"dataset": ds}
        arrays = {}
        for name in ("train", "test", "test_label"):
            p = d / f"{name}.npy"
            if not p.is_file():
                rec[f"{name}_missing"] = True
                continue
            arr = np.load(p, mmap_mode="r")
            arrays[name] = {"shape": list(arr.shape), "dtype": str(arr.dtype)}
            rec[f"{name}_file_sha256"] = sha256_file(p)
            rec[f"{name}_array_sha256"] = sha256_array(np.asarray(arr))
        rec["arrays"] = arrays
        train_rows = arrays.get("train", {}).get("shape", [None])[0]
        test_rows = arrays.get("test", {}).get("shape", [None])[0]
        if train_rows:
            n_fit = int(round(train_rows * 0.9))
            rec["split"] = {
                "official_train_rows": int(train_rows),
                "official_test_rows": int(test_rows),
                "fit": {"start": 0, "stop": n_fit, "rows": n_fit},
                "calibration": {"start": n_fit, "stop": int(train_rows),
                                "rows": int(train_rows) - n_fit},
                "test": {"start": 0, "stop": int(test_rows), "rows": int(test_rows)},
                "rule": "Fit = first int(round(0.9*T_train)) rows of the canonical official train; "
                        "Calibration = remaining rows; Test = official test",
                "calibration_fraction": round((int(train_rows) - n_fit) / int(train_rows), 6),
            }
        label = d / "test_label.npy"
        if label.is_file():
            y = np.asarray(np.load(label))
            rec["labels"] = {"n_steps": int(y.size), "n_positive": int(y.sum()),
                             "anomaly_rate": float(y.mean()) if y.size else None}
        man = (manifest.get("datasets") or {}).get(ds) if isinstance(manifest, dict) else None
        if man:
            rec["raw_sha256_from_manifest"] = man.get("files", {})
            rec["manifest_shapes"] = man.get("shapes")
            rec["manifest_version"] = man.get("version")
        out["datasets"][ds] = rec
    OUT.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({
        ds: {"fit": out["datasets"][ds]["split"]["fit"]["rows"],
             "calib": out["datasets"][ds]["split"]["calibration"]["rows"],
             "test": out["datasets"][ds]["split"]["test"]["rows"]}
        for ds in DATASETS if "split" in out["datasets"][ds]
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
