"""Tests for the mandatory diagnostics (ESS, identifiability, time-block FPR, gap/SE).

Synthetic fixtures only: they verify the implementation against known analytic cases.
"""
from __future__ import annotations

import numpy as np
import pytest

from src.evaluation.diagnostics import (
    bootstrap_threshold_ci,
    effective_tail_points,
    ess_ips,
    identifiability_flag,
    score_q99_ratio,
    threshold_gap_over_se,
    time_block_fpr,
)


def _ar1(n=20000, rho=0.5, seed=0):
    rng = np.random.default_rng(seed)
    e = rng.normal(size=n)
    x = np.empty(n)
    x[0] = e[0]
    for t in range(1, n):
        x[t] = rho * x[t - 1] + e[t]
    return x


def test_ess_ar1_matches_theory():
    n, rho = 20000, 0.5
    ess = ess_ips(_ar1(n, rho))
    theory = n * (1 - rho) / (1 + rho)
    assert ess == pytest.approx(theory, rel=0.35)


def test_ess_iid_close_to_n():
    rng = np.random.default_rng(1)
    assert ess_ips(rng.normal(size=4000)) > 0.6 * 4000


def test_ess_handles_short_and_constant():
    assert ess_ips(np.array([1.0, 2.0])) == 2.0
    assert ess_ips(np.ones(100)) >= 1.0


def test_effective_tail_points_and_flag():
    assert effective_tail_points(0.01, 1000.0) == pytest.approx(10.0)
    assert identifiability_flag(0.01, 1000.0) is True
    assert identifiability_flag(0.01, 300.0) is False


def test_time_block_fpr_localises_alarms():
    n = 1000
    normal = np.ones(n, dtype=bool)
    alarm = np.zeros(n, dtype=bool)
    alarm[500:600] = True  # all inside block 5 of 10
    out = time_block_fpr(normal, alarm, n_blocks=10)
    assert out["per_block"][5] == pytest.approx(1.0)
    assert out["per_block"][0] == pytest.approx(0.0)
    assert out["max"] == pytest.approx(1.0)


def test_time_block_fpr_ignores_non_normal_points():
    normal = np.zeros(100, dtype=bool)
    normal[:50] = True
    alarm = np.ones(100, dtype=bool)
    out = time_block_fpr(normal, alarm, n_blocks=2)
    assert out["per_block"][0] == pytest.approx(1.0)
    assert out["per_block"][1] is None  # no normal points in the block


def test_bootstrap_threshold_ci_deterministic_and_brackets():
    rng = np.random.default_rng(2)
    calib = rng.normal(size=800)
    a = bootstrap_threshold_ci(calib, 0.01, n_boot=200, seed=42)
    b = bootstrap_threshold_ci(calib, 0.01, n_boot=200, seed=42)
    assert a == b
    assert a["ci_low"] <= a["threshold"] <= a["ci_high"]


def test_score_q99_ratio_known_shift():
    rng = np.random.default_rng(3)
    calib = rng.normal(size=5000)
    shifted = calib * 2.0
    ratio = score_q99_ratio(calib, shifted)
    assert ratio == pytest.approx(2.0, abs=0.15)


def test_threshold_gap_over_se_positive_for_shift():
    rng = np.random.default_rng(4)
    calib = rng.normal(size=4000)
    test_normal = rng.normal(size=4000) + 1.0
    thr = float(np.quantile(calib, 0.99, method="linear"))
    out = threshold_gap_over_se(test_normal, thr, 0.01, n_boot=120, seed=7)
    assert out["gap"] > 0 and out["gap_over_se"] > 0
