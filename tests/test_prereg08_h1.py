"""PREREG-08 H1 tests: frozen statistic on the protocol Fit, explicit shift table."""
from __future__ import annotations

import numpy as np
import pytest

from src.relationships import PearsonCorrelation
from src.relationships.stability import (
    PROTOCOL_H1_N_PERMUTATIONS, PROTOCOL_H1_SEED, block_slices, circular_shift_null,
    h1_block_len, h1_shift_range, h1_shift_table,
)


def tiny_fit(seed: int = 0, n: int = 1000, p: int = 4) -> np.ndarray:
    rng = np.random.default_rng(seed)
    base = rng.normal(size=(n, 1))
    return np.hstack([base + 0.3 * rng.normal(size=(n, 1)) for _ in range(p)])


def test_frozen_h1_constants():
    assert PROTOCOL_H1_N_PERMUTATIONS == 5000
    assert PROTOCOL_H1_SEED == 2027


def test_shift_table_matches_serial_rng_first_permutation():
    X = tiny_fit()
    n, p = X.shape
    block_len = h1_block_len(n, 10)
    table = h1_shift_table(n, p, block_len=block_len, n_permutations=3)
    with np.errstate(invalid="ignore", divide="ignore"):
        null = circular_shift_null(X, PearsonCorrelation(), block_len=block_len,
                                   n_permutations=3, seed=2027)
    assert [int(v) for v in null["shifts_first_rep"]] == [int(v) for v in table[0]]


def test_shift_range_and_floor_blocks():
    n = 470743
    block_len = h1_block_len(n, 10)
    assert block_len == 47074
    lo, hi = h1_shift_range(n, block_len)
    assert lo == 47074 and hi == 423669
    slices = block_slices(n, 10)
    assert len(slices) == 10
    assert sum(b - a for a, b in slices) == n
    assert slices[0][0] == 0 and slices[-1][1] == n


def test_shift_table_draw_range_and_shape():
    table = h1_shift_table(706114, 127, block_len=70611, n_permutations=5)
    lo, hi = h1_shift_range(706114, 70611)
    assert table.shape == (5, 127)
    assert int(table.min()) >= lo and int(table.max()) <= hi


def test_h1_input_length_is_protocol_fit_for_saved_records():
    """If PREREG-08 H1 records exist, each n_fit must equal the protocol Fit."""
    import json
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    target = {"swat": 426060, "psm": 119233, "msl": 52485, "smap": 121665, "wadi": 706114}
    found = 0
    for path in sorted((root / "results/prereg08/h1").glob("*/h1.json")):
        payload = json.loads(path.read_text(encoding="utf-8"))
        ds = payload.get("dataset")
        assert payload.get("split_id") == "FB_v1.1_90_10"
        assert payload.get("n_fit") == target[ds]
        assert payload.get("test_accessed") is False
        assert payload.get("input_fit_sha256")
        assert payload.get("shift_table_sha256")
        found += 1
    if found == 0:
        pytest.skip("PREREG-08 H1 records not generated yet")
