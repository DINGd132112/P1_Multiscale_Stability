"""Read-only raw CSV IO with strict identity and alignment assertions.

Rules enforced here
-------------------
* raw files are only ever opened for reading;
* column names are normalised (strip whitespace and a UTF-8 BOM);
* the label vector length must equal the test row count;
* binaries are asserted to be 0/1.
"""
from __future__ import annotations

from typing import Dict, Tuple

import numpy as np
import pandas as pd

from .specs import DatasetSpec


class DataIntegrityError(RuntimeError):
    pass


def _clean_columns(columns) -> list:
    out = []
    for c in columns:
        c = str(c).replace("\ufeff", "").strip()
        out.append(c)
    return out


def read_features(path, spec: DatasetSpec, nrows=None) -> pd.DataFrame:
    df = pd.read_csv(path, nrows=nrows)
    df.columns = _clean_columns(df.columns)
    if len(set(df.columns)) != len(df.columns):
        counts = pd.Series(df.columns).value_counts()
        dup = counts[counts > 1].index.tolist()
        raise DataIntegrityError(f"{path}: duplicate column names after cleaning: {dup}")
    if not spec.matches_columns(list(df.columns)):
        raise DataIntegrityError(
            f"{path}: column structure does not match dataset {spec.display_name}: "
            f"n_cols={len(df.columns)} (expected {spec.expected_n_features})"
        )
    return df


def read_binary_labels(path) -> np.ndarray:
    df = pd.read_csv(path)
    df.columns = _clean_columns(df.columns)
    if len(df.columns) != 1:
        raise DataIntegrityError(f"{path}: expected exactly one label column, got {list(df.columns)}")
    col = df.columns[0]
    y = df[col].to_numpy()
    if not np.isin(y, [0, 1]).all():
        raise DataIntegrityError(f"{path}: labels are not binary, values={np.unique(y)[:10]}")
    return y.astype(np.int8)


def load_raw(spec: DatasetSpec, validate_only: bool = False) -> Dict[str, object]:
    """Load features + labels and run the structural integrity assertions.

    Returns a dict with ``train`` / ``test`` frames, ``labels`` array and metadata.
    """
    for p in (spec.train_path, spec.test_path, spec.label_path):
        if not p.is_file():
            raise FileNotFoundError(f"missing raw file for {spec.display_name}: {p}")

    train = read_features(spec.train_path, spec)
    test = read_features(spec.test_path, spec)
    labels = read_binary_labels(spec.label_path)

    if len(labels) != len(test):
        raise DataIntegrityError(
            f"{spec.display_name}: label length {len(labels)} != test rows {len(test)}"
        )
    if list(train.columns) != list(test.columns):
        raise DataIntegrityError(f"{spec.display_name}: train/test column names/order differ")

    meta = {
        "dataset": spec.name,
        "n_features": int(train.shape[1]),
        "train_rows_raw": int(len(train)),
        "test_rows": int(len(test)),
        "n_positive": int(labels.sum()),
        "warmup_drop_rows": int(spec.warmup_drop_rows),
        "columns": list(train.columns),
        "column_names_identical_train_test": True,
        "column_names_need_stripping": True,
        "timestamps_present": False,
    }
    if validate_only:
        return {"meta": meta}
    return {"train": train, "test": test, "labels": labels, "meta": meta}


def assert_expected_shapes(spec: DatasetSpec, meta: Dict[str, object]) -> list:
    """Return a list of identity assertions (name, ok, detail) rather than raising."""
    checks = []
    for split, expected in spec.expected_rows.items():
        actual = meta.get(f"{split}_rows_raw") if split == "train" else meta.get("test_rows")
        checks.append(
            {
                "check": f"{split}_rows == {expected}",
                "ok": int(actual) == int(expected),
                "actual": int(actual),
                "expected": int(expected),
            }
        )
    checks.append(
        {
            "check": f"n_features == {spec.expected_n_features}",
            "ok": int(meta["n_features"]) == spec.expected_n_features,
            "actual": int(meta["n_features"]),
            "expected": spec.expected_n_features,
        }
    )
    return checks
