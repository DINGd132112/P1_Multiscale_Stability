"""SHA-256 helpers used for data versioning."""
from __future__ import annotations

import numpy as np

from src.common import hashing


def test_sha256_text_known_value():
    # SHA-256("abc") — standard reference value
    assert hashing.sha256_text("abc") == (
        "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
    )


def test_sha256_file_matches_bytes(tmp_path):
    p = tmp_path / "f.bin"
    p.write_bytes(b"hello world")
    assert hashing.sha256_file(p) == hashing.sha256_text("hello world")


def test_sha256_array_stable():
    a = np.arange(100, dtype=np.float32).reshape(10, 10)
    b = a.copy()
    assert hashing.sha256_array(a) == hashing.sha256_array(b)
    c = a.copy()
    c[0, 0] += 1
    assert hashing.sha256_array(a) != hashing.sha256_array(c)


def test_sha256_array_sensitive_to_dtype():
    a = np.zeros(5, dtype=np.float32)
    b = np.zeros(5, dtype=np.float64)
    assert hashing.sha256_array(a) != hashing.sha256_array(b)


def test_duplicate_groups():
    records = [
        {"path": "a", "sha256": "x"},
        {"path": "b", "sha256": "x"},
        {"path": "c", "sha256": "y"},
    ]
    groups = hashing.find_duplicate_hashes(records)
    assert groups == {"x": ["a", "b"]}


def test_file_record_fields(tmp_path):
    p = tmp_path / "x.csv"
    p.write_text("a,b\n1,2\n", encoding="utf-8")
    rec = hashing.file_record(p)
    assert rec["name"] == "x.csv"
    assert rec["size_bytes"] == p.stat().st_size
    assert len(rec["sha256"]) == 64
