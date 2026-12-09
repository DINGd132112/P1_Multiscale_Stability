"""Tests for the frozen D/E seed aggregation order (PREREG-04, W3).

Rule: compute the AP difference per seed first, then average; never average scores and compute one
AP.  Seeds quantify random-control stability and are not independent statistical samples.
"""
from __future__ import annotations

import numpy as np
import pytest

from src.evaluation.statistics import (
    SEED_AGGREGATION_ORDER,
    aggregate_seed_ap_deltas,
    paired_block_bootstrap_seed_aggregated_delta,
)


def _labels(n=400, anom=80):
    y = np.zeros(n, dtype=int)
    y[:anom] = 1
    return y


def test_aggregation_order_is_per_seed_delta_then_mean():
    out = aggregate_seed_ap_deltas(0.70, [0.60, 0.62, 0.58, 0.61, 0.59])
    assert out["aggregation_order"] == SEED_AGGREGATION_ORDER
    expected = 0.70 - np.mean([0.60, 0.62, 0.58, 0.61, 0.59])
    assert out["mean_delta"] == pytest.approx(expected)
    assert out["per_seed_deltas"] == pytest.approx([0.10, 0.08, 0.12, 0.09, 0.11])
    assert out["n_seeds"] == 5
    assert out["n_statistical_units"] == 1


def test_not_averaging_scores_before_ap():
    rng = np.random.default_rng(0)
    n = 500
    y = np.zeros(n, dtype=int)
    y[100:200] = 1
    ref = rng.normal(size=n) + y
    # Three seed score series with very different rankings; AP of the averaged scores would differ
    # substantially from the mean of the per-seed APs.
    s1 = rng.normal(size=n) + 3 * y
    s2 = rng.normal(size=n)
    s3 = -rng.normal(size=n)
    out = paired_block_bootstrap_seed_aggregated_delta(y, ref, [s1, s2, s3],
                                                       block_len=50, n_reps=300, seed=11)
    manual = aggregate_seed_ap_deltas(
        float(__import__("src.evaluation.pointwise", fromlist=["auprc_ap"]).auprc_ap(y, ref)),
        [float(__import__("src.evaluation.pointwise", fromlist=["auprc_ap"]).auprc_ap(y, s))
         for s in (s1, s2, s3)])
    assert out["mean_delta"] == pytest.approx(manual["mean_delta"])
    assert out["aggregation_order"] == SEED_AGGREGATION_ORDER


def test_same_block_indices_for_all_seeds_and_reproducibility():
    rng = np.random.default_rng(3)
    n = 600
    y = np.zeros(n, dtype=int)
    y[:120] = 1
    ref = rng.normal(size=n) + 2 * y
    seeds = [rng.normal(size=n) + 2 * y for _ in range(5)]
    a = paired_block_bootstrap_seed_aggregated_delta(y, ref, seeds, block_len=60, n_reps=250, seed=42)
    b = paired_block_bootstrap_seed_aggregated_delta(y, ref, seeds, block_len=60, n_reps=250, seed=42)
    assert a["ci_low"] == b["ci_low"] and a["ci_high"] == b["ci_high"]
    c = paired_block_bootstrap_seed_aggregated_delta(y, ref, seeds, block_len=60, n_reps=250, seed=43)
    assert c["ci_low"] != a["ci_low"]
    assert "all seed series" in a["pairing"]


def test_seed_stability_not_statistical_uncertainty():
    out = aggregate_seed_ap_deltas(0.8, [0.70, 0.72, 0.68, 0.71, 0.69])
    assert "seed_stability_range" in out
    assert out["n_statistical_units"] == 1
    assert "not independent" in out["note"]
    assert "ci_low" not in out  # stability summary alone provides no CI


def test_deterministic_single_seed_equals_plain_delta():
    out = aggregate_seed_ap_deltas(0.65, [0.60])
    assert out["mean_delta"] == pytest.approx(0.05)
    assert out["n_seeds"] == 1


def test_bootstrap_reports_effective_and_failed_counts():
    rng = np.random.default_rng(5)
    n = 500
    y = np.zeros(n, dtype=int)
    y[:100] = 1
    ref = rng.normal(size=n) + y
    seeds = [rng.normal(size=n) for _ in range(5)]
    out = paired_block_bootstrap_seed_aggregated_delta(y, ref, seeds, block_len=50, n_reps=200, seed=7)
    assert out["n_reps_requested"] == 200
    assert out["n_reps_effective"] + out["n_reps_failed"] == 200


def test_shape_validation():
    y = _labels()
    with pytest.raises(ValueError):
        paired_block_bootstrap_seed_aggregated_delta(y, np.zeros(10), [np.zeros(400)],
                                                     block_len=40, n_reps=10)
    with pytest.raises(ValueError):
        paired_block_bootstrap_seed_aggregated_delta(y, np.zeros(400), [np.zeros(10)],
                                                     block_len=40, n_reps=10)
