"""Fusion/diagnostics tests for the PREREG-06 training pipeline."""
from __future__ import annotations

import numpy as np
import pytest

from src.training.pipeline import EqualRankFusion, diagnostic_block, _series_stats


def test_equal_rank_fusion_is_monotone_and_bounded():
    rng = np.random.default_rng(0)
    calib = [rng.normal(size=2000), rng.gamma(2.0, size=2000)]
    fus = EqualRankFusion().fit(calib)
    val = [rng.normal(size=500), rng.gamma(2.0, size=500)]
    out = fus.score(val)
    assert np.isfinite(out).all()
    assert out.min() >= 0.0 and out.max() <= 1.0
    # a larger component score cannot reduce the fused score
    bumped = [val[0] + 1.0, val[1]]
    out2 = fus.score(bumped)
    assert np.all(out2 >= out - 1e-12)


def test_fusion_requires_fitted_state():
    with pytest.raises(RuntimeError):
        EqualRankFusion().score([np.zeros(5)])


def test_series_stats_and_diagnostics():
    rng = np.random.default_rng(1)
    calib = rng.normal(size=3000)
    val = rng.normal(size=1000) + 0.5
    stats = _series_stats(val)
    assert stats["n_finite"] == 1000
    diag = diagnostic_block(val, calib)
    assert diag["ks_calib_vs_val"] is not None
    assert 0.0 <= diag["ks_calib_vs_val"] <= 1.0
    assert set(diag["calib_thresholds"]) == {
        "alpha_0.001", "alpha_0.005", "alpha_0.01", "alpha_0.02", "alpha_0.05"}
    assert diag["val_labeled_metrics"]["status"] == "NOT_AVAILABLE"


def test_nan_series_handled():
    s = np.full(100, np.nan)
    stats = _series_stats(s)
    assert stats["n_finite"] == 0
