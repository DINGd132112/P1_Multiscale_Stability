"""Tests for the A_cap capacity utilities (PREREG-03 R5, carried into v1.3).

The FPR non-inferiority statistical tests live in `test_noninferiority_bootstrap.py`; this file
only covers the four-dimension capacity audit.
"""
from __future__ import annotations

import pytest

from src.relationships.capacity import (
    a2_parameter_count,
    capacity_profile,
    dof_ratio,
    effective_dof,
    estimator_parameter_count,
    input_information,
    match_capacity,
    relationship_estimation_count,
    ridge_var_parameter_count,
)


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
    assert effective_dof("unknown", 5) is None


def test_capacity_profile_reports_four_dimensions():
    prof = capacity_profile("pearson", 5, 100, 128, 5000)
    assert prof["parameter_count"] == 0
    assert prof["effective_dof"] == 10
    assert prof["compute_proxy"] == 100
    assert prof["input_information"]["window_steps"] == 128
    assert prof["wall_clock"] == "PENDING_AUTHORISED_EXPERIMENT"


def test_compute_proxy_and_input_information():
    assert relationship_estimation_count(250, 12) == 250
    assert input_information(8, 128, 1000) == {"n_variables": 8, "window_steps": 128,
                                               "n_observations": 1000}


def test_match_capacity_closed_form_estimator_not_parameter_matched():
    out = match_capacity("pearson", 10)
    assert out["verdict"] == "MATCHED_BY_DOF_AND_COMPUTE_ONLY"
    assert out["b2_parameter_count"] == 0
    assert "estimator-family differences" in out["cannot_exclude"]


def test_match_capacity_ridge_var_needs_widening():
    out = match_capacity("ridge_var", 10, lags=16)
    assert out["b2_parameter_count"] > out["a2_parameter_count"]
    assert out["verdict"] in ("PARAMETER_MATCH_POSSIBLE", "A2_ALREADY_MATCHED")


def test_match_capacity_unknown_estimator():
    out = match_capacity("mystery_model", 10)
    assert out["verdict"] == "NOT_IDENTIFIABLE"


def test_dof_ratio():
    assert dof_ratio(160, 45) == pytest.approx(160 / 45)
    assert dof_ratio(None, 45) is None
