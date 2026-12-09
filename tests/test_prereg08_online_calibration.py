"""PREREG-08 online-calibration causality tests (no future information, frozen fallback)."""
from __future__ import annotations

import numpy as np

from src.evaluation.multiscale_fpr import (
    causal_rolling_threshold, regime_aware_status, rolling_alarm_flags,
)


def _scores(n=200, seed=0):
    return np.random.default_rng(seed).normal(size=n)


def test_threshold_never_uses_the_current_or_future_score():
    s = _scores()
    th = causal_rolling_threshold(s, alpha=0.1, window=20, min_history=20, fallback=0.0)
    # changing scores at and after t must not change threshold[t]
    t = 120
    altered = s.copy()
    altered[t:] = 1e6
    th_alt = causal_rolling_threshold(altered, alpha=0.1, window=20, min_history=20,
                                      fallback=0.0)
    assert np.allclose(th[:t], th_alt[:t], equal_nan=True)
    # the threshold at t is computed from s[t-20:t]
    expected = np.quantile(s[t - 20:t], 0.9)
    assert abs(th[t] - expected) < 1e-12


def test_cold_start_uses_frozen_fallback():
    s = _scores()
    fallback = 42.0
    th = causal_rolling_threshold(s, alpha=0.1, window=10, min_history=10,
                                  fallback=fallback)
    assert th[0] == fallback and th[9] == fallback
    assert th[10] != fallback


def test_no_fallback_means_nan_until_history_available():
    s = _scores()
    th = causal_rolling_threshold(s, alpha=0.1, window=10, min_history=10, fallback=None)
    assert np.isnan(th[:10]).all()
    assert np.isfinite(th[10:]).all()


def test_flags_compare_score_with_its_own_past_threshold():
    s = _scores(50)
    th = np.zeros(50)
    flags = rolling_alarm_flags(s, th)
    assert np.array_equal(flags, s > 0)


def test_regime_aware_not_identifiable_without_labels():
    status = regime_aware_status(regime_labels_available=False)
    assert status["status"] == "NOT_IDENTIFIABLE"
    assert "regime" in status["reason"]


def test_regime_aware_available_flag_is_documented():
    status = regime_aware_status(regime_labels_available=True)
    assert status["status"] == "AVAILABLE"
