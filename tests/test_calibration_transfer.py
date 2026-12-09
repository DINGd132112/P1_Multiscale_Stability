"""Tests for the calibration-transfer diagnostics (W1.7)."""
from __future__ import annotations

import numpy as np
import pytest

from src.audit import calibration_transfer as ct


def _ar1(n, rho, seed=0, sigma=1.0):
    rng = np.random.default_rng(seed)
    eps = rng.normal(scale=sigma, size=n)
    x = np.empty(n)
    x[0] = eps[0]
    for t in range(1, n):
        x[t] = rho * x[t - 1] + eps[t]
    return x


# ------------------------------------------------------------------ thresholds / FPR
def test_threshold_is_upper_quantile():
    scores = np.arange(1, 1001, dtype=float)
    thr = ct.threshold_at_fpr(scores, 0.10)
    assert thr == pytest.approx(np.quantile(scores, 0.90, method="linear"))


def test_realized_fpr_counts_only_normal_steps():
    y = np.array([0, 0, 1, 0, 1, 0])
    s = np.array([9, 9, 9, 1, 9, 1], dtype=float)
    out = ct.realized_fpr(y, s, threshold=5.0)
    assert out["n_normal"] == 4
    assert out["fp_steps"] == 2          # steps 0 and 1 (steps 2 and 4 are anomalous)
    assert out["fpr"] == pytest.approx(0.5)


def test_fpr_overshoot():
    assert ct.fpr_overshoot(0.01, 0.55) == pytest.approx(55.0)


# ------------------------------------------------------------------ serial dependence
def test_acf_of_iid_is_near_zero_after_lag0():
    rng = np.random.default_rng(1)
    x = rng.normal(size=20000)
    acf = ct.autocorrelation(x, max_lag=20)
    assert acf[0] == pytest.approx(1.0)
    assert np.all(np.abs(acf[1:]) < 0.1)


def test_acf_of_ar1_recovers_rho():
    rho = 0.7
    x = _ar1(50000, rho)
    acf = ct.autocorrelation(x, max_lag=5)
    assert acf[1] == pytest.approx(rho, abs=0.05)
    assert acf[2] == pytest.approx(rho ** 2, abs=0.06)


def test_ess_iid_close_to_n():
    rng = np.random.default_rng(2)
    x = rng.normal(size=5000)
    ess = ct.effective_sample_size(x)
    assert ess["ess"] > 0.6 * 5000
    assert ess["n"] == 5000


def test_ess_ar1_matches_theory():
    rho = 0.5
    x = _ar1(20000, rho)
    ess = ct.effective_sample_size(x)
    theory = 20000 * (1 - rho) / (1 + rho)  # ~6667
    assert ess["ess"] == pytest.approx(theory, rel=0.25)


def test_block_length_grows_with_correlation():
    short = ct.block_length_from_acf(_ar1(5000, 0.1), clip=(1, 2000))
    long = ct.block_length_from_acf(_ar1(5000, 0.9), clip=(1, 2000))
    assert long > short


def test_ess_batch_means_iid_close_to_n():
    rng = np.random.default_rng(21)
    out = ct.ess_batch_means(rng.normal(size=8000))
    assert out["ess"] > 0.5 * 8000


def test_ess_batch_means_ar1_matches_theory():
    rho = 0.6
    out = ct.ess_batch_means(_ar1(20000, rho))
    theory = 20000 * (1 - rho) / (1 + rho)
    assert out["ess"] == pytest.approx(theory, rel=0.6)


def test_ess_batch_means_below_n_for_positive_correlation():
    out = ct.ess_batch_means(_ar1(8000, 0.8))
    assert out["ess"] < 8000


def test_acf_cutoff_returns_first_below_threshold():
    acf = np.array([1.0, 0.8, 0.5, 0.3, 0.2])
    assert ct.acf_cutoff(acf, threshold=0.4) == 3


# ------------------------------------------------------------------ bootstrap
def test_block_bootstrap_ci_brackets_point_estimate():
    rng = np.random.default_rng(3)
    x = rng.normal(size=2000)
    out = ct.block_bootstrap_quantile(x, 0.05, n_reps=200, block_length=10, seed=7)
    assert out["ci_low"] < out["threshold"] < out["ci_high"]
    assert out["ci_high"] > out["ci_low"]


def test_block_bootstrap_is_seeded():
    rng = np.random.default_rng(4)
    x = rng.normal(size=1000)
    a = ct.block_bootstrap_quantile(x, 0.05, n_reps=100, block_length=10, seed=11)
    b = ct.block_bootstrap_quantile(x, 0.05, n_reps=100, block_length=10, seed=11)
    assert a["ci_low"] == b["ci_low"] and a["ci_high"] == b["ci_high"]


def test_bootstrap_uncertainty_wider_for_correlated_series():
    rng = np.random.default_rng(5)
    iid = rng.normal(size=4000)
    corr = _ar1(4000, 0.9)
    a = ct.block_bootstrap_quantile(iid, 0.01, n_reps=200, block_length=10, seed=1)
    b = ct.block_bootstrap_quantile(corr, 0.01, n_reps=200, block_length=10, seed=1)
    assert b["std"] > a["std"]


# ------------------------------------------------------------------ block stability
def test_quantile_blocks_stable_for_iid():
    rng = np.random.default_rng(6)
    out = ct.quantile_from_blocks(rng.normal(size=10000), 0.05, n_blocks=10)
    assert out["cv"] < 0.2


def test_quantile_blocks_unstable_for_trending_series():
    x = np.linspace(0, 20, 10000) + np.random.default_rng(7).normal(scale=0.1, size=10000)
    out = ct.quantile_from_blocks(x, 0.05, n_blocks=10)
    assert out["cv"] > 0.2
    assert out["thresholds"][-1] > out["thresholds"][0]


# ------------------------------------------------------------------ distribution shift
def test_ks_identical_is_zero():
    x = np.random.default_rng(8).normal(size=1000)
    assert ct.ks_two_sample(x, x.copy())["ks"] == pytest.approx(0.0)


def test_ks_detects_shift():
    rng = np.random.default_rng(9)
    a, b = rng.normal(size=2000), rng.normal(loc=2.0, size=2000)
    assert ct.ks_two_sample(a, b)["ks"] > 0.5


def test_standardized_mean_shift():
    rng = np.random.default_rng(10)
    a = rng.normal(size=5000)
    b = a + 3.0
    assert ct.standardized_mean_shift(a, b)["shift_sigma"] == pytest.approx(3.0, abs=0.15)


def test_quantile_shift_reports_upper_tail():
    rng = np.random.default_rng(11)
    a = rng.normal(size=5000)
    b = a * 1.0 + 5.0
    qs = ct.quantile_shift(a, b)
    assert qs["q0.999"]["abs_diff"] == pytest.approx(5.0, abs=1.0)


def test_hill_index_recovers_pareto_shape():
    # Pareto(alpha=2) has Hill index gamma = 1/alpha = 0.5
    rng = np.random.default_rng(12)
    x = rng.pareto(2.0, size=50000) + 1.0
    out = ct.hill_tail_index(x, tail_fraction=0.05)
    assert out["hill_index"] == pytest.approx(0.5, abs=0.1)


def test_hill_index_is_small_for_light_tails_and_not_evidence_of_pareto():
    # the estimator is downward-biased for exponential tails; this documents the limitation
    rng = np.random.default_rng(12)
    x = rng.exponential(size=20000)
    out = ct.hill_tail_index(x, tail_fraction=0.05)
    assert out["hill_index"] < 0.6


def test_tail_concentration_positive():
    rng = np.random.default_rng(13)
    x = np.abs(rng.normal(size=10000))
    out = ct.tail_concentration(x, threshold=np.quantile(x, 0.99))
    assert out["density"] > 0


# ------------------------------------------------------------------ end-to-end transfer
def test_transfer_report_stationary_does_not_overshoot():
    rng = np.random.default_rng(14)
    calib = rng.normal(size=6000)
    y = np.zeros(20000, dtype=np.int8)
    y[5000:5200] = 1
    test = rng.normal(size=20000) + 3.0 * y
    rep = ct.transfer_report(calib, test, y, target_fpr=0.01)
    assert rep["fpr_overshoot"] < 2.0
    assert 0 <= rep["test_fpr"] < 0.05


def test_transfer_report_shifted_overshoots_and_shift_explains_it():
    rng = np.random.default_rng(15)
    calib = rng.normal(size=6000)          # historical normal
    test = rng.normal(loc=1.5, size=20000)  # test period shifted upwards
    y = np.zeros(20000, dtype=np.int8)
    y[5000:5200] = 1
    test[y == 1] += 6.0
    rep = ct.transfer_report(calib, test, y, target_fpr=0.01)
    assert rep["fpr_overshoot"] > 5.0
    ex = ct.explain_gap(rep)
    assert ex["shift_fraction"] > 0.8


def test_explain_gap_fractions_are_consistent():
    rng = np.random.default_rng(16)
    calib = rng.normal(size=4000)
    y = np.zeros(8000, dtype=np.int8)
    y[1000:1100] = 1
    test = rng.normal(loc=0.5, size=8000) + 4.0 * y
    rep = ct.transfer_report(calib, test, y, target_fpr=0.02)
    ex = ct.explain_gap(rep)
    assert ex["fpr_gap"] == pytest.approx(rep["test_fpr"] - 0.02)
    assert ex["shift_component_fpr"] <= ex["fpr_gap"] + 1e-9
