"""Tests for the W1.7-H causal adaptive rule."""
from __future__ import annotations

import importlib.util
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "w17_h", ROOT / "scripts" / "w17_h_protocol_option.py")
w17h = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(w17h)


def test_rolling_threshold_is_causal_and_label_free():
    rng = np.random.default_rng(0)
    scores = rng.normal(size=20000)
    alarms = w17h.rolling_causal_threshold_alarms(scores, init_threshold=2.0)
    assert alarms.shape == scores.shape
    assert alarms.dtype == bool
    # perturbing the future must not change past alarms
    perturbed = scores.copy()
    perturbed[12000:] += 5.0
    alarms_p = w17h.rolling_causal_threshold_alarms(perturbed, init_threshold=2.0)
    assert np.array_equal(alarms[:12000], alarms_p[:12000])


def test_rolling_threshold_tracks_a_shifted_distribution():
    rng = np.random.default_rng(1)
    scores = np.concatenate([rng.normal(size=40000), rng.normal(loc=3.0, size=40000)])
    alarms = w17h.rolling_causal_threshold_alarms(scores, init_threshold=2.3)
    early = alarms[5000:40000].mean()
    late = alarms[60000:].mean()
    assert early < 0.05
    assert late < 0.10  # the threshold adapts upwards instead of alarming everywhere


def test_stats_for_alarms_definition():
    y = np.array([0, 0, 1, 0, 1, 0])
    alarms = np.array([1, 0, 1, 1, 0, 0], dtype=bool)
    out = w17h.stats_for_alarms(y, alarms)
    assert out["fpr"] == 0.5      # 2 false alarms among 4 normal
    assert out["recall"] == 0.5   # 1 of 2 anomalies caught
    assert out["tp"] == 1 and out["fp"] == 2
