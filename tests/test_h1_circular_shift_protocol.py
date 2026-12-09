"""Tests for the frozen H1 circular-shift permutation protocol (PREREG-04, W1).

The protocol (YAML v1.3.0) requires:
* 5000 permutations, seed 2027 (defaults, no 500 fallback);
* each variable independently shifted by u_j ~ UniformInteger[block_len, n_fit-block_len]
  with BOTH bounds inclusive;
* n_fit <= 2*block_len is rejected as NOT_IDENTIFIABLE (no alternative range);
* the actual entry points read the protocol values; a run record reports them.

Synthetic fixtures only; no real dataset is evaluated.
"""
from __future__ import annotations

import inspect

import numpy as np
import pytest

from src.relationships import PearsonCorrelation
from src.relationships.stability import (
    PROTOCOL_H1_N_PERMUTATIONS,
    PROTOCOL_H1_SEED,
    circular_shift_null,
    evaluate_stability,
    evaluate_stability_testonly,
    h1_block_len,
    h1_partition,
    h1_shift_range,
    stability_report,
)


class _BoundaryRNG:
    """Deterministic RNG returning the lower bound first, then the upper bound (and alternating)."""

    def __init__(self, bounds):
        self.bounds = bounds
        self.calls = 0

    def integers(self, low, high):
        self.calls += 1
        assert low <= high
        # numpy semantics: high is exclusive, so the maximum legal integer is high - 1
        return low if self.calls % 2 == 1 else high - 1


def _data(n=400, p=3, seed=0):
    rng = np.random.default_rng(seed)
    x = rng.normal(size=n)
    cols = [x + rng.normal(scale=0.1, size=n) for _ in range(p)]
    return np.column_stack(cols)


def test_frozen_constants_and_defaults():
    assert PROTOCOL_H1_N_PERMUTATIONS == 5000
    assert PROTOCOL_H1_SEED == 2027
    sig = inspect.signature(circular_shift_null)
    assert sig.parameters["n_permutations"].default == 5000
    assert sig.parameters["seed"].default == 2027
    sig_eval = inspect.signature(evaluate_stability)
    # PREREG-05: the formal H1 entry accepts no permutation/seed override
    assert "n_permutations" not in sig_eval.parameters
    assert "seed" not in sig_eval.parameters
    sig_test = inspect.signature(evaluate_stability_testonly)
    assert sig_test.parameters["n_permutations"].default is inspect.Parameter.empty
    assert sig_test.parameters["seed"].default == 2027


def test_yaml_values_match_code_constants():
    from src.protocol import get, load_protocol

    doc = load_protocol(verify=True)
    assert int(get(doc, "data.window_definition.rq1_circular_shift.n_permutations")) == 5000
    assert int(get(doc, "data.window_definition.rq1_circular_shift.random_seed")) == 2027
    shift_desc = get(doc, "data.window_definition.rq1_circular_shift.shift_distribution")
    assert shift_desc.startswith("uniform integer in [block_len, n_fit - block_len]")
    assert "INCLUSIVE" in shift_desc.upper()
    assert int(get(doc, "data.window_definition.rq1_circular_shift.n_permutations")) == \
        PROTOCOL_H1_N_PERMUTATIONS
    assert int(get(doc, "data.window_definition.rq1_circular_shift.random_seed")) == PROTOCOL_H1_SEED


def test_shift_range_inclusive_and_block_len_from_partition():
    n = 1000
    block_len = h1_block_len(n, 10)
    assert block_len == int(round(h1_partition(n, 10)["mean_length"]))
    lo, hi = h1_shift_range(n, block_len)
    assert (lo, hi) == (block_len, n - block_len)


def test_invalid_shift_range_rejected_not_relaxed():
    with pytest.raises(ValueError, match="NOT_IDENTIFIABLE"):
        h1_shift_range(1000, 500)   # n == 2*block_len
    with pytest.raises(ValueError, match="NOT_IDENTIFIABLE"):
        h1_shift_range(900, 500)    # n < 2*block_len
    with pytest.raises(ValueError):
        h1_shift_range(1000, 0)


def test_boundary_shifts_are_exactly_min_and_max():
    X = _data(n=400, p=3)
    block_len = h1_block_len(400, 10)  # 40
    lo, hi = h1_shift_range(400, block_len)
    rng = _BoundaryRNG((lo, hi))
    out = circular_shift_null(X, PearsonCorrelation(), block_len=block_len,
                              n_permutations=2, seed=2027, rng=rng)
    assert out["shift_min"] == lo and out["shift_max"] == hi
    shifts = out["shifts_first_rep"]
    assert len(shifts) == 3
    # first variable lower bound, second upper bound, third lower bound (alternating fake rng)
    assert shifts == [lo, hi, lo]
    assert all(lo <= s <= hi for s in shifts)


def test_shift_outside_range_is_impossible_by_construction():
    X = _data(n=400, p=3)
    block_len = h1_block_len(400, 10)
    lo, hi = h1_shift_range(400, block_len)
    out = circular_shift_null(X, PearsonCorrelation(), block_len=block_len,
                              n_permutations=20, seed=2027)
    assert all(lo <= s <= hi for s in out["shifts_first_rep"])
    assert out["shift_distribution"] == "uniform_integer_inclusive"


def test_independent_shift_per_variable():
    X = _data(n=400, p=4, seed=3)
    out = circular_shift_null(X, PearsonCorrelation(), block_len=h1_block_len(400, 10),
                              n_permutations=5, seed=2027)
    shifts = out["shifts_first_rep"]
    assert len(shifts) == 4
    assert len(set(shifts)) > 1  # independent draws are not all identical


def test_same_seed_reproduces_null_exactly():
    X = _data(n=400, p=3, seed=5)
    a = circular_shift_null(X, PearsonCorrelation(), n_permutations=30, seed=2027)
    b = circular_shift_null(X, PearsonCorrelation(), n_permutations=30, seed=2027)
    assert a["values"] == b["values"]
    assert a["shifts_first_rep"] == b["shifts_first_rep"]


def test_full_protocol_metadata_reported():
    X = _data(n=400, p=3, seed=7)
    out = circular_shift_null(X, PearsonCorrelation(), n_permutations=25, seed=2027)
    assert out["n_permutations_requested"] == 25
    assert out["seed"] == 2027
    assert out["block_len"] == h1_block_len(400, 10)
    assert out["shift_min"] == out["block_len"]
    assert out["shift_max"] == 400 - out["block_len"]
    assert out["n_permutations_effective"] + out["n_permutations_failed"] == 25


def test_evaluate_stability_rejects_unidentifiable_data():
    X = _data(n=200, p=3)  # mean block length 20 < 500
    out = evaluate_stability_testonly(X, PearsonCorrelation(), n_permutations=10)
    assert out["identifiable"] is False
    assert out["reasons"]


def test_stability_report_records_identifiability_and_h1_partition():
    X = _data(n=6000, p=3)  # mean block 600 in [500, 80000]
    rep = stability_report(X, PearsonCorrelation())
    assert rep["identifiability"]["identifiable"] is True
    assert len(rep["slices"]) == 10
    assert rep["slices"][0][0] == 0 and rep["slices"][-1][1] == 6000


# ------------------------------------------------------------------ PREREG-05 strict p-value
def _fake_null(requested, effective, failed, n_vars=3, p=0.5):
    vals = [0.0] * int(effective)
    return {
        "n_permutations_requested": int(requested),
        "n_permutations_effective": int(effective),
        "n_permutations_failed": int(failed),
        "permutation_failures": [],
        "seed": 2027,
        "block_len": 600,
        "shift_min": 600,
        "shift_max": 5400,
        "shift_distribution": "uniform_integer_inclusive",
        "mean": 0.0,
        "q95": 0.0,
        "observed_quantile": None,
        "values": vals,
        "shifts_first_rep": [600] * n_vars,
    }


def test_all_5000_valid_uses_fixed_denominator_5001(monkeypatch):
    import src.relationships.stability as stab

    X = _data(n=6000, p=3)
    monkeypatch.setattr(stab, "circular_shift_null",
                        lambda *a, **k: _fake_null(5000, 5000, 0))
    out = stab.evaluate_stability(X, PearsonCorrelation())
    assert out["status"] == "OK"
    assert out["identifiable"] is True
    assert out["p_value_denominator"] == 5001
    assert out["empirical_p"] is not None
    assert out["empirical_p"] == pytest.approx((1 + 0) / 5001)
    assert out["cliffs_delta_descriptive"] is not None


def test_4999_valid_1_failed_is_not_identifiable(monkeypatch):
    import src.relationships.stability as stab

    X = _data(n=6000, p=3)
    monkeypatch.setattr(stab, "circular_shift_null",
                        lambda *a, **k: _fake_null(5000, 4999, 1))
    out = stab.evaluate_stability(X, PearsonCorrelation())
    assert out["status"] == "NOT_IDENTIFIABLE"
    assert out["identifiable"] is False
    assert out["empirical_p"] is None
    assert out["cliffs_delta_descriptive"] is None
    assert out["n_permutations_requested"] == 5000
    assert out["n_permutations_effective"] == 4999
    assert out["n_permutations_failed"] == 1


def test_zero_valid_permutations_is_not_identifiable(monkeypatch):
    import src.relationships.stability as stab

    X = _data(n=6000, p=3)
    monkeypatch.setattr(stab, "circular_shift_null",
                        lambda *a, **k: _fake_null(5000, 0, 5000))
    out = stab.evaluate_stability(X, PearsonCorrelation())
    assert out["status"] == "NOT_IDENTIFIABLE"
    assert out["empirical_p"] is None


def test_failed_permutation_never_returns_formal_effect_size(monkeypatch):
    import src.relationships.stability as stab

    X = _data(n=6000, p=3)
    monkeypatch.setattr(stab, "circular_shift_null",
                        lambda *a, **k: _fake_null(5000, 4999, 1))
    out = stab.evaluate_stability(X, PearsonCorrelation())
    assert out["cliffs_delta_descriptive"] is None
    assert "cliffs_delta" not in {k for k in out if k == "cliffs_delta"}
    assert out["empirical_p"] is None


def test_formal_entry_rejects_override_and_reads_protocol(monkeypatch):
    import src.relationships.stability as stab

    X = _data(n=6000, p=3)
    seen = {}

    def fake(X_fit, estimator, **kwargs):
        seen.update(kwargs)
        return _fake_null(5000, 5000, 0)

    monkeypatch.setattr(stab, "circular_shift_null", fake)
    out = stab.evaluate_stability(X, PearsonCorrelation())
    assert seen["n_permutations"] == 5000
    assert seen["seed"] == 2027
    assert seen["k_blocks"] == 10
    assert seen["block_len"] is None
    assert out["p_value_denominator"] == 5001


def test_formal_entry_exposes_only_fit_data_and_estimator():
    sig = inspect.signature(evaluate_stability)
    assert list(sig.parameters) == ["X_fit", "estimator"]
    sig_t = inspect.signature(evaluate_stability_testonly)
    assert "n_permutations" in sig_t.parameters


def test_formal_entry_rejects_changed_yaml_partition(monkeypatch):
    import src.protocol as protocol

    doc = protocol.load_protocol(verify=True)
    doc["data"]["window_definition"]["rq1_block_partition"]["n_blocks"] = 8
    monkeypatch.setattr(protocol, "load_protocol", lambda **kwargs: doc)
    with pytest.raises(RuntimeError, match="protocol/YAML mismatch"):
        evaluate_stability(_data(n=6000, p=3), PearsonCorrelation())


def test_formal_entry_records_exceptions_and_nonfinite_permutations(monkeypatch):
    import src.relationships.stability as stab

    calls = 0
    estimate = stab._estimate_blocks

    def estimate_blocks(X, estimator, slices):
        nonlocal calls
        calls += 1
        if calls == 1:
            return estimate(X, estimator, slices)
        if calls == 2:
            raise np.linalg.LinAlgError("injected estimator failure")
        if calls == 3:
            return [np.zeros((3, 3))] * 2
        return []

    mean_stability = stab._mean_pairwise_stability

    def summarize(mats, kind, k_top):
        if mats:
            return mean_stability(mats, kind, k_top)
        return {"mean_spearman": 0.0}

    monkeypatch.setattr(stab, "_estimate_blocks", estimate_blocks)
    monkeypatch.setattr(stab, "_mean_pairwise_stability", summarize)
    out = stab.evaluate_stability(_data(n=6000, p=3), PearsonCorrelation())

    assert calls == 5001  # One observed fit and all 5000 permutations.
    assert out["status"] == "NOT_IDENTIFIABLE"
    assert out["empirical_p"] is None
    assert out["cliffs_delta_descriptive"] is None
    assert (out["n_permutations_requested"], out["n_permutations_effective"],
            out["n_permutations_failed"]) == (5000, 4998, 2)
    assert out["permutation_failures"] == [
        {"permutation": 1, "reason": "LinAlgError", "message": "injected estimator failure"},
        {"permutation": 2, "reason": "NON_FINITE_STATISTIC", "message": "mean_spearman is not finite"},
    ]
    assert (out["seed"], out["block_len"], out["shift_min"], out["shift_max"]) == (2027, 600, 600, 5400)


def test_formal_entry_does_not_test_an_undefined_observed_statistic(monkeypatch):
    import src.relationships.stability as stab

    monkeypatch.setattr(stab, "_mean_pairwise_stability",
                        lambda *args: {"mean_spearman": np.nan})
    out = evaluate_stability(_data(n=6000, p=3), PearsonCorrelation())
    assert out["status"] == "NOT_IDENTIFIABLE"
    assert out["empirical_p"] is None
    assert out["null"] is None


def test_testonly_path_uses_effective_denominator_not_formal():
    X = _data(n=6000, p=3)
    out = evaluate_stability_testonly(X, PearsonCorrelation(), n_permutations=5, seed=2027)
    assert out["status"] == "OK"
    assert out["p_value_denominator"] == 6  # only meaningful inside unit tests
    assert out["empirical_p"] is not None
