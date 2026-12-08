"""Seed management must be reproducible and must not touch global state silently."""
from __future__ import annotations

import random

import numpy as np

from src.common.seeding import numpy_generator, set_global_seed


def test_same_seed_same_numbers():
    set_global_seed(7)
    a = np.random.rand(5)
    b = random.random()
    set_global_seed(7)
    a2 = np.random.rand(5)
    b2 = random.random()
    assert np.allclose(a, a2)
    assert b == b2


def test_different_seed_differs():
    set_global_seed(1)
    a = np.random.rand(5)
    set_global_seed(2)
    b = np.random.rand(5)
    assert not np.allclose(a, b)


def test_returns_applied_seeds():
    out = set_global_seed(123)
    assert out["python"] == 123 and out["numpy"] == 123
    assert "torch" in out


def test_numpy_generator_independent():
    g1 = numpy_generator(5)
    g2 = numpy_generator(5)
    assert np.allclose(g1.normal(size=3), g2.normal(size=3))
