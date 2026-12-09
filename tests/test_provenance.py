"""Tests for the provenance records (`src/provenance.py`)."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from src import provenance as prov
from src.protocol import load_protocol, required_run_fields

PROTOCOL = Path("configs/protocol/paper1_prereg_v1.yaml")


@pytest.fixture(scope="module")
def fields():
    return required_run_fields(load_protocol(PROTOCOL, verify=True))


@pytest.fixture()
def complete_record():
    return {
        "protocol_version": "p1-nrs-prereg-v1.0.0",
        "protocol_hash": "a" * 64,
        "git_commit": "deadbeef",
        "data_fingerprint": "b" * 64,
        "config_hash": "0123456789abcdef",
        "seed": 42,
        "dataset": "msl",
        "split_id": "FB_v1.1_90_10",
        "fit_rows": 52485,
        "calibration_rows": 5832,
        "test_rows": 73729,
        "device": "cuda",
        "torch_version": "2.7.0",
        "cuda_version": "12.8",
        "started_utc": "2026-12-10T00:00:00Z",
        "finished_utc": "2026-12-10T00:10:00Z",
        "status": "completed",
    }


def test_complete_record_passes(fields, complete_record):
    assert prov.validate_record(complete_record, fields) == []


def test_missing_field_detected(fields, complete_record):
    for key in ("protocol_hash", "data_fingerprint", "git_commit", "config_hash", "seed"):
        rec = dict(complete_record)
        rec.pop(key)
        problems = prov.validate_record(rec, fields)
        assert any(key in p for p in problems), (key, problems)


def test_invalid_status_and_seed(fields, complete_record):
    bad = dict(complete_record, status="done", seed="42")
    problems = prov.validate_record(bad, fields)
    assert any("status" in p for p in problems)
    assert any("seed" in p for p in problems)


def test_write_refuses_incomplete(tmp_path, fields, complete_record):
    rec = dict(complete_record)
    rec.pop("data_fingerprint")
    with pytest.raises(prov.IncompleteRecordError):
        prov.write_record(tmp_path, rec, fields, require_complete=True)


def test_write_persists_record(tmp_path, fields, complete_record):
    p = prov.write_record(tmp_path, dict(complete_record), fields)
    assert p.is_file()
    saved = json.loads(p.read_text(encoding="utf-8"))
    assert saved["run_id"]
    assert saved["dataset"] == "msl"


def test_ledger_detects_duplicates(tmp_path, complete_record):
    ledger = prov.RunLedger(tmp_path / "ledger.jsonl")
    assert ledger.append(complete_record) is True
    assert ledger.append(complete_record) is False
    assert ledger.append(complete_record, allow_duplicate=True) is True
    assert len(ledger.keys()) == 2


def test_ledger_distinguishes_seeds(tmp_path, complete_record):
    ledger = prov.RunLedger(tmp_path / "ledger.jsonl")
    a = dict(complete_record)
    b = dict(complete_record, seed=43)
    assert ledger.append(a) is True
    assert ledger.append(b) is True


def test_config_hash_deterministic_and_order_independent():
    a = {"window": 32, "model": {"hidden": 64, "layers": 1}}
    b = {"model": {"layers": 1, "hidden": 64}, "window": 32}
    assert prov.config_hash(a) == prov.config_hash(b)
    assert prov.config_hash(a) != prov.config_hash({"window": 64, "model": a["model"]})


def test_dataset_fingerprint_stable_and_dataset_specific():
    msl = prov.dataset_fingerprint("msl")
    assert len(msl) == 64
    assert msl == prov.dataset_fingerprint("msl")
    assert msl != prov.dataset_fingerprint("psm")


def test_unknown_dataset_fingerprint_raises():
    with pytest.raises(prov.ProvenanceError):
        prov.dataset_fingerprint("not_a_dataset")


def test_environment_snapshot_has_required_keys():
    env = prov.environment_snapshot()
    for key in ("python", "platform", "git_commit", "torch_version", "cuda_version"):
        assert key in env
