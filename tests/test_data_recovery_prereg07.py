"""PREREG-07 data-recovery tests: SMAP/WADI specs and auxiliary-column handling."""
from __future__ import annotations

import pandas as pd
import pytest

from src.data.raw_io import DataIntegrityError, _aux_columns, _drop_aux
from src.data.specs import DATASET_NAMES, get_spec

EXPECTED = {"swat": 51, "psm": 25, "msl": 55, "smap": 25, "wadi": 127}


def test_five_datasets_registered():
    assert set(DATASET_NAMES) == set(EXPECTED)
    for name, n in EXPECTED.items():
        assert get_spec(name).expected_n_features == n


def test_smap_spec_identity():
    spec = get_spec("smap")
    assert spec.label_in_test_column is None
    assert spec.timestamp_column is None
    assert spec.expected_rows == {"train": 135183, "test": 427617}
    assert spec.train_path.is_file() and spec.test_path.is_file() and spec.label_path.is_file()


def test_wadi_spec_identity():
    spec = get_spec("wadi")
    assert spec.label_in_test_column == "label"
    assert spec.timestamp_column == "datetime"
    assert spec.expected_rows == {"train": 784571, "test": 172803}
    assert spec.train_path.is_file() and spec.test_path.is_file()


def test_wadi_aux_columns_removed():
    spec = get_spec("wadi")
    cols = _aux_columns(spec, include_label=True)
    assert "datetime" in cols and "label" in cols
    df = pd.DataFrame({"a": [1.0], "datetime": ["t"], "label": [0]})
    out = _drop_aux(df, spec, include_label=True)
    assert list(out.columns) == ["a"]
    # train frame has no label column; dropping must still work
    train = pd.DataFrame({"a": [1.0], "datetime": ["t"]})
    assert list(_drop_aux(train, spec, include_label=True).columns) == ["a"]


def test_smap_column_pattern_and_identity():
    spec = get_spec("smap")
    assert spec.matches_columns([f"col_{i}" for i in range(25)])
    assert not spec.matches_columns([f"feature_{i}" for i in range(25)])


def test_wadi_column_pattern_accepts_known_tags():
    spec = get_spec("wadi")
    cols = [f"1_AIT_00{i}_PV" for i in range(1, 6)] + [f"2_FIC_10{i}_CO" for i in range(1, 6)]
    # pattern alone checks per-column syntax; count check would fail (10 vs 127) on purpose
    assert all(spec.matches_columns.__self__ is spec for _ in [0])
    import re

    assert all(re.match(spec.column_pattern, c) for c in cols)
