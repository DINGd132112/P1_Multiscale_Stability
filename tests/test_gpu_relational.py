"""GPU relational-scoring numerical tests (PREREG-06).

GPU tests are skipped when CUDA is unavailable; the CPU-only checks still verify validation
behaviour so the suite stays runnable on any machine.
"""
from __future__ import annotations

import numpy as np
import pytest

from src.relationships import PearsonCorrelation
from src.scoring.relational import RelationalStructureScorer
from src.training.gpu_relational import gpu_available, relational_scores


def _data(n=600, p=6, seed=0):
    rng = np.random.default_rng(seed)
    X = rng.normal(size=(n, p))
    for j in range(1, p):
        X[:, j] = 0.5 * X[:, 0] + 0.5 * X[:, j]
    X[100:105, 2] += 40.0  # outliers to exercise numerical stability
    return X


def _reference(X):
    est = PearsonCorrelation().fit(X)
    return est.estimate(X).matrix


def test_gpu_cpu_equivalence():
    if not gpu_available():
        pytest.skip("CUDA not available")
    X = _data()
    ref = _reference(X)
    gpu = relational_scores(X, ref, 32)["scores"]
    scorer = RelationalStructureScorer(PearsonCorrelation(), window=32)
    scorer._reference = ref
    scorer._kind = "undirected"
    cpu = scorer.score(X)
    fin = np.isfinite(gpu) & np.isfinite(cpu)
    assert fin.sum() > 100
    assert float(np.max(np.abs(gpu[fin] - cpu[fin]))) < 1e-4


def test_window_larger_than_series_returns_nan():
    X = _data(n=50)
    ref = _reference(_data(n=200))
    out = relational_scores(X, ref, 128, device="cpu")
    assert out["n_windows"] == 0
    assert np.isnan(out["scores"]).all()


def test_unsupported_metric_and_estimator_rejected():
    X = _data(n=200)
    ref = _reference(X)
    with pytest.raises(ValueError):
        relational_scores(X, ref, 32, metric="jaccard")
    with pytest.raises(ValueError):
        relational_scores(X, ref, 32, estimator="R-PC")


def test_cuda_request_without_cuda_raises_when_unavailable(monkeypatch):
    import src.training.gpu_relational as gr

    monkeypatch.setattr(gr, "gpu_available", lambda: False)
    X = _data(n=200)
    ref = _reference(X)
    with pytest.raises(RuntimeError):
        relational_scores(X, ref, 32, device="cuda")
