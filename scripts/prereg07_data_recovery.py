"""PREREG-07 W1: restore and validate SMAP / WADI through the frozen P1 data pipeline.

Read-only on raw data; produces processed caches (same P1 pipeline as SWaT/PSM/MSL), raw and
processed SHA-256 fingerprints, and integrity diagnostics. Test labels are only read for
alignment/identity checks and are never used in training.
"""
from __future__ import annotations

import gc
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.common.paths import RESULTS, ensure_dir  # noqa: E402
from src.common.runctx import atomic_write_json  # noqa: E402
from src.data.dataset import _cached_sha256, prepare_dataset  # noqa: E402
from src.data.raw_io import assert_expected_shapes, load_raw  # noqa: E402
from src.data.specs import get_spec  # noqa: E402

OUT = RESULTS / "prereg07"
RAW_ROOT = Path(r"D:/第三篇论文/data/raw")
CANONICAL_ROOT = Path(r"D:/第三篇论文/data/canonical")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(4 * 1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_array(a: np.ndarray) -> str:
    a = np.ascontiguousarray(a)
    h = hashlib.sha256()
    h.update(str(a.dtype).encode())
    h.update(str(a.shape).encode())
    h.update(a.tobytes())
    return h.hexdigest()


def numeric_audit(X: np.ndarray) -> dict:
    X = np.asarray(X)
    finite = np.isfinite(X)
    n = X.shape[0]
    dup = int(n - np.unique(np.ascontiguousarray(X)).shape[0]) if n < 60000 else None
    return {
        "rows": int(n), "cols": int(X.shape[1]),
        "n_nan": int(np.isnan(X).sum()) if np.issubdtype(X.dtype, np.floating) else 0,
        "n_posinf": int(np.isposinf(X).sum()) if np.issubdtype(X.dtype, np.floating) else 0,
        "n_neginf": int(np.isneginf(X).sum()) if np.issubdtype(X.dtype, np.floating) else 0,
        "finite_fraction": float(finite.mean()),
        "constant_columns": [int(j) for j in range(X.shape[1]) if float(np.nanstd(X[:, j])) == 0.0],
        "duplicate_rows_sampled": dup,
        "absmax": float(np.nanmax(np.abs(X))),
    }


def compare_canonical(dataset: str, res: dict, labels) -> dict:
    meta_path = CANONICAL_ROOT / dataset / "meta.json"
    out = {"canonical_meta_exists": meta_path.is_file()}
    if not meta_path.is_file():
        return out
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    files = meta.get("files", {})
    label_file = CANONICAL_ROOT / dataset / "test_label.npy"
    label_match = None
    label_mismatches = None
    if label_file.is_file():
        canon = np.load(label_file).astype(np.int8).reshape(-1)
        label_mismatches = int(np.sum(canon != labels.astype(np.int8)))
        label_match = bool(label_mismatches == 0)
    canonical_label_hash = files.get("label_sha256")
    out.update({
        "canonical_version": meta.get("version"),
        "canonical_rows": meta.get("shapes", {}),
        "raw_hash_match": {
            "train": files.get("train_sha256") == res["raw_sha256"]["train"],
            "test": files.get("test_sha256") == res["raw_sha256"]["test"],
            "label": (canonical_label_hash == res["raw_sha256"].get("label"))
            if canonical_label_hash is not None else None,
        },
        "label_representation": ("embedded label column in the official test CSV; canonical "
                                 "label_sha256 is null, so elementwise comparison is used instead"),
        "label_values_match": label_match,
        "label_value_mismatches": label_mismatches,
        "label_stats": meta.get("labels", {}).get("values"),
    })
    return out


def run_dataset(name: str) -> dict:
    spec = get_spec(name)
    raw = load_raw(spec, validate_only=True) if False else load_raw(spec)
    meta = raw["meta"]
    checks = assert_expected_shapes(spec, meta)
    if not all(c["ok"] for c in checks):
        raise RuntimeError(f"{name}: identity checks failed: {checks}")
    train = raw["train"].to_numpy(dtype=np.float64)
    test = raw["test"].to_numpy(dtype=np.float64)
    labels = raw["labels"]
    if len(labels) != len(test):
        raise RuntimeError(f"{name}: label/test length mismatch")
    if not np.isin(labels, [0, 1]).all():
        raise RuntimeError(f"{name}: non-binary labels")

    res = {
        "dataset": name, "display_name": spec.display_name,
        "raw_dir": str(spec.raw_dir), "raw_files": {
            "train": str(spec.train_path), "test": str(spec.test_path),
            "label": str(spec.label_path)},
        "raw_sha256": {
            "train": sha256_file(spec.train_path), "test": sha256_file(spec.test_path),
            "label": sha256_file(spec.label_path) if spec.label_path.is_file() else None},
        "raw_identity": meta, "identity_checks": checks,
        "train_audit": numeric_audit(train), "test_audit": numeric_audit(test),
        "labels": {"n": int(len(labels)), "n_positive": int(labels.sum()),
                   "rate": float(labels.mean()), "sha256": sha256_array(labels.astype(np.int8))},
        "split_definition": {
            "fit_frac": 0.6, "val_frac": 0.2,
            "source": "src/data/splits.py::build_splits (same implementation as SWaT/PSM/MSL)",
        },
        "canonical_crosscheck": compare_canonical(name, {
            "raw_sha256": {"train": sha256_file(spec.train_path),
                           "test": sha256_file(spec.test_path),
                           "label": sha256_file(spec.label_path)}}, labels),
    }
    del train, test, raw
    gc.collect()

    bundle = prepare_dataset(name, verbose=False)
    res["prepared"] = {
        "cache_file": bundle.meta.get("cache_file"),
        "cache_hit": bundle.meta.get("cache_hit"),
        "fit_rows": int(len(bundle.X_fit)), "val_rows": int(len(bundle.X_val)),
        "calib_rows": int(len(bundle.X_calib)), "test_rows": int(len(bundle.X_test)),
        "n_features": int(bundle.d_in),
        "split": bundle.split.as_dict(),
        "n_test_positive": int(bundle.y_test.sum()),
        "test_label_rate": float(bundle.y_test.mean()),
    }
    proc = Path(r"D:/第三篇论文/P1_Multiscale_Stability/data/processed") / bundle.meta["cache_file"]
    res["processed_sha256"] = sha256_file(proc) if proc.is_file() else None
    res["processed_size_bytes"] = int(proc.stat().st_size) if proc.is_file() else None
    for k in ("X_fit", "X_val", "X_calib"):
        arr = getattr(bundle, k)
        res["prepared"][f"{k}_sha256"] = sha256_array(arr)
    return res


def main() -> int:
    ensure_dir(OUT)
    results = {}
    for name in ("smap", "wadi"):
        print(f"[{name}] validating raw data ...", flush=True)
        results[name] = run_dataset(name)
        print(f"[{name}] fit={results[name]['prepared']['fit_rows']} "
              f"val={results[name]['prepared']['val_rows']} "
              f"calib={results[name]['prepared']['calib_rows']} "
              f"test={results[name]['prepared']['test_rows']}", flush=True)
    atomic_write_json(OUT / "data_recovery.json", {"phase": "PREREG-07", "datasets": results})
    atomic_write_json(OUT / "data_fingerprints.json", {
        "phase": "PREREG-07",
        "scheme": "sha256(raw csv) + sha256(prepared arrays npz + per-split arrays)",
        "datasets": {k: {"raw_sha256": v["raw_sha256"],
                         "processed_sha256": v["processed_sha256"],
                         "processed_size_bytes": v["processed_size_bytes"],
                         "prepared_shapes": {s: v["prepared"][f"{s}_rows"]
                                             for s in ("fit", "val", "calib", "test")}}
                     for k, v in results.items()},
    })
    print(json.dumps({k: {"fit": v["prepared"]["fit_rows"],
                          "val": v["prepared"]["val_rows"],
                          "calib": v["prepared"]["calib_rows"],
                          "raw_hash_match": v["canonical_crosscheck"].get("raw_hash_match")}
                      for k, v in results.items()}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
