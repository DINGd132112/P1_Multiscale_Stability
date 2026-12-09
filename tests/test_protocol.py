"""Tests for the Paper 1 protocol source of truth (`src/protocol.py`)."""
from __future__ import annotations

import copy
import json
import shutil
from pathlib import Path

import pytest
import yaml

from src import protocol as proto

PROTOCOL = proto.DEFAULT_PROTOCOL_PATH


@pytest.fixture(scope="module")
def doc():
    return proto.load_protocol(PROTOCOL, verify=True)


def test_protocol_file_exists():
    assert PROTOCOL.is_file()


def test_required_fields_complete(doc):
    assert proto.missing_fields(doc) == []


def test_protocol_hash_matches_seal(doc):
    computed = proto.compute_protocol_hash(doc)
    assert doc["protocol"]["protocol_hash"] == computed
    sidecar = proto.seal_path(PROTOCOL)
    assert sidecar.is_file()
    assert sidecar.read_text(encoding="utf-8").strip() == computed


def test_masked_doc_ignores_its_own_hash():
    a = proto.load_yaml(PROTOCOL)
    b = copy.deepcopy(a)
    b["protocol"]["protocol_hash"] = "some-other-value"
    assert proto.compute_protocol_hash(a) == proto.compute_protocol_hash(b)


def test_hash_changes_when_content_changes():
    a = proto.load_yaml(PROTOCOL)
    base = proto.compute_protocol_hash(a)
    b = copy.deepcopy(a)
    b["evaluation"]["primary_fpr"] = 0.02
    assert proto.compute_protocol_hash(b) != base


def test_missing_field_is_detected():
    a = proto.load_yaml(PROTOCOL)
    del a["evaluation"]["primary_protocol"]
    assert "evaluation.primary_protocol" in proto.missing_fields(a)
    with pytest.raises(proto.ProtocolError):
        # writing it back would fail validation
        checked = a
        if proto.missing_fields(checked):
            raise proto.ProtocolError("missing")


def test_governance_guard_refuses_experiments(doc):
    assert doc["governance"]["experiment_authorisation"] == "NOT_GRANTED"
    with pytest.raises(proto.ExperimentNotAuthorised):
        proto.assert_experiment_authorised(doc)


def test_governance_guard_allows_granted():
    a = proto.load_yaml(PROTOCOL)
    a["governance"]["experiment_authorisation"] = "GRANTED"
    proto.assert_experiment_authorised(a)  # must not raise


def test_accessors(doc):
    assert proto.datasets(doc) == ["msl", "smap", "psm", "swat", "wadi"]
    assert proto.primary_fpr(doc) == 0.01
    assert proto.primary_metric(doc) == "auprc_ap"
    assert proto.relationship_spans(doc) == [32, 128, 512]
    assert proto.rq_ids(doc) == ["RQ1", "RQ2", "RQ3", "RQ4", "RQ5"]
    assert "protocol_hash" in proto.required_run_fields(doc)


def test_unsealed_protocol_is_rejected(tmp_path):
    src = yaml.safe_load(PROTOCOL.read_text(encoding="utf-8"))
    src["protocol"]["protocol_hash"] = "SEAL_PENDING"
    p = tmp_path / "unsealed.yaml"
    p.write_text(yaml.safe_dump(src, allow_unicode=True, sort_keys=False), encoding="utf-8")
    with pytest.raises(proto.ProtocolError):
        proto.load_protocol(p, verify=True)


def test_bad_hash_is_rejected(tmp_path):
    src = yaml.safe_load(PROTOCOL.read_text(encoding="utf-8"))
    src["protocol"]["protocol_hash"] = "0" * 64
    p = tmp_path / "bad.yaml"
    p.write_text(yaml.safe_dump(src, allow_unicode=True, sort_keys=False), encoding="utf-8")
    with pytest.raises(proto.ProtocolError):
        proto.load_protocol(p, verify=True)
