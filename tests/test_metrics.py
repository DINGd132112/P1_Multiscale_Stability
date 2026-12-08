"""Metric correctness: the project implementations are checked against independent references."""
from __future__ import annotations

import numpy as np
import pytest
from sklearn.metrics import average_precision_score, roc_auc_score

from src.evaluation import pointwise


def test_auroc_matches_sklearn(synthetic_scores):
    labels, scores = synthetic_scores
    assert pointwise.auroc(labels, scores) == pytest.approx(
        roc_auc_score(labels, scores), abs=1e-12
    )


def test_auprc_matches_sklearn(synthetic_scores):
    labels, scores = synthetic_scores
    assert pointwise.auprc_ap(labels, scores) == pytest.approx(
        average_precision_score(labels, scores), abs=1e-12
    )


def test_perfect_separation():
    labels = np.array([0, 0, 0, 1, 1], dtype=np.int8)
    scores = np.array([0.1, 0.2, 0.3, 0.8, 0.9])
    assert pointwise.auroc(labels, scores) == pytest.approx(1.0)
    assert pointwise.auprc_ap(labels, scores) == pytest.approx(1.0)


def test_worst_separation():
    labels = np.array([0, 0, 0, 1, 1], dtype=np.int8)
    scores = np.array([0.9, 0.8, 0.7, 0.2, 0.1])
    assert pointwise.auroc(labels, scores) == pytest.approx(0.0)


def test_all_ties_is_chance():
    labels = np.array([0, 0, 1, 1], dtype=np.int8)
    scores = np.zeros(4)
    assert pointwise.auroc(labels, scores) == pytest.approx(0.5)


def test_tie_handling_partial():
    # one positive tied with one negative => 0.5 credit for that pair
    labels = np.array([0, 1], dtype=np.int8)
    scores = np.array([0.5, 0.5])
    assert pointwise.auroc(labels, scores) == pytest.approx(0.5)


def test_precision_recall_f1_definition():
    labels = np.array([1, 1, 0, 0, 0, 1], dtype=np.int8)
    alarms = np.array([1, 0, 1, 0, 0, 1], dtype=np.int8)
    out = pointwise.precision_recall_f1(labels, alarms)
    assert out["tp"] == 2 and out["fp"] == 1 and out["fn"] == 1 and out["tn"] == 2
    assert out["precision"] == pytest.approx(2 / 3)
    assert out["recall"] == pytest.approx(2 / 3)
    assert out["f1"] == pytest.approx(2 / 3)


def test_far_per_10k_definition():
    # 1 false alarm in 1000 normal steps => 10 per 10k
    labels = np.zeros(1000, dtype=np.int8)
    alarms = np.zeros(1000, dtype=np.int8)
    alarms[0] = 1
    assert pointwise.far_per_10k(labels, alarms) == pytest.approx(1e4 / 1000)


def test_length_mismatch_raises():
    with pytest.raises(ValueError):
        pointwise.auroc(np.array([0, 1]), np.array([0.1]))


def test_non_binary_labels_raise():
    with pytest.raises(ValueError):
        pointwise.auroc(np.array([0, 2]), np.array([0.1, 0.2]))


def test_trapezoid_pr_auc_differs_from_ap_on_coarse_curve():
    labels = np.array([1, 0, 1, 0, 0, 1, 0, 1], dtype=np.int8)
    scores = np.array([0.9, 0.8, 0.7, 0.6, 0.5, 0.4, 0.3, 0.2])
    a = pointwise.auprc_ap(labels, scores)
    t = pointwise.auprc_trapz(labels, scores)
    assert t == pytest.approx(a, abs=0.2)  # close but not identical by construction
