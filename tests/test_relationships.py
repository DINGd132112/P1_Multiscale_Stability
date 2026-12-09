"""Tests for the relationship estimators and RQ1 stability machinery.

These tests use synthetic fixtures **only to verify code correctness** (shapes, symmetry, known
analytic cases, null behaviour). They produce no research result and are not evidence about any
real dataset.
"""
from __future__ import annotations

import numpy as np
import pytest

from src.relationships import (
    PartialCorrelation,
    PearsonCorrelation,
    RidgeVAR,
    SpearmanCorrelation,
    block_slices,
    circular_shift_null,
    evaluate_stability,
    jaccard_topk,
    relative_weight_variation,
    stability_report,
    upper_tri_spearman,
)
from src.relationships.ridge_var import select_alpha_by_stability


def _corr_data(n=4000, seed=0, strength=0.9):
    rng = np.random.default_rng(seed)
    x0 = rng.normal(size=n)
    x1 = strength * x0 + np.sqrt(1 - strength ** 2) * rng.normal(size=n)
    return np.column_stack([x0, x1])


# ------------------------------------------------------------------ blocks
def test_stability_rejects_two_variables():
    with pytest.raises(ValueError):
        stability_report(_corr_data(n=400), PearsonCorrelation(), k_blocks=4,
                         min_len=50, max_len=100)


def test_block_slices_contiguous_and_non_overlapping():
    slices = block_slices(10_000, 10, min_len=500, max_len=20000)
    assert len(slices) == 10
    assert all(b - a == 1000 for a, b in slices)
    assert all(slices[i][1] == slices[i + 1][0] for i in range(len(slices) - 1))


def test_block_slices_clamps_block_length():
    slices = block_slices(1_000_000, 10, min_len=500, max_len=20000)
    assert slices[0][1] - slices[0][0] == 20000


# ------------------------------------------------------------------ correlation estimators
def test_pearson_recovers_known_correlation():
    X = _corr_data(strength=0.8)
    est = PearsonCorrelation().fit(X)
    M = est.estimate(X).matrix
    assert M.shape == (2, 2)
    assert np.allclose(M, M.T) and M[0, 0] == 0.0
    assert M[0, 1] == pytest.approx(0.8, abs=0.05)


def test_spearman_is_rank_based():
    rng = np.random.default_rng(1)
    x = rng.normal(size=3000)
    y = x ** 3 + rng.normal(scale=0.1, size=3000)  # monotone transform + noise
    X = np.column_stack([x, y])
    S = SpearmanCorrelation().fit(X).estimate(X).matrix[0, 1]
    P = PearsonCorrelation().fit(X).estimate(X).matrix[0, 1]
    assert S > 0.95
    assert S > P  # the cubic distortion lowers Pearson


def test_partial_correlation_removes_indirect_edge():
    rng = np.random.default_rng(2)
    x0 = rng.normal(size=5000)
    x1 = x0 + rng.normal(scale=0.3, size=5000)
    x2 = x1 + rng.normal(scale=0.3, size=5000)
    X = np.column_stack([x0, x1, x2])
    pc = PartialCorrelation().fit(X).estimate(X).matrix
    pear = PearsonCorrelation().fit(X).estimate(X).matrix
    assert abs(pear[0, 2]) > 0.5          # strong marginal association
    assert abs(pc[0, 2]) < 0.2            # near-zero conditional association


def test_estimators_require_fit():
    with pytest.raises(RuntimeError):
        RidgeVAR().estimate(np.zeros((50, 3)))


# ------------------------------------------------------------------ VAR
def test_ridge_var_detects_directed_lag():
    rng = np.random.default_rng(3)
    n = 3000
    x = rng.normal(size=n)
    y = np.zeros(n)
    for t in range(1, n):
        y[t] = 0.8 * x[t - 1] + rng.normal(scale=0.2)
    X = np.column_stack([x, y])
    est = RidgeVAR(lags=2, alpha=0.1).fit(X)
    M = est.estimate(X).matrix
    assert M[1, 0] > M[0, 1]  # y from lagged x, not the reverse


def test_select_alpha_returns_grid_value():
    X = _corr_data(n=2000)
    out = select_alpha_by_stability(X, alphas=(0.01, 0.1), lags=3, k_blocks=4)
    assert out["alpha"] in (0.01, 0.1)


# ------------------------------------------------------------------ stability
def test_upper_tri_spearman_identity_is_one():
    M = np.array([[0.0, 0.5, -0.2], [0.5, 0.0, 0.3], [-0.2, 0.3, 0.0]])
    assert upper_tri_spearman(M, M) == pytest.approx(1.0)


def test_jaccard_topk_identical_is_one():
    M = np.array([[0.0, 0.5, 0.1], [0.5, 0.0, 0.3], [0.1, 0.3, 0.0]])
    assert jaccard_topk(M, M, 1) == 1.0


def test_relative_weight_variation_nonnegative():
    M1 = np.array([[0.0, 0.5], [0.5, 0.0]])
    M2 = np.array([[0.0, 0.4], [0.4, 0.0]])
    assert relative_weight_variation([M1, M2]) >= 0.0


def test_stability_stationary_above_null():
    """For a stationary correlated process the observed stability exceeds the circular-shift null."""
    rng = np.random.default_rng(4)
    n, p = 1200, 3
    X = np.zeros((n, p))
    for t in range(1, n):
        X[t, 0] = 0.7 * X[t - 1, 0] + rng.normal(scale=0.3)
        X[t, 1] = 0.6 * X[t, 0] + rng.normal(scale=0.3)
        X[t, 2] = -0.4 * X[t, 1] + rng.normal(scale=0.3)
    out = evaluate_stability(X, PearsonCorrelation(), n_reps=40, k_blocks=4,
                             min_len=100, max_len=400, seed=7)
    assert np.isfinite(out["observed"]["mean_spearman"])
    assert out["observed"]["mean_spearman"] > out["null"]["mean"]
    assert 0.0 <= out["empirical_p"] <= 1.0


def test_circular_shift_null_preserves_shape():
    rng = np.random.default_rng(12)
    n = 800
    x0 = rng.normal(size=n)
    X = np.column_stack([x0, 0.7 * x0 + rng.normal(scale=0.5, size=n),
                         -0.4 * x0 + rng.normal(scale=0.5, size=n)])
    null = circular_shift_null(X, PearsonCorrelation(), n_reps=10, k_blocks=4,
                               min_len=100, max_len=400, seed=11)
    assert null["n_reps"] == 10
    assert len(null["values"]) == 10
