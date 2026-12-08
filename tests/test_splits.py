"""Split construction: strict time ordering, disjointness and documented sizes."""
from __future__ import annotations

import pytest

from src.data.splits import SplitError, assert_disjoint_and_ordered, build_splits


def test_default_split_sizes():
    s = build_splits(n_train_raw=100_000, n_test=50_000, warmup_drop=0,
                     fit_frac=0.6, val_frac=0.2)
    assert s.n_train_effective == 100_000
    assert s.fit == (0, 60_000)
    assert s.val == (60_000, 80_000)
    assert s.calib == (80_000, 100_000)
    assert s.n_test == 50_000


def test_warmup_is_removed_from_the_head_only():
    s = build_splits(n_train_raw=495_000, n_test=449_919, warmup_drop=21_600,
                     fit_frac=0.6, val_frac=0.2)
    assert s.n_train_effective == 473_400
    assert s.fit[0] == 0
    assert s.calib[1] == 473_400
    # total covered equals effective train rows
    assert sum(r[1] - r[0] for r in (s.fit, s.val, s.calib)) == s.n_train_effective


def test_disjoint_and_ordered():
    s = build_splits(1000, 100, fit_frac=0.5, val_frac=0.25)
    assert_disjoint_and_ordered(s)
    ranges = [s.fit, s.val, s.calib]
    for i in range(len(ranges)):
        for j in range(i + 1, len(ranges)):
            assert ranges[i][1] <= ranges[j][0]


def test_slices_match_ranges():
    s = build_splits(1000, 100)
    sl = s.slices()
    assert sl["fit"] == slice(s.fit[0], s.fit[1])
    assert sl["calib"] == slice(s.calib[0], s.calib[1])


def test_invalid_fractions_raise():
    with pytest.raises(SplitError):
        build_splits(1000, 100, fit_frac=0.9, val_frac=0.2)
    with pytest.raises(SplitError):
        build_splits(1000, 100, fit_frac=0.0, val_frac=0.2)


def test_too_small_raises():
    with pytest.raises(SplitError):
        build_splits(100, 10, min_rows=200)


def test_invalid_warmup_raises():
    with pytest.raises(SplitError):
        build_splits(1000, 100, warmup_drop=1000)


def test_as_dict_contains_test():
    s = build_splits(1000, 123)
    d = s.as_dict()
    assert d["test"]["n_rows"] == 123
    assert d["test"]["official_split"] is True
    assert "fit < val < calib < test" in d["ordering"]
