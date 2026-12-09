"""Tests for the FPR non-inferiority framework (R4) and capacity audit utilities (R5).

Synthetic fixtures verify the decision logic only; no margin is chosen here and no real FPR is
consumed.
"""
from __future__ import annotations

import pytest

from src.evaluation.noninferiority import (
    burden_per_10k,
    classify_decision,
    delta_fpr,
    evaluate_non_inferiority,
    extra_burden_per_10k,
    relative_ratio,
)
from src.relationships.capacity import (
    a2_parameter_count,
    capacity_profile,
    effective_dof,
    estimator_parameter_count,
    match_capacity,
    ridge_var_parameter_count,
)


# ------------------------------------------------------------------ R4
def test_delta_ratio_burden():
    assert delta_fpr(0.02, 0.01) == pytest.approx(0.01)
    assert relative_ratio(0.02, 0.01) == pytest.approx(2.0, rel=1e-6)
    assert burden_per_10k(0.01) == pytest.approx(100.0)
    assert extra_burden_per_10k(0.02, 0.01) == pytest.approx(100.0)


def test_blocked_without_margin():
    out = evaluate_non_inferiority({"fpr": 0.02}, {"fpr": 0.01}, margin=None)
    assert out["status"] == "BLOCKED_PENDING_OWNER_DECISION"
    assert out["non_inferior"] is None


def test_not_identifiable_when_flag_false():
    out = evaluate_non_inferiority({"fpr": 0.02}, {"fpr": 0.01}, margin={"abs": 0.01},
                                   identifiability_ok=False)
    assert out["status"] == "NOT_IDENTIFIABLE"


def test_absolute_margin_pass_and_fail():
    margin = {"abs": 0.01}
    ok = evaluate_non_inferiority({"fpr": 0.015}, {"fpr": 0.01}, margin=margin)
    assert ok["status"] == "PASS" and ok["checks"]["abs"] is True
    bad = evaluate_non_inferiority({"fpr": 0.03}, {"fpr": 0.01}, margin=margin)
    assert bad["status"] == "FAIL" and bad["checks"]["abs"] is False


def test_relative_margin_is_unstable_at_low_fpr():
    # same absolute difference, very different relative ratios
    lo = evaluate_non_inferiority({"fpr": 0.0006}, {"fpr": 0.0001}, margin={"rel": 2.0})
    hi = evaluate_non_inferiority({"fpr": 0.02}, {"fpr": 0.01}, margin={"rel": 2.0})
    assert lo["relative_ratio"] > 5
    assert hi["relative_ratio"] == pytest.approx(2.0, rel=1e-6)


def test_block_max_margin_requires_block_data():
    out = evaluate_non_inferiority(
        {"fpr": 0.02, "per_block_fpr": [0.01, 0.05]},
        {"fpr": 0.01, "per_block_fpr": [0.01, 0.02]},
        margin={"block_max": 0.02},
    )
    assert out["block_max_delta"] == pytest.approx(0.03)
    assert out["checks"]["block_max"] is False


def test_joint_decision_matrix():
    assert classify_decision(True, True)["code"] == "A"
    assert classify_decision(True, False)["code"] == "B"
    assert classify_decision(False, True)["code"] == "C"
    assert classify_decision(False, False)["code"] == "D"
    assert classify_decision(True, None)["code"] == "E"


# ------------------------------------------------------------------ R5
def test_parameter_counts():
    assert a2_parameter_count(10, 16) == 160
    assert ridge_var_parameter_count(10, 16) == 10 * 10 * 16 + 10
    assert estimator_parameter_count("pearson", 10) == 0
    assert estimator_parameter_count("ridge_var", 10, 16) == ridge_var_parameter_count(10, 16)
    assert estimator_parameter_count("unknown", 10) is None


def test_effective_dof():
    assert effective_dof("pearson", 5) == 10
    assert effective_dof("partial_correlation", 5) == 10
    assert effective_dof("ridge_var", 5, 2) == 5 * 5 * 2 + 5


def test_capacity_profile_reports_four_dimensions():
    prof = capacity_profile("pearson", 5, 100, 128, 5000)
    assert prof["parameter_count"] == 0
    assert prof["effective_dof"] == 10
    assert prof["compute_proxy"] == 100
    assert prof["input_information"]["window_steps"] == 128
    assert prof["wall_clock"] == "PENDING_AUTHORISED_EXPERIMENT"


def test_match_capacity_closed_form_estimator_not_parameter_matched():
    out = match_capacity("pearson", 10)
    assert out["verdict"] == "MATCHED_BY_DOF_AND_COMPUTE_ONLY"
    assert out["b2_parameter_count"] == 0
    assert "estimator-family differences" in out["cannot_exclude"]


def test_match_capacity_ridge_var_needs_widening():
    out = match_capacity("ridge_var", 10, lags=16)
    assert out["b2_parameter_count"] > out["a2_parameter_count"]
    assert out["verdict"] in ("PARAMETER_MATCH_POSSIBLE", "A2_ALREADY_MATCHED")
