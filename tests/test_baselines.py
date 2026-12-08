"""Every baseline must satisfy the unified interface contract and the causality probes."""
from __future__ import annotations

import numpy as np
import pytest

from src.baselines.base import make_causal_windows, make_history_windows
from src.baselines.registry import REGISTRY, build_baseline, describe_registry, list_baselines

TINY = {
    "ae": dict(window=4, hidden=[8], latent=2, epochs=1, batch_size=64, lr=0.01),
    "lstm_pred": dict(window=4, hidden=8, num_layers=1, epochs=1, batch_size=64, lr=0.01),
    "var": dict(lags=2),
    "statistical": dict(method="ewma", ewma_lambda=0.3),
    "graph_residual": dict(top_k=2),
}
CAUSAL = ["ae", "lstm_pred", "var", "statistical", "graph_residual"]


@pytest.fixture()
def series():
    rng = np.random.default_rng(3)
    X = rng.normal(size=(300, 4)).astype(np.float32)
    X[50:55] += 6.0  # inject a clear anomaly
    return X


def test_registry_lists_expected_baselines():
    names = list_baselines()
    for expected in ["ae", "lstm_pred", "var", "statistical", "graph_residual", "pypots"]:
        assert expected in names


def test_registry_describe():
    desc = describe_registry()
    assert set(desc) == set(REGISTRY)
    assert desc["ae"]["supports_gpu"] is True
    assert desc["var"]["supports_gpu"] is False


def test_unknown_baseline_raises():
    with pytest.raises(KeyError):
        build_baseline("does_not_exist", {}, device="cpu")


@pytest.mark.parametrize("name", CAUSAL)
def test_interface_contract(name, series):
    model = build_baseline(name, TINY[name], device="cpu", seed=42)
    model.fit(series[:200])
    scores = model.score(series)
    assert isinstance(scores, np.ndarray)
    assert scores.shape == (len(series),)
    assert np.isfinite(scores).all()
    assert np.std(scores) > 0


@pytest.mark.parametrize("name", CAUSAL)
def test_prefix_invariance(name, series):
    model = build_baseline(name, TINY[name], device="cpu", seed=42)
    model.fit(series[:200])
    full = model.score(series[:120])
    prefix = model.score(series[:60])
    assert np.allclose(full[:60], prefix, rtol=1e-5, atol=1e-6)


@pytest.mark.parametrize("name", CAUSAL)
def test_future_perturbation_does_not_leak_backwards(name, series):
    model = build_baseline(name, TINY[name], device="cpu", seed=42)
    model.fit(series[:200])
    base = series[:120].copy()
    pert = base.copy()
    pert[60:] += 100.0
    s_base = model.score(base)
    s_pert = model.score(pert)
    assert np.allclose(s_base[:60], s_pert[:60], rtol=1e-5, atol=1e-6)


@pytest.mark.parametrize("name", ["var", "statistical", "graph_residual"])
def test_deterministic_models_repeat_exactly(name, series):
    m1 = build_baseline(name, TINY[name], device="cpu", seed=1)
    m2 = build_baseline(name, TINY[name], device="cpu", seed=999)
    m1.fit(series[:200]); m2.fit(series[:200])
    assert np.allclose(m1.score(series), m2.score(series))  # seed must not matter


@pytest.mark.parametrize("name", ["var", "statistical", "graph_residual", "ae"])
def test_save_load_roundtrip(name, series, tmp_path):
    model = build_baseline(name, TINY[name], device="cpu", seed=42)
    model.fit(series[:200])
    before = model.score(series[:120])
    path = model.save(tmp_path / f"{name}.pkl")
    fresh = build_baseline(name, TINY[name], device="cpu", seed=42)
    fresh.load(path)
    after = fresh.score(series[:120])
    assert np.allclose(before, after, rtol=1e-6, atol=1e-8)


def test_causal_window_helper_shapes():
    X = np.arange(20, dtype=np.float32).reshape(10, 2)
    w = make_causal_windows(X, 4)
    assert w.shape == (10, 4, 2)
    assert np.allclose(w[0][-1], X[0])   # window ends at t
    assert np.allclose(w[5][-1], X[5])


def test_history_window_helper_is_strictly_past():
    X = np.arange(20, dtype=np.float32).reshape(10, 2)
    h = make_history_windows(X, 3)
    assert h.shape == (10, 3, 2)
    assert np.allclose(h[5][-1], X[4])  # last element is x_{t-1}
    assert not np.allclose(h[5][-1], X[5])


def test_gpu_request_without_cuda_raises():
    import torch

    if torch.cuda.is_available():
        pytest.skip("CUDA is available; fallback guard cannot trigger")
    from src.baselines.base import get_torch_device

    with pytest.raises(Exception):
        get_torch_device("cuda")
