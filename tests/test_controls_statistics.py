"""Tests for the D/E negative controls and the frozen statistical machinery.

Synthetic fixtures verify code semantics only (preserved/destroyed properties, matched edge counts,
Holm arithmetic, bootstrap determinism); they are not research results.
"""
from __future__ import annotations

import numpy as np
import pytest

from src.evaluation.statistics import (
    cliffs_delta,
    cliffs_delta_one_sample,
    family_holm_summary,
    holm,
    paired_block_bootstrap_delta,
    paired_seed_bootstrap_mean,
    win_tie_loss,
)
from src.relationships.controls import (
    column_shuffle_within_blocks,
    fixed_margin_break_relation,
    random_reference,
    rewired_reference,
    time_shift_variable,
    wrong_edge_reference,
)


def _corr_data(n=400, p=3, seed=0):
    rng = np.random.default_rng(seed)
    base = rng.normal(size=n)
    cols = [base + rng.normal(scale=0.1, size=n)]
    for _ in range(p - 1):
        cols.append(base + rng.normal(scale=0.1, size=n))
    return np.column_stack(cols)


# ------------------------------------------------------------------ controls
def test_fixed_margin_break_preserves_values_and_breaks_alignment():
    X = _corr_data(400, 3)
    Y, meta = fixed_margin_break_relation(X, min_shift=50, seed=11)
    assert Y.shape == X.shape
    for j in range(X.shape[1]):
        assert np.allclose(np.sort(Y[:, j]), np.sort(X[:, j]))  # marginal values preserved
    orig = np.corrcoef(X[:, 0], X[:, 1])[0, 1]
    broken = np.corrcoef(Y[:, 0], Y[:, 1])[0, 1]
    assert abs(broken) < abs(orig)
    assert "cross-variable" in " ".join(meta["destroyed"])
    assert "marginal" in " ".join(meta["preserved"])


def test_fixed_margin_break_is_deterministic():
    X = _corr_data(200, 2)
    A, _ = fixed_margin_break_relation(X, min_shift=20, seed=5)
    B, _ = fixed_margin_break_relation(X, min_shift=20, seed=5)
    assert np.allclose(A, B)


def test_column_shuffle_within_blocks_preserves_block_multisets():
    X = _corr_data(120, 2)
    Y, meta = column_shuffle_within_blocks(X, block_len=40, seed=3)
    for start in range(0, 120, 40):
        for j in range(2):
            assert np.allclose(np.sort(Y[start:start + 40, j]), np.sort(X[start:start + 40, j]))
    assert meta["block_len"] == 40


def test_random_reference_matches_edge_count_and_is_symmetric():
    ref = np.array([[0.0, 0.8, 0.0, 0.4],
                    [0.8, 0.0, 0.6, 0.0],
                    [0.0, 0.6, 0.0, 0.0],
                    [0.4, 0.0, 0.0, 0.0]])
    out, meta = random_reference(ref, seed=9)
    assert np.allclose(out, out.T)
    assert meta["n_edges"] == int(np.count_nonzero(np.triu(ref, 1)))
    assert int(np.count_nonzero(np.triu(out, 1))) == meta["n_edges"]
    out2, _ = random_reference(ref, seed=9)
    assert np.allclose(out, out2)


def test_random_reference_handles_empty_graph():
    out, meta = random_reference(np.zeros((3, 3)), seed=1)
    assert meta["n_edges"] == 0
    assert np.allclose(out, 0.0)


def test_rewired_reference_preserves_weight_multiset():
    ref = np.array([[0.0, 0.9, -0.2], [0.9, 0.0, 0.3], [-0.2, 0.3, 0.0]])
    out, meta = rewired_reference(ref, seed=2)
    iu = np.triu_indices(ref.shape[0], k=1)
    assert np.allclose(np.sort(out[iu]), np.sort(ref[iu]))
    assert meta["preserved"]


def test_wrong_edge_reference_returns_other():
    a = np.eye(3)
    b = np.full((3, 3), 0.5) - np.eye(3) * 0.5
    out, meta = wrong_edge_reference(a, b)
    assert np.allclose(out, b)
    assert meta["control"] == "wrong_edge_reference"


def test_time_shift_variable_only_changes_one_column():
    X = _corr_data(100, 3, seed=4)
    Y, meta = time_shift_variable(X, variable=1, shift=7)
    assert np.allclose(Y[:, 0], X[:, 0]) and np.allclose(Y[:, 2], X[:, 2])
    assert np.allclose(np.sort(Y[:, 1]), np.sort(X[:, 1]))
    assert meta["variable"] == 1


# ------------------------------------------------------------------ statistics
def test_holm_known_example():
    adjusted = holm({"a": 0.01, "c": 0.03, "b": 0.04})
    assert adjusted["a"] == pytest.approx(0.03)
    assert adjusted["c"] == pytest.approx(0.06)
    assert adjusted["b"] == pytest.approx(0.06)


def test_cliffs_delta_bounds_and_magnitude():
    out = cliffs_delta([3, 3, 3], [1, 1, 1])
    assert out["delta"] == pytest.approx(1.0)
    assert out["magnitude"] == "large"
    assert cliffs_delta_one_sample([1, -1, 0.0]) == pytest.approx(0.0)
    assert cliffs_delta_one_sample([1, 1, -1]) == pytest.approx(1 / 3)


def test_win_tie_loss():
    out = win_tie_loss([0.1, -0.2, 0.0, 0.3])
    assert out == {"win": 2, "tie": 1, "loss": 1}


def test_paired_block_bootstrap_detects_clear_difference():
    rng = np.random.default_rng(0)
    n = 400
    y = np.zeros(n, dtype=int)
    y[:n // 3] = 1
    good = y.astype(float) + rng.normal(scale=0.1, size=n)
    bad = rng.normal(size=n)
    out = paired_block_bootstrap_delta(y, bad, good, block_len=20, n_reps=300, seed=11)
    assert out["estimable"] is True
    assert out["point"] > 0
    assert out["ci_low"] > 0
    assert out["n_blocks"] == 20


def test_paired_block_bootstrap_identical_scores_zero():
    y = np.array([0, 0, 1, 1, 0, 0, 1, 1])
    s = np.linspace(0, 1, 8)
    out = paired_block_bootstrap_delta(y, s, s, block_len=4, n_reps=100, seed=2)
    assert out["point"] == pytest.approx(0.0)
    assert out["ci_low"] <= 0.0 <= out["ci_high"]


def test_paired_block_bootstrap_deterministic():
    rng = np.random.default_rng(1)
    y = (rng.random(200) > 0.8).astype(int)
    a = rng.normal(size=200)
    b = rng.normal(size=200)
    o1 = paired_block_bootstrap_delta(y, a, b, block_len=25, n_reps=120, seed=42)
    o2 = paired_block_bootstrap_delta(y, a, b, block_len=25, n_reps=120, seed=42)
    assert o1 == o2


def test_paired_seed_bootstrap_mean_brackets():
    diffs = [0.02, 0.03, 0.01, 0.04, 0.025]
    out = paired_seed_bootstrap_mean(diffs, n_reps=500, seed=3)
    assert out["ci_low"] <= out["point"] <= out["ci_high"]
    assert out["point"] == pytest.approx(np.mean(diffs))


def test_family_holm_summary_counts_supported():
    per_dataset = {
        "msl": {"p_value": 0.001, "point": 0.05},
        "smap": {"p_value": 0.002, "point": 0.03},
        "psm": {"p_value": 0.003, "point": 0.02},
        "swat": {"p_value": 0.6, "point": 0.0},
        "wadi": {"p_value": 0.9, "point": -0.01},
    }
    out = family_holm_summary(per_dataset)
    assert out["n_supported_datasets"] == 3
    assert out["supported_datasets"] == ["msl", "psm", "smap"]
    assert out["adjusted_p"]["msl"] == pytest.approx(0.005)


# ------------------------------------------------------------------ N1 bootstrap contract
def test_bootstrap_contract_declares_type_and_scope():
    from src.evaluation.statistics import bootstrap_contract

    c = bootstrap_contract()
    assert c["bootstrap_type"] == "paired_non_overlapping_block_bootstrap"
    assert "identical block indices" in c["pairing"]
    assert c["n_reps_semantics"].startswith("target draws")
    assert "moving block bootstrap" in c["not_supported"]


def test_bootstrap_reports_target_and_effective_reps():
    y = np.array([0] * 40 + [1] * 40)
    a = np.linspace(0, 1, 80)
    b = np.linspace(0, 1, 80) * 0.5
    out = paired_block_bootstrap_delta(y, a, b, block_len=20, n_reps=200, seed=11)
    assert out["n_reps"] == 200
    assert 0 <= out["n_effective_reps"] <= 200
    assert out["n_invalid_reps"] >= 0
    assert out["n_effective_reps"] + out["n_invalid_reps"] == 200
    assert out["bootstrap_type"] == "paired_non_overlapping_block_bootstrap"


def test_bootstrap_invalid_when_resample_has_one_class():
    # every block is all-normal -> any resample is invalid -> not estimable
    y = np.zeros(80, dtype=int)
    a = np.linspace(0, 1, 80)
    b = np.linspace(1, 0, 80)
    out = paired_block_bootstrap_delta(y, a, b, block_len=20, n_reps=50, seed=3)
    assert out["estimable"] is False
    assert out["n_effective_reps"] == 0
    assert out["n_invalid_reps"] == 50
