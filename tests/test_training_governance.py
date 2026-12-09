"""Training-scope governance tests (PREREG-06)."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from src.protocol import ExperimentNotAuthorised, assert_experiment_authorised, load_protocol
from src.training.governance import (
    FORMAL_SCOPE,
    SplitAccessForbidden,
    TrainingDatasetView,
    TrainingScopeError,
    assert_run_is_training_only,
    assert_training_scope,
    load_training_scope,
    request_test_data,
    training_view,
)

ROOT = Path(__file__).resolve().parents[1]


class _FakeBundle:
    name = "msl"
    display_name = "MSL"
    columns = ["a", "b", "c"]
    X_fit = np.zeros((100, 3))
    X_val = np.zeros((20, 3))
    X_calib = np.zeros((20, 3))
    X_test = np.ones((10, 3))          # must never appear in the training view
    y_test = np.ones(10, dtype=int)
    d_in = 3

    class split:
        @staticmethod
        def as_dict():
            return {"fit": {"n_rows": 100}, "val": {"n_rows": 20},
                    "calib": {"n_rows": 20}, "test": {"n_rows": 10}}


def test_scope_file_grants_training_only():
    scope = load_training_scope()
    assert scope["status"] == "GRANTED_FOR_TRAINING_VALIDATION"
    assert scope["test_access"] is False
    assert "FORMAL_EXPERIMENT" in scope["forbidden_scopes"]
    assert set(scope["allowed_datasets"]) == {"swat", "psm", "msl", "smap", "wadi"}
    assert scope["task"] in ("P1-NRS-PREREG-07", "P1-NRS-PREREG-08")


def test_formal_scope_rejected():
    with pytest.raises(TrainingScopeError):
        assert_training_scope(FORMAL_SCOPE)
    with pytest.raises(TrainingScopeError):
        assert_training_scope("UNKNOWN_SCOPE")


def test_training_view_excludes_test_split():
    view = training_view(_FakeBundle(), "TRAINING_VALIDATION")
    assert isinstance(view, TrainingDatasetView)
    assert view.X_fit.shape == (100, 3) and view.X_val.shape == (20, 3)
    assert not hasattr(view, "X_test")
    assert not hasattr(view, "y_test")
    assert view.test_accessed is False


def test_request_test_data_raises():
    with pytest.raises(SplitAccessForbidden):
        request_test_data("msl")


def test_run_record_must_be_training_only():
    good = {"run_scope": "TRAINING_VALIDATION", "test_accessed": False,
            "experiment_authorisation": "NOT_GRANTED"}
    assert_run_is_training_only(good)
    for bad in (
        {"run_scope": "FORMAL_EXPERIMENT", "test_accessed": False,
         "experiment_authorisation": "NOT_GRANTED"},
        {"run_scope": "TRAINING_VALIDATION", "test_accessed": True,
         "experiment_authorisation": "NOT_GRANTED"},
        {"run_scope": "TRAINING_VALIDATION", "test_accessed": False,
         "experiment_authorisation": "GRANTED"},
    ):
        with pytest.raises(TrainingScopeError):
            assert_run_is_training_only(bad)


def test_formal_experiment_authorisation_unchanged():
    doc = load_protocol(verify=True)
    assert doc["governance"]["experiment_authorisation"] == "NOT_GRANTED"
    with pytest.raises(ExperimentNotAuthorised):
        assert_experiment_authorised(doc)
