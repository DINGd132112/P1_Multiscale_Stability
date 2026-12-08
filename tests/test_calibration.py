"""Threshold calibration must use calibration scores only and behave monotonically."""
from __future__ import annotations

import numpy as np
import pytest

from src.evaluation import calibration


def test_threshold_at_fpr_quantile():
    scores = np.arange(1, 1001, dtype=float)  # 1..1000
    thr = calibration.threshold_at_fpr(scores, 0.10)
    realized = calibration.realized_fpr(scores, thr)
    assert realized == pytest.approx(0.10, abs=0.01)


def test_realized_fpr_monotone_in_target():
    rng = np.random.default_rng(0)
    scores = rng.normal(size=5000)
    prev = 1.0
    for target in (0.05, 0.02, 0.01, 0.005):
        thr = calibration.threshold_at_fpr(scores, target)
        fpr = calibration.realized_fpr(scores, thr)
        assert fpr <= prev + 1e-12
        prev = fpr


def test_higher_scores_use_stricter_threshold():
    rng = np.random.default_rng(1)
    scores = rng.normal(size=2000)
    t_low = calibration.threshold_at_fpr(scores, 0.05)
    t_high = calibration.threshold_at_fpr(scores, 0.001)
    assert t_high >= t_low


def test_invalid_target_raises():
    with pytest.raises(ValueError):
        calibration.threshold_at_fpr(np.arange(10.0), 1.5)


def test_apply_threshold_inclusive():
    thr = 0.5
    alarms = calibration.apply_threshold(np.array([0.49, 0.5, 0.51]), thr)
    assert alarms.tolist() == [0, 1, 1]


def test_nan_scores_ignored():
    scores = np.array([1.0, 2.0, np.nan, 3.0, 4.0])
    thr = calibration.threshold_at_fpr(scores, 0.2)
    assert np.isfinite(thr)
