"""Tests for the one-sided paired block-bootstrap FPR non-inferiority test (PREREG-04, W2).

Synthetic arrays only; no real dataset and no owner-decided margin is used.  The tests verify the
statistical construction (paired blocks, one-sided upper bound, status precedence) and that no
point-estimate shortcut can produce a PASS.
"""
from __future__ import annotations

import inspect

import numpy as np
import pytest

from src.evaluation.noninferiority import (
    burden_per_10k,
    classify_decision,
    delta_fpr,
    evaluate_non_inferiority,
    extra_burden_per_10k,
    paired_block_bootstrap_fpr,
    relative_ratio,
)


def _setup(n=1000, n_anom=80, method_false=10, ref_false=2, method_block=None, ref_block=None):
    """Normal test points carry the defined number of false alarms, optionally inside one block."""
    y = np.zeros(n, dtype=int)
    y[:n_anom] = 1
    normal_idx = np.where(y == 0)[0]
    am = np.zeros(n, dtype=bool)
    ar = np.zeros(n, dtype=bool)
    if method_block is None:
        am[normal_idx[:method_false]] = True
    else:
        lo = method_block * (n // 10)
        am[normal_idx[(normal_idx >= lo)][:method_false]] = True
    if ref_block is None:
        ar[normal_idx[:ref_false]] = True
    else:
        lo = ref_block * (n // 10)
        ar[normal_idx[(normal_idx >= lo)][:ref_false]] = True
    return y, am, ar


def test_fpr_point_helpers():
    assert delta_fpr(0.02, 0.01) == pytest.approx(0.01)
    assert relative_ratio(0.02, 0.01) == pytest.approx(2.0, rel=1e-6)
    assert burden_per_10k(0.01) == pytest.approx(100.0)
    assert extra_burden_per_10k(0.02, 0.01) == pytest.approx(100.0)


def test_paired_block_bootstrap_metadata_and_pairing():
    y, am, ar = _setup()
    out = paired_block_bootstrap_fpr(y, am, ar, n_blocks=10, n_reps=300, seed=7)
    assert out["estimable"] is True
    assert out["bootstrap_type"] == "paired_non_overlapping_block_bootstrap"
    assert "identical block indices" in out["pairing"]
    assert out["n_blocks"] == 10
    assert out["n_reps_requested"] == 300
    assert 0 < out["n_reps_effective"] <= 300
    assert set(out["upper"]) == {"abs", "rel", "burden", "block_max"}
    assert out["ci_type"].startswith("one-sided 95%")


def test_one_sided_upper_bound_not_two_sided():
    y, am, ar = _setup()
    out = paired_block_bootstrap_fpr(y, am, ar, n_reps=300, seed=7, alpha=0.05)
    assert out["alpha"] == pytest.approx(0.05)
    # descriptive lower bound must not exceed the one-sided upper bound
    for key in ("abs", "rel", "burden"):
        assert out["lower_descriptive"][key] <= out["upper"][key]


def test_same_seed_reproduces_bootstrap():
    y, am, ar = _setup()
    a = paired_block_bootstrap_fpr(y, am, ar, n_reps=250, seed=123)
    b = paired_block_bootstrap_fpr(y, am, ar, n_reps=250, seed=123)
    assert a["upper"] == b["upper"]
    other = paired_block_bootstrap_fpr(y, am, ar, n_reps=250, seed=124)
    assert other["upper"] != a["upper"]


def test_pass_when_upper_bound_below_margin():
    y, am, ar = _setup(method_false=8, ref_false=8)
    out = paired_block_bootstrap_fpr(y, am, ar, n_reps=300, seed=7)
    margin = max(0.5, out["upper"]["abs"] + 0.05)
    res = evaluate_non_inferiority(y, am, ar, margin={"abs": margin}, n_reps=300, seed=7)
    assert res["status"] == "PASS"
    assert res["checks"]["abs"]["pass"] is True


def test_fail_when_upper_bound_above_margin():
    y, am, ar = _setup(method_false=200, ref_false=2)
    out = paired_block_bootstrap_fpr(y, am, ar, n_reps=300, seed=7)
    margin = out["upper"]["abs"] - 1e-6
    res = evaluate_non_inferiority(y, am, ar, margin={"abs": margin}, n_reps=300, seed=7)
    assert res["status"] == "FAIL"
    assert res["checks"]["abs"]["pass"] is False


def test_point_estimate_passes_but_upper_bound_fails_must_fail():
    # clustered false alarms create bootstrap variability: point < margin < upper
    y, am, ar = _setup(method_false=10, ref_false=2, method_block=0)
    out = paired_block_bootstrap_fpr(y, am, ar, n_reps=400, seed=7)
    point = out["point"]["abs"]
    upper = out["upper"]["abs"]
    assert upper > point  # variability exists
    margin = (point + upper) / 2.0
    res = evaluate_non_inferiority(y, am, ar, margin={"abs": margin}, n_reps=400, seed=7)
    assert res["status"] == "FAIL"
    assert res["checks"]["abs"]["upper"] > margin


def test_margin_none_is_blocked_not_pass():
    y, am, ar = _setup()
    res = evaluate_non_inferiority(y, am, ar, margin=None)
    assert res["status"] == "BLOCKED_PENDING_OWNER_DECISION"
    assert res["non_inferior"] is None


def test_not_identifiable_status():
    y, am, ar = _setup()
    res = evaluate_non_inferiority(y, am, ar, margin={"abs": 0.01}, identifiability_ok=False)
    assert res["status"] == "NOT_IDENTIFIABLE"
    res2 = evaluate_non_inferiority(y, am, ar, margin={"abs": 0.01}, n_reps=10)
    assert res2["status"] == "NOT_IDENTIFIABLE"


def test_metric_units_and_direction():
    y, am, ar = _setup(method_false=20, ref_false=5)
    out = paired_block_bootstrap_fpr(y, am, ar, n_reps=300, seed=7)
    assert out["point"]["burden"] == pytest.approx(out["point"]["abs"] * 10_000.0)
    assert out["upper"]["burden"] == pytest.approx(out["upper"]["abs"] * 10_000.0, rel=0.2)
    assert out["point"]["abs"] > 0


def test_block_max_is_recomputed_inside_bootstrap():
    y, am, ar = _setup(method_false=10, ref_false=2, method_block=0)
    out = paired_block_bootstrap_fpr(y, am, ar, n_reps=300, seed=7)
    # block-max is a separate non-linear statistic computed per replicate, not the pooled delta
    assert np.isfinite(out["upper"]["block_max"])
    assert out["point"]["block_max"] != out["point"]["abs"]


def test_unknown_metric_key_rejected():
    y, am, ar = _setup()
    with pytest.raises(ValueError, match="unknown non-inferiority metric"):
        evaluate_non_inferiority(y, am, ar, margin={"ci_overlap": 0.01})


def test_shape_and_binary_validation():
    y, am, ar = _setup()
    with pytest.raises(ValueError):
        paired_block_bootstrap_fpr(y, am[:-1], ar)
    with pytest.raises(ValueError):
        paired_block_bootstrap_fpr(y, am.astype(int) + 1, ar)


def test_joint_multiple_metrics_all_required():
    y, am, ar = _setup(method_false=8, ref_false=8)
    out = paired_block_bootstrap_fpr(y, am, ar, n_reps=300, seed=7)
    margins = {"abs": out["upper"]["abs"] + 0.1, "burden": out["upper"]["burden"] + 1.0}
    res = evaluate_non_inferiority(y, am, ar, margin=margins, n_reps=300, seed=7)
    assert res["status"] == "PASS"
    tight = {"abs": out["upper"]["abs"] + 0.1, "burden": -1.0}
    res2 = evaluate_non_inferiority(y, am, ar, margin=tight, n_reps=300, seed=7)
    assert res2["status"] == "FAIL"


def test_decision_matrix_and_blocked_states():
    assert classify_decision(True, True)["code"] == "A"
    assert classify_decision(True, False)["code"] == "B"
    assert classify_decision(False, True)["code"] == "C"
    assert classify_decision(False, False)["code"] == "D"
    assert classify_decision(True, None, "BLOCKED_PENDING_OWNER_DECISION")["code"] == "E"
    assert classify_decision(True, None, "NOT_IDENTIFIABLE")["code"] == "E"


def test_signature_has_no_unpaired_bootstrap_option():
    sig = inspect.signature(evaluate_non_inferiority)
    params = set(sig.parameters)
    assert "scores_a" not in params and "scores_b" not in params
    assert "alarm_method" in params and "alarm_reference" in params
