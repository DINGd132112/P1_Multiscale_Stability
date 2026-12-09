"""Tests for the one-sided paired block-bootstrap FPR non-inferiority test (PREREG-05).

Strict acceptance-patch rules:
* all four metrics (abs, rel, burden, block_max) must be configured and pass;
* empty/incomplete/unknown/non-finite margins -> INVALID_CONFIGURATION (never PASS);
* margin_burden must equal 10000 * margin_abs (same statistic, different units);
* PASS only if U_{0.95} <= margin for every required metric;
* point estimate below the margin is not sufficient; non-significance is not evidence.

Synthetic arrays only; the owner-decided margin remains absent.
"""
from __future__ import annotations

import inspect

import numpy as np
import pytest

from src.evaluation.noninferiority import (
    DEFAULT_ALPHA,
    METRIC_KEYS,
    REQUIRED_FPR_METRICS,
    burden_per_10k,
    classify_decision,
    delta_fpr,
    evaluate_non_inferiority,
    evaluate_non_inferiority_from_protocol,
    extra_burden_per_10k,
    paired_block_bootstrap_fpr,
    relative_ratio,
)


def _setup(n=1000, n_anom=80, method_false=10, ref_false=2, method_block=None, ref_block=None):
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


def _margin_from_upper(upper: dict, scale: float = 1.1, extra: float = 0.01) -> dict:
    """Build a consistent four-metric margin above the given upper bounds."""
    abs_m = max(float(upper["abs"]) * scale, 0.0) + extra
    return {
        "abs": abs_m,
        "rel": max(float(upper["rel"]) * scale, 1.0) + 0.1,
        "burden": 10_000.0 * abs_m,
        "block_max": max(float(upper["block_max"]) * scale, 0.0) + 0.1,
    }


def _boot(y, am, ar, n_reps=300, seed=7):
    return paired_block_bootstrap_fpr(y, am, ar, n_blocks=10, n_reps=n_reps, seed=seed)


# ------------------------------------------------------------------ unit helpers
def test_fpr_point_helpers():
    assert delta_fpr(0.02, 0.01) == pytest.approx(0.01)
    assert relative_ratio(0.02, 0.01) == pytest.approx(2.0, rel=1e-6)
    assert burden_per_10k(0.01) == pytest.approx(100.0)
    assert extra_burden_per_10k(0.02, 0.01) == pytest.approx(100.0)


def test_absolute_and_burden_are_the_same_statistic():
    y, am, ar = _setup(method_false=20, ref_false=5)
    boot = _boot(y, am, ar)
    assert boot["upper"]["burden"] == pytest.approx(boot["upper"]["abs"] * 10_000.0, rel=1e-6)
    assert boot["point"]["burden"] == pytest.approx(boot["point"]["abs"] * 10_000.0)


def test_paired_bootstrap_metadata():
    y, am, ar = _setup()
    boot = _boot(y, am, ar)
    assert boot["bootstrap_type"] == "paired_non_overlapping_block_bootstrap"
    assert "identical block indices" in boot["pairing"]
    assert boot["n_blocks"] == 10
    assert boot["n_reps_requested"] == 300
    assert set(boot["upper"]) == set(METRIC_KEYS)


# ------------------------------------------------------------------ mandatory four metrics
def test_all_four_metrics_required():
    assert REQUIRED_FPR_METRICS == frozenset({"abs", "rel", "burden", "block_max"})


def test_none_margin_blocked():
    y, am, ar = _setup()
    res = evaluate_non_inferiority(y, am, ar, margin=None)
    assert res["status"] == "BLOCKED_PENDING_OWNER_DECISION"
    assert res["non_inferior"] is None


def test_empty_margin_rejected():
    y, am, ar = _setup()
    res = evaluate_non_inferiority(y, am, ar, margin={})
    assert res["status"] == "INVALID_CONFIGURATION"
    assert res["non_inferior"] is None


@pytest.mark.parametrize("missing", ["abs", "rel", "burden", "block_max"])
def test_missing_required_metric_rejected(missing):
    y, am, ar = _setup()
    base = {"abs": 0.01, "rel": 3.0, "burden": 100.0, "block_max": 0.5}
    margin = {k: v for k, v in base.items() if k != missing}
    res = evaluate_non_inferiority(y, am, ar, margin=margin)
    assert res["status"] == "INVALID_CONFIGURATION"


def test_unknown_metric_rejected():
    y, am, ar = _setup()
    margin = {"abs": 0.1, "rel": 3.0, "burden": 1000.0, "block_max": 0.5, "ci_overlap": 0.1}
    res = evaluate_non_inferiority(y, am, ar, margin=margin)
    assert res["status"] == "INVALID_CONFIGURATION"


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), -float("inf"), -0.1])
def test_non_finite_or_negative_margin_rejected(bad):
    y, am, ar = _setup()
    margin = {"abs": bad, "rel": 3.0, "burden": 1000.0, "block_max": 0.5}
    res = evaluate_non_inferiority(y, am, ar, margin=margin)
    assert res["status"] == "INVALID_CONFIGURATION"


def test_inconsistent_abs_burden_margin_rejected():
    y, am, ar = _setup()
    margin = {"abs": 0.02, "rel": 3.0, "burden": 150.0, "block_max": 0.5}  # should be 200
    res = evaluate_non_inferiority(y, am, ar, margin=margin)
    assert res["status"] == "INVALID_CONFIGURATION"
    assert "10000*abs" in res["reason"]


# ------------------------------------------------------------------ decision logic
def test_pass_requires_all_four_upper_bounds():
    y, am, ar = _setup(method_false=8, ref_false=8)
    boot = _boot(y, am, ar)
    margin = _margin_from_upper(boot["upper"])
    res = evaluate_non_inferiority(y, am, ar, margin=margin, n_reps=300, seed=7)
    assert res["status"] == "PASS"
    assert set(res["checks"]) == set(METRIC_KEYS)
    assert res["n_checked_metrics"] == 4
    assert all(c["pass"] for c in res["checks"].values())


def test_any_single_metric_failure_causes_fail():
    y, am, ar = _setup(method_false=20, ref_false=2, method_block=0)
    boot = _boot(y, am, ar)
    assert float(boot["upper"]["rel"]) > 0 and float(boot["upper"]["block_max"]) > 0
    base = _margin_from_upper(boot["upper"])
    for metric in ("rel", "block_max"):
        margin = dict(base)
        margin[metric] = float(boot["upper"][metric]) / 2.0
        res = evaluate_non_inferiority(y, am, ar, margin=margin, n_reps=300, seed=7)
        assert res["status"] == "FAIL", metric
        assert res["checks"][metric]["pass"] is False
    margin = dict(base)
    margin["abs"] = max(0.0, float(boot["upper"]["abs"]) - 1e-6)
    margin["burden"] = 10_000.0 * margin["abs"]
    res = evaluate_non_inferiority(y, am, ar, margin=margin, n_reps=300, seed=7)
    assert res["status"] == "FAIL"
    assert res["checks"]["abs"]["pass"] is False


def test_point_estimate_passes_but_upper_fails_must_fail():
    y, am, ar = _setup(method_false=10, ref_false=2, method_block=0)
    boot = _boot(y, am, ar, n_reps=400)
    point, upper = float(boot["point"]["abs"]), float(boot["upper"]["abs"])
    assert upper > point
    abs_m = (point + upper) / 2.0
    margin = {"abs": abs_m, "rel": max(float(boot["upper"]["rel"]) * 1.1, 1.0) + 0.1,
              "burden": 10_000.0 * abs_m,
              "block_max": max(float(boot["upper"]["block_max"]) * 1.1, 0.0) + 0.1}
    res = evaluate_non_inferiority(y, am, ar, margin=margin, n_reps=400, seed=7)
    assert res["status"] == "FAIL"
    assert res["checks"]["abs"]["pass"] is False
    assert res["checks"]["abs"]["upper"] > abs_m


def test_not_identifiable_never_pass():
    y, am, ar = _setup()
    boot = _boot(y, am, ar)
    margin = _margin_from_upper(boot["upper"])
    res = evaluate_non_inferiority(y, am, ar, margin=margin, identifiability_ok=False)
    assert res["status"] == "NOT_IDENTIFIABLE"
    assert res["non_inferior"] is None


def test_bootstrap_insufficient_reps_never_pass():
    y, am, ar = _setup()
    boot = _boot(y, am, ar)
    margin = _margin_from_upper(boot["upper"])
    res = evaluate_non_inferiority(y, am, ar, margin=margin, n_reps=10)
    assert res["status"] == "NOT_IDENTIFIABLE"
    assert res["non_inferior"] is None


def test_classify_decision_handles_all_states():
    assert classify_decision(True, True)["code"] == "A"
    assert classify_decision(True, False)["code"] == "B"
    assert classify_decision(False, True)["code"] == "C"
    assert classify_decision(False, False)["code"] == "D"
    assert classify_decision(True, None, "BLOCKED_PENDING_OWNER_DECISION")["code"] == "E"
    assert classify_decision(True, None, "NOT_IDENTIFIABLE")["code"] == "E"
    assert classify_decision(True, None, "INVALID_CONFIGURATION")["code"] == "E"


def test_formal_protocol_entry_is_blocked_without_owner_margin():
    y, am, ar = _setup()
    res = evaluate_non_inferiority_from_protocol(y, am, ar)
    assert res["status"] == "BLOCKED_PENDING_OWNER_DECISION"


def test_code_defaults_match_protocol_values():
    from src.protocol import get, load_protocol

    doc = load_protocol(verify=True)
    st = get(doc, "evaluation.fpr_non_inferiority.statistical_test", {}) or {}
    assert DEFAULT_ALPHA == 0.05 == float(st.get("alpha_one_sided"))
    assert set(METRIC_KEYS) == set(st.get("required_metrics") or [])
    assert "n_permutations" not in inspect.signature(evaluate_non_inferiority).parameters
