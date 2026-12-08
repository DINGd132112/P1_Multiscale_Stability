"""Prepared dataset bundle: raw -> warm-up trim -> frozen splits -> causal preprocess.

The bundle is the ONLY object baselines receive.  It guarantees:
* raw files were opened read-only;
* every transform parameter was fitted on the Fit block;
* each baseline's role (fit / val / calib / test) is explicit.

Prepared arrays are cached under ``data/processed/`` keyed by the SHA-256 of the raw files
plus the preprocessing configuration, so a protocol change cannot silently reuse stale data.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Optional

import numpy as np

from ..common.hashing import sha256_json
from ..common.paths import MANIFESTS, PROCESSED, ensure_dir
from .raw_io import assert_expected_shapes, load_raw
from .scaling import Preprocessor
from .specs import DatasetSpec, get_spec
from .splits import SplitIndices, assert_disjoint_and_ordered, build_splits

CACHE_VERSION = "p1-w1-v1"
_HASH_CACHE = MANIFESTS / "raw_file_hashes.json"


def _cached_sha256(path: Path) -> str:
    """SHA-256 with a size+mtime keyed cache (raw files are large and never change)."""
    from ..common.hashing import sha256_file

    path = Path(path).resolve()
    stat = path.stat()
    key = f"{path.as_posix()}|{stat.st_size}|{int(stat.st_mtime)}"
    cache = {}
    if _HASH_CACHE.is_file():
        try:
            cache = json.loads(_HASH_CACHE.read_text(encoding="utf-8"))
        except Exception:
            cache = {}
    if key in cache:
        return cache[key]
    digest = sha256_file(path)
    cache[key] = digest
    ensure_dir(_HASH_CACHE.parent)
    _HASH_CACHE.write_text(json.dumps(cache, indent=2), encoding="utf-8")
    return digest


@dataclass
class DatasetBundle:
    name: str
    display_name: str
    columns: list
    X_fit: np.ndarray
    X_val: np.ndarray
    X_calib: np.ndarray
    X_test: np.ndarray
    y_test: np.ndarray
    split: SplitIndices
    preprocessor: Preprocessor
    meta: Dict[str, object] = field(default_factory=dict)

    @property
    def d_in(self) -> int:
        return int(self.X_fit.shape[1])

    def summary(self) -> Dict[str, object]:
        return {
            "dataset": self.name,
            "display_name": self.display_name,
            "n_features": self.d_in,
            "n_fit": int(len(self.X_fit)),
            "n_val": int(len(self.X_val)),
            "n_calib": int(len(self.X_calib)),
            "n_test": int(len(self.X_test)),
            "n_test_positive": int(self.y_test.sum()),
            "split": self.split.as_dict(),
            **self.meta,
        }


def _cache_key(spec: DatasetSpec, hashes: Dict[str, str], cfg: Dict[str, object]) -> str:
    payload = {
        "cache_version": CACHE_VERSION,
        "dataset": spec.name,
        "raw": hashes,
        "warmup_drop": spec.warmup_drop_rows,
        "fit_frac": cfg.get("fit_frac", 0.6),
        "val_frac": cfg.get("val_frac", 0.2),
    }
    return sha256_json(payload)[:16]


def prepare_dataset(
    name: str,
    split_config: Optional[Dict[str, object]] = None,
    use_cache: bool = True,
    verbose: bool = True,
) -> DatasetBundle:
    spec = get_spec(name)
    cfg = {
        "fit_frac": 0.6,
        "val_frac": 0.2,
    }
    if split_config:
        cfg.update({k: split_config[k] for k in ("fit_frac", "val_frac") if k in split_config})

    hashes = {
        "train_sha256": _cached_sha256(spec.train_path),
        "test_sha256": _cached_sha256(spec.test_path),
        "label_sha256": _cached_sha256(spec.label_path),
    }
    key = _cache_key(spec, hashes, cfg)
    cache_npz = PROCESSED / f"{spec.name}_{key}.npz"
    cache_meta = PROCESSED / f"{spec.name}_{key}.meta.json"

    if use_cache and cache_npz.is_file() and cache_meta.is_file():
        meta = json.loads(cache_meta.read_text(encoding="utf-8"))
        z = np.load(cache_npz)
        split = build_splits(
            meta["raw"]["train_rows_raw"], meta["raw"]["test_rows"],
            warmup_drop=meta["raw"]["warmup_drop_rows"],
            fit_frac=cfg["fit_frac"], val_frac=cfg["val_frac"],
        )
        pre = Preprocessor.from_dict(meta["preprocessor"])
        if verbose:
            print(f"[{spec.display_name}] loaded cached prepared arrays ({cache_npz.name})")
        return DatasetBundle(
            name=spec.name, display_name=spec.display_name, columns=meta["columns"],
            X_fit=z["X_fit"], X_val=z["X_val"], X_calib=z["X_calib"], X_test=z["X_test"],
            y_test=z["y_test"], split=split, preprocessor=pre,
            meta={"cache_hit": True, "cache_file": cache_npz.name, "raw": meta["raw"],
                  "raw_sha256": hashes, "cache_key": key},
        )

    raw = load_raw(spec)
    meta = raw["meta"]
    checks = assert_expected_shapes(spec, meta)
    train_df, test_df, labels = raw["train"], raw["test"], raw["labels"]

    X_train_all = train_df.to_numpy(dtype=np.float64, copy=False)
    X_test = test_df.to_numpy(dtype=np.float64, copy=False)
    n_train_raw = int(X_train_all.shape[0])
    final_meta = {
        **meta,
        "raw": {
            "train_rows_raw": n_train_raw,
            "test_rows": int(X_test.shape[0]),
            "warmup_drop_rows": int(spec.warmup_drop_rows),
        },
        "identity_checks": checks,
        "identity_checks_passed": all(c["ok"] for c in checks),
        "columns": list(train_df.columns),
        "raw_sha256": hashes,
        "cache_key": key,
        "timestamps_present": False,
        "documented_sampling_seconds": spec.documented_sampling_seconds,
        "provenance": spec.provenance,
    }
    if not final_meta["identity_checks_passed"]:
        raise RuntimeError(f"{spec.display_name}: raw identity checks failed: {checks}")

    split = build_splits(
        n_train_raw, int(X_test.shape[0]),
        warmup_drop=spec.warmup_drop_rows,
        fit_frac=cfg["fit_frac"], val_frac=cfg["val_frac"],
    )
    assert_disjoint_and_ordered(split)

    idx = split.slices()
    X_fit_raw = X_train_all[idx["fit"]]
    X_val_raw = X_train_all[idx["val"]]
    X_calib_raw = X_train_all[idx["calib"]]

    pre = Preprocessor().fit(X_fit_raw)
    X_fit = pre.transform(X_fit_raw)
    X_val = pre.transform(X_val_raw)
    X_calib = pre.transform(X_calib_raw)
    X_test_p = pre.transform(X_test)
    y_test = np.asarray(labels)

    if verbose:
        print(
            f"[{spec.display_name}] prepared: fit={X_fit.shape} val={X_val.shape} "
            f"calib={X_calib.shape} test={X_test_p.shape} pos={int(y_test.sum())}"
        )

    ensure_dir(PROCESSED)
    np.savez_compressed(
        cache_npz, X_fit=X_fit, X_val=X_val, X_calib=X_calib, X_test=X_test_p, y_test=y_test
    )
    cache_meta.write_text(
        json.dumps(
            {
                "columns": final_meta["columns"],
                "raw": final_meta["raw"],
                "preprocessor": pre.to_dict(),
                "split": split.as_dict(),
                "identity_checks": checks,
                "raw_sha256": hashes,
                "cache_version": CACHE_VERSION,
                "fit_frac": cfg["fit_frac"],
                "val_frac": cfg["val_frac"],
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    return DatasetBundle(
        name=spec.name, display_name=spec.display_name, columns=final_meta["columns"],
        X_fit=X_fit, X_val=X_val, X_calib=X_calib, X_test=X_test_p, y_test=y_test,
        split=split, preprocessor=pre,
        meta={"cache_hit": False, "cache_file": cache_npz.name, "raw": final_meta["raw"],
              "raw_sha256": hashes, "cache_key": key,
              "identity_checks": checks,
              "identity_checks_passed": True},
    )
