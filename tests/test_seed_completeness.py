"""Exact five-seed completeness tests for D/E (PREREG-05 P1-1).

The formal D/E aggregation/bootstrap entries must reject any seed set that is not exactly
{42, 43, 44, 45, 46}: missing, duplicate or extra seeds -> INCOMPLETE_SEED_SET.
"""
from __future__ import annotations

import numpy as np
import pytest

from src.evaluation.statistics import (
    REQUIRED_SEEDS,
    IncompleteSeedSetError,
    aggregate_seed_ap_deltas_by_seed,
    paired_block_bootstrap_seed_aggregated_delta_by_seed,
    validate_seed_set,
)


def _data(n=500, anom=100, seed=0):
    rng = np.random.default_rng(seed)
    y = np.zeros(n, dtype=int)
    y[:anom] = 1
    ref = rng.normal(size=n) + 2 * y
    scores = {s: rng.normal(size=n) + 2 * y for s in REQUIRED_SEEDS}
    return y, ref, scores


def test_required_seeds_are_frozen():
    assert REQUIRED_SEEDS == (42, 43, 44, 45, 46)


def test_exact_five_seed_set_accepted():
    assert validate_seed_set(REQUIRED_SEEDS) == [42, 43, 44, 45, 46]
    assert validate_seed_set((46, 42, 44, 43, 45)) == [42, 43, 44, 45, 46]


def test_missing_seed_42_rejected():
    with pytest.raises(IncompleteSeedSetError, match="INCOMPLETE_SEED_SET"):
        validate_seed_set([43, 44, 45, 46])


def test_missing_seed_46_rejected():
    with pytest.raises(IncompleteSeedSetError, match="INCOMPLETE_SEED_SET"):
        validate_seed_set([42, 43, 44, 45])


def test_duplicate_seed_rejected():
    with pytest.raises(IncompleteSeedSetError, match="duplicate"):
        validate_seed_set([42, 42, 43, 44, 45])


def test_extra_seed_rejected():
    with pytest.raises(IncompleteSeedSetError, match="INCOMPLETE_SEED_SET"):
        validate_seed_set([42, 43, 44, 45, 46, 47])


def test_aggregate_by_seed_requires_exact_set():
    ap = {s: 0.60 + 0.01 * i for i, s in enumerate(REQUIRED_SEEDS)}
    out = aggregate_seed_ap_deltas_by_seed(0.70, ap)
    assert out["seeds"] == [42, 43, 44, 45, 46]
    assert out["seed_set_validated"] is True
    expected = 0.70 - float(np.mean(list(ap.values())))
    assert out["mean_delta"] == pytest.approx(expected)
    with pytest.raises(IncompleteSeedSetError):
        aggregate_seed_ap_deltas_by_seed(0.70, {42: 0.6, 43: 0.6})


def test_aggregate_by_seed_is_order_invariant_in_mapping():
    ap = {s: 0.60 for s in REQUIRED_SEEDS}
    a = aggregate_seed_ap_deltas_by_seed(0.70, dict(ap))
    b = aggregate_seed_ap_deltas_by_seed(0.70, {46: 0.60, 45: 0.60, 44: 0.60, 43: 0.60, 42: 0.60})
    assert a["mean_delta"] == b["mean_delta"]
    assert a["per_seed_deltas"] == b["per_seed_deltas"]


def test_bootstrap_by_seed_requires_exact_set():
    y, ref, scores = _data()
    out = paired_block_bootstrap_seed_aggregated_delta_by_seed(
        y, ref, scores, block_len=50, n_reps=200, seed=7)
    assert out["seeds"] == [42, 43, 44, 45, 46]
    assert out["seed_set_validated"] is True
    assert out["n_statistical_units"] == 1
    with pytest.raises(IncompleteSeedSetError):
        paired_block_bootstrap_seed_aggregated_delta_by_seed(
            y, ref, {42: scores[42], 43: scores[43]}, block_len=50, n_reps=200)


def test_bootstrap_by_seed_shape_mismatch_rejected():
    y, ref, scores = _data()
    broken = dict(scores)
    broken[44] = np.zeros(10)
    with pytest.raises(ValueError):
        paired_block_bootstrap_seed_aggregated_delta_by_seed(
            y, ref, broken, block_len=50, n_reps=50)


def test_formal_seed_aggregation_keeps_per_seed_then_mean():
    ap = {s: 0.60 + 0.01 * i for i, s in enumerate(REQUIRED_SEEDS)}
    out = aggregate_seed_ap_deltas_by_seed(0.70, ap)
    assert out["aggregation_order"] == "per_seed_delta_then_mean"
    manual = [0.70 - ap[s] for s in REQUIRED_SEEDS]
    assert out["per_seed_deltas"] == pytest.approx(manual)
    assert out["mean_delta"] != pytest.approx(0.70 - float(np.mean(list(ap.values()))) + 11)
