"""Tests for the W1.7-E rolling-hash entropy primitives."""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "w17_e", ROOT / "scripts" / "w17_e_msl_entropy.py")
w17e = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(w17e)


def test_row_hashes_equal_for_equal_rows():
    x = np.array([[1.0, 2.0], [1.0, 2.0], [3.0, 4.0]], dtype=np.float32)
    h = w17e.row_hashes(x)
    assert h[0] == h[1]
    assert h[0] != h[2]


def test_duplicate_row_fraction():
    x = np.array([[1.0, 2.0], [1.0, 2.0], [3.0, 4.0], [3.0, 4.0]], dtype=np.float32)
    assert w17e.duplicate_rows_fraction(x) == pytest.approx(0.5)


def test_window_hashes_detect_repeated_windows():
    # rows: a b a b a -> windows of 2: ab, ba, ab, ba  => 2 unique of 4
    a = np.array([1.0, 2.0], dtype=np.float32)
    b = np.array([3.0, 4.0], dtype=np.float32)
    x = np.stack([a, b, a, b, a])
    h = w17e.row_hashes(x)
    wh = w17e.window_hashes(h, 2)
    assert wh.size == 4
    assert len(np.unique(wh)) == 2


def test_window_hashes_position_sensitive():
    # different orderings must not collide
    a = np.array([1.0, 2.0], dtype=np.float32)
    b = np.array([3.0, 4.0], dtype=np.float32)
    x1 = np.stack([a, b])
    x2 = np.stack([b, a])
    h1 = w17e.row_hashes(x1)
    h2 = w17e.row_hashes(x2)
    assert w17e.window_hashes(h1, 2)[0] != w17e.window_hashes(h2, 2)[0]


def test_window_hashes_identical_prefixes_identical_hashes():
    rng = np.random.default_rng(0)
    x = rng.normal(size=(50, 3)).astype(np.float32)
    h = w17e.row_hashes(x)
    a = w17e.window_hashes(h, 5)
    b = w17e.window_hashes(h, 5)
    assert np.array_equal(a, b)


def test_unique_window_fraction_all_distinct():
    rng = np.random.default_rng(1)
    x = rng.normal(size=(100, 4)).astype(np.float32)
    out = w17e.unique_windows(x, 5)
    assert out["unique_fraction"] == pytest.approx(1.0)


def test_unique_window_fraction_all_same():
    x = np.tile(np.array([[1.0, 2.0]], dtype=np.float32), (30, 1))
    out = w17e.unique_windows(x, 5)
    assert out["n_unique"] == 1
    assert out["unique_fraction"] == pytest.approx(1.0 / 26.0)
