"""Data-quality audit computations, tested on synthetic frames only."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src.data import quality


@pytest.fixture()
def frame():
    rng = np.random.default_rng(0)
    df = pd.DataFrame(rng.normal(size=(100, 4)), columns=["a", "b", "c", "d"])
    df.loc[0:2, "b"] = np.nan
    df["c"] = 7.0
    return df


def test_missing_and_inf_counts(frame):
    out = quality.missing_and_inf(frame, list(frame.columns))
    assert out["total_missing"] == 3
    assert out["n_columns_with_missing"] == 1
    assert out["columns_with_missing"] == ["b"]
    assert out["n_inf"] == 0


def test_inf_is_counted(frame):
    f2 = frame.copy()
    f2.loc[5, "a"] = np.inf
    out = quality.missing_and_inf(f2, list(f2.columns))
    assert out["n_inf"] == 1


def test_missing_run_pattern(frame):
    out = quality.missing_run_pattern(frame, list(frame.columns))
    assert out["status"] == "computed"
    assert out["n_runs"] == 1
    assert out["run_length"]["max"] == 3


def test_constant_columns_detected(frame):
    out = quality.constant_columns(frame.to_numpy(float), frame.to_numpy(float),
                                   list(frame.columns))
    assert out["n_constant_train"] == 1
    assert out["train"][0]["column"] == "c"


def test_duplicate_rows_and_overlap():
    train = pd.DataFrame({"a": [1, 2, 2], "b": [0.5, 0.6, 0.7]})
    test = pd.DataFrame({"a": [1, 9], "b": [0.5, 0.9]})
    d = quality.duplicate_rows(train)
    assert d["n_rows"] == 3
    ov = quality.row_overlap(train, test)
    assert ov["n_test_rows_identical_to_some_train_row"] == 1
    assert ov["overlap_rate"] == pytest.approx(0.5)


def test_row_overlap_with_column_subset():
    train = pd.DataFrame({"a": [1, 2], "const": [0, 0]})
    test = pd.DataFrame({"a": [1, 3], "const": [0, 0]})
    full = quality.row_overlap(train, test)
    sub = quality.row_overlap(train, test, columns=["a"])
    assert full["n_columns_compared"] == 2
    assert sub["n_columns_compared"] == 1


def test_label_report_events():
    labels = np.array([0, 0, 1, 1, 0, 1], dtype=np.int8)
    rep = quality.label_report(labels)
    assert rep["n_events"] == 2
    assert rep["n_positive"] == 3
    assert rep["first_positive_index"] == 2
    assert rep["starts_at_positive"] is False


def test_label_alignment_flag():
    labels = np.zeros(10, dtype=np.int8)
    assert quality.label_test_alignment(labels, 10)["lengths_match"] is True
    assert quality.label_test_alignment(labels, 11)["lengths_match"] is False


def test_extreme_values_use_train_scale():
    train = np.zeros((100, 2))
    train[:, 0] = np.arange(100)
    test = np.zeros((10, 2))
    test[0, 0] = 1000.0
    out = quality.extreme_values(train, test, ["x", "y"])
    assert out["n_values_beyond_test"] >= 1
    assert out["scale_definition"].startswith("IQR")


def test_timestamp_audit_is_not_evaluable():
    out = quality.timestamp_audit()
    assert out["status"] == "NOT_EVALUABLE"
    assert "duplicate timestamps" in out["checks_not_evaluable"]


def test_warmup_shift_detects_head_shift():
    rng = np.random.default_rng(0)
    rest = rng.normal(0, 1, size=(1000, 2))
    head = rng.normal(5, 1, size=(200, 2))
    out = quality.warmup_shift(np.vstack([head, rest]), 200, ["x", "y"])
    assert out["applied"] is True
    assert out["median_abs_mean_shift_sigma"] > 3.0


def test_stuck_sensor_report():
    train = np.zeros((50, 2))
    train[:, 0] = np.arange(50)
    out = quality.stuck_sensor_report(train, train, ["x", "y"])
    assert out["n_always_stuck_train"] == 1
