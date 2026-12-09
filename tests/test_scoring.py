"""Tests for the three scoring layers, rank fusion and threshold calibration.

Synthetic fixtures verify code semantics only (especially the level distinction between
marginal / conditional / relational); they are not research evidence.
"""
from __future__ import annotations

import inspect

import numpy as np
import pytest

from src.relationships import PartialCorrelation, PearsonCorrelation
from src.scoring import (
    ConditionalResidualScorer,
    RankFusion,
    RelationalStructureScorer,
    UnivariateARScorer,
    ZScoreScorer,
    calibrate_bundle,
    threshold_at_fpr_linear,
)


# ------------------------------------------------------------------ interface contract
def test_scorers_declare_levels():
    assert ZScoreScorer().level == "marginal"
    assert UnivariateARScorer().level == "marginal"
    assert ConditionalResidualScorer().level == "conditional"
    assert RelationalStructureScorer(PearsonCorrelation(), window=10).level == "relational"


def test_score_api_has_no_label_argument():
    for cls in (ZScoreScorer, UnivariateARScorer, ConditionalResidualScorer):
        sig = inspect.signature(cls.score)
        assert "label" not in " ".join(sig.parameters).lower()


# ------------------------------------------------------------------ A group
def test_zscore_matches_definition():
    rng = np.random.default_rng(0)
    X = rng.normal(size=(500, 3)) * 2 + 5
    sc = ZScoreScorer().fit(X)
    s = sc.score(X)
    mu, sd = X.mean(axis=0), X.std(axis=0)
    expected = np.max(np.abs((X - mu) / sd), axis=1)
    assert np.allclose(s, expected)


def test_univariate_ar_flags_deviation_and_nans_warmup():
    rng = np.random.default_rng(1)
    n = 600
    y = np.zeros(n)
    for t in range(1, n):
        y[t] = 0.9 * y[t - 1] + rng.normal(scale=0.1)
    X = y.reshape(-1, 1)
    sc = UnivariateARScorer(lags=8).fit(X)
    s = sc.score(X)
    assert np.isnan(s[:8]).all()
    Xa = X.copy()
    Xa[300, 0] += 10.0
    sa = sc.score(Xa)
    assert sa[300] > np.nanquantile(sa, 0.99)


# ------------------------------------------------------------------ B1 conditional vs A marginal
def test_layered_scorers_are_distinct_and_causal():
    """A joint jump of x0 and x1 is flagged by both the marginal and the conditional scorer
    (the conditional model conditions on *lagged* history, so a joint contemporaneous jump does
    contradict the past).  The relational scorer is scale-invariant, which is what distinguishes a
    structure-based score from a level-based one."""
    rng = np.random.default_rng(2)
    n = 800
    x0 = rng.normal(size=n)
    x1 = 2.0 * x0 + rng.normal(scale=0.05, size=n)
    X = np.column_stack([x0, x1])
    marg = ZScoreScorer().fit(X)
    cond = ConditionalResidualScorer(lags=8, alpha=1e-6).fit(X)
    idx = int(np.argmax(np.abs(x0)))
    Xa = X.copy()
    Xa[idx] = Xa[idx] * 8.0
    m = marg.score(Xa)
    c = cond.score(Xa)
    assert m[idx] > np.nanquantile(m, 0.99)
    assert c[idx] > np.nanquantile(c, 0.99)

    rel = RelationalStructureScorer(PartialCorrelation(shrinkage=0.05), window=60).fit(X[:300])
    s1 = rel.score(X)
    s2 = rel.score(X * 7.0)  # global scale leaves the correlation structure unchanged
    assert np.nanmax(np.abs(s1 - s2)) < 1e-8


# ------------------------------------------------------------------ B2 relational
def test_relational_score_rises_when_relation_breaks():
    rng = np.random.default_rng(3)
    n = 500
    x0 = rng.normal(size=n)
    x1 = x0 + rng.normal(scale=0.2, size=n)
    X = np.column_stack([x0, x1])
    sc = RelationalStructureScorer(PartialCorrelation(shrinkage=0.05), window=60,
                                   metric="frobenius").fit(X[:300])
    s = sc.score(X)
    assert np.isnan(s[:59]).all()
    assert np.isfinite(s[59:]).all()
    # break the relation for the last 100 steps
    Xb = X.copy()
    Xb[400:, 1] = rng.normal(size=100) * 5.0
    sb = sc.score(Xb)
    assert np.nanmean(sb[420:]) > np.nanmean(s[:400])


def test_relational_requires_fit():
    with pytest.raises(RuntimeError):
        RelationalStructureScorer(PearsonCorrelation(), window=20).score(np.zeros((50, 2)))


# ------------------------------------------------------------------ fusion
def test_rank_fusion_is_frozen_on_calibration():
    rng = np.random.default_rng(4)
    calib_a, calib_b = rng.normal(size=300), rng.normal(size=300)
    fusion = RankFusion().fit(calib_a, calib_b)
    a = np.array([0.0, 1.0, 5.0])
    b = np.array([0.0, 1.0, 5.0])
    s = fusion.score(a, b)
    assert s.shape == a.shape
    assert ((s >= 0) & (s <= 1)).all()
    assert s[0] < s[1] < s[2]
    # the frozen mapping is deterministic and depends only on the calibration ECDF
    s2 = fusion.score(a, b)
    assert np.allclose(s, s2)
    other = RankFusion().fit(calib_a * 10, calib_b * 10)
    assert not np.allclose(other.score(a, b), s)


# ------------------------------------------------------------------ thresholds
def test_linear_threshold_matches_numpy():
    rng = np.random.default_rng(5)
    c = rng.normal(size=1000)
    assert threshold_at_fpr_linear(c, 0.01) == pytest.approx(
        float(np.quantile(c, 0.99, method="linear")))


def test_calibrate_bundle_keys():
    c = np.linspace(0, 1, 1000)
    bundle = calibrate_bundle(c, [0.01, 0.05])
    assert set(bundle) == {"fpr_0.01", "fpr_0.05"}
    assert bundle["fpr_0.05"]["threshold"] < bundle["fpr_0.01"]["threshold"]


def test_threshold_rejects_invalid_fpr():
    with pytest.raises(ValueError):
        threshold_at_fpr_linear(np.arange(10.0), 0.0)
