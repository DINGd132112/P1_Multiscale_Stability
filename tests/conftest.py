"""Shared pytest fixtures. Tests never touch the real datasets or the GPU."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


@pytest.fixture(scope="session")
def rng():
    return np.random.default_rng(20261209)


@pytest.fixture()
def synthetic_scores(rng):
    """2000 steps, ~5% anomalies, scores that separate the classes imperfectly."""
    n = 2000
    labels = np.zeros(n, dtype=np.int8)
    labels[[200, 201, 202, 800, 801, 802, 803, 1500]] = 1
    normal = rng.normal(0.0, 1.0, size=n)
    scores = normal.copy()
    scores[labels == 1] += rng.normal(3.0, 1.0, size=int(labels.sum()))
    return labels, scores


@pytest.fixture()
def synthetic_features(rng):
    """(1200, 6) series with two constant columns and a few injected NaNs."""
    n, d = 1200, 6
    X = rng.normal(size=(n, d))
    X[:, 4] = 1.0          # constant
    X[:, 5] = 0.0          # constant
    X[10:14, 1] = np.nan   # short natural gap
    return X
