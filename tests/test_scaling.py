"""Preprocessing: causality of imputation, train-only standardisation, serialisation."""
from __future__ import annotations

import numpy as np
import pytest

from src.data.scaling import CausalImputer, Preprocessor, Standardizer


def test_forward_fill_uses_past_only():
    X = np.array([
        [1.0],
        [2.0],
        [3.0],
        [np.nan],
        [5.0],
    ])
    out = CausalImputer().fit(X).transform(X)
    assert out[3, 0] == pytest.approx(3.0)  # filled from the past, not from 5.0


def test_leading_nan_filled_with_train_median_not_future():
    X = np.array([
        [np.nan],
        [np.nan],
        [10.0],
        [20.0],
    ])
    # training median of [10, 20] is 15
    imp = CausalImputer().fit(X)
    out = imp.transform(np.array([[np.nan], [np.nan], [10.0], [20.0]]))
    assert out[0, 0] == pytest.approx(15.0)
    assert out[1, 0] == pytest.approx(15.0)


def test_fill_value_comes_from_fit_split_only():
    train = np.array([[0.0], [0.0], [np.nan]])
    other = np.full((3, 1), 1000.0)
    imp = CausalImputer().fit(train)
    out = imp.transform(other)
    assert np.isfinite(out).all()
    assert imp.fill_value[0] == pytest.approx(0.0)


def test_inf_raises():
    X = np.array([[1.0], [np.inf]])
    with pytest.raises(ValueError):
        CausalImputer().fit(X).transform(X)


def test_standardiser_train_only_statistics():
    train = np.array([[0.0], [2.0]])
    std = Standardizer().fit(train)
    assert std.mean[0] == pytest.approx(1.0)
    assert std.scale[0] == pytest.approx(1.0)
    # a far-away test value is scaled with the TRAIN statistics
    out = std.transform(np.array([[11.0]]))
    assert out[0, 0] == pytest.approx(10.0)


def test_constant_column_scale_floor():
    X = np.array([[5.0, 1.0], [5.0, 2.0], [5.0, 3.0]])
    std = Standardizer().fit(X)
    assert std.scale[0] == pytest.approx(1.0)
    assert std.constant_columns_ == [0]
    out = std.transform(X)
    assert np.allclose(out[:, 0], 0.0)


def test_preprocessor_roundtrip(tmp_path):
    rng = np.random.default_rng(0)
    X = rng.normal(size=(200, 3))
    X[10:12, 1] = np.nan
    pre = Preprocessor().fit(X)
    Y = pre.transform(X)
    path = tmp_path / "pre.json"
    pre.save(path)
    pre2 = Preprocessor.load(path)
    Y2 = pre2.transform(X)
    assert np.allclose(Y, Y2, equal_nan=False)


def test_preprocessor_outputs_float32(synthetic_features):
    pre = Preprocessor().fit(synthetic_features)
    out = pre.transform(synthetic_features)
    assert out.dtype == np.float32
    assert np.isfinite(out).all()
