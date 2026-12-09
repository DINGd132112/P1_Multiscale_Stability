"""Tests for the effect-size unit audit (PREREG-04, W4).

Cliff's delta is only defined for genuinely independent observations on both sides.  With one
paired delta per dataset the per-dataset Cliff's delta collapses to {-1,0,+1}; bootstrap replicates
and seeds are not independent observations.  The summary therefore reports NOT_ESTIMABLE and uses
paired-bootstrap CIs plus cross-dataset direction consistency instead.
"""
from __future__ import annotations

import inspect

import pytest

from src.evaluation.statistics import (
    cliffs_delta,
    cliffs_delta_one_sample,
    paired_effect_summary,
)


def test_single_dataset_cliffs_delta_is_not_estimable():
    out = paired_effect_summary({"msl": 0.032})
    assert out["cliffs_delta"] is None
    assert out["cliffs_delta_status"] == "NOT_ESTIMABLE"
    assert "one paired difference per dataset" in out["cliffs_delta_reason"]


def test_five_dataset_summary_uses_dataset_level_units():
    diffs = {"msl": 0.03, "smap": 0.01, "psm": -0.02, "swat": 0.04, "wadi": 0.0}
    out = paired_effect_summary(diffs)
    assert out["cliffs_delta_status"] == "NOT_ESTIMABLE"
    assert out["n_datasets"] == 5
    assert out["win_tie_loss"] == {"win": 3, "tie": 1, "loss": 1}
    assert out["direction_consistency"]["positive"] == 3
    assert out["median_delta_ap"] == pytest.approx(0.01)
    assert out["min_delta_ap"] == pytest.approx(-0.02)
    assert out["max_delta_ap"] == pytest.approx(0.04)


def test_tie_tolerance_is_frozen_before_results():
    diffs = {"a": 1e-9, "b": -1e-9, "c": 1e-6}
    out = paired_effect_summary(diffs, tie_tolerance=1e-8)
    assert out["win_tie_loss"] == {"win": 1, "tie": 2, "loss": 0}


def test_bootstrap_replicates_cannot_be_used_as_cliffs_samples():
    sig = inspect.signature(paired_effect_summary)
    assert "bootstrap_samples" not in sig.parameters
    assert "n_bootstrap" not in sig.parameters
    assert list(sig.parameters) == ["dataset_diffs", "tie_tolerance"]


def test_independent_sample_cliffs_delta_still_available():
    out = cliffs_delta([3.0, 3.0, 3.0], [1.0, 1.0, 1.0])
    assert out["delta"] == pytest.approx(1.0)
    assert out["magnitude"] == "large"


def test_one_sample_delta_is_descriptive_binary():
    # For a single paired difference the function can only return -1/0/+1; it must not be
    # interpreted as a graded effect size.
    assert cliffs_delta_one_sample([0.02]) == pytest.approx(1.0)
    assert cliffs_delta_one_sample([-0.02]) == pytest.approx(-1.0)
    assert cliffs_delta_one_sample([0.0]) == pytest.approx(0.0)


def test_empty_summary():
    out = paired_effect_summary({})
    assert out["status"] == "NOT_ESTIMABLE"
