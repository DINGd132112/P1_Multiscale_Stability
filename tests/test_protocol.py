"""Tests for the revised Paper 1 protocol source of truth (`src/protocol.py`)."""
from __future__ import annotations

import copy

import pytest
import yaml

from src import protocol as proto

PROTOCOL = proto.DEFAULT_PROTOCOL_PATH


@pytest.fixture(scope="module")
def doc():
    return proto.load_protocol(PROTOCOL, verify=True)


def test_protocol_file_exists():
    assert PROTOCOL.is_file()


def test_revision_version_and_status(doc):
    assert doc["protocol"]["protocol_version"].startswith("p1-nrs-prereg-v1.3")
    assert doc["protocol"]["status"].startswith("REVISION")
    assert doc["protocol"]["seal_status"] == "DEFERRED_PENDING_REVIEW"
    assert doc["protocol"]["supersedes"] == "p1-nrs-prereg-v1.2.0"


def test_required_fields_complete(doc):
    assert proto.missing_fields(doc) == []


def test_hash_record_uses_revision_path_for_revision_status(doc):
    path = proto.hash_record_path(doc, PROTOCOL)
    assert path == proto.revision_path(PROTOCOL)
    assert path.is_file()
    assert path.read_text(encoding="utf-8").strip() == proto.compute_protocol_hash(doc)


def test_seal_path_used_when_frozen():
    a = proto.load_yaml(PROTOCOL)
    a["protocol"]["status"] = "FROZEN_PENDING_REVIEW"
    assert proto.hash_record_path(a, PROTOCOL) == proto.seal_path(PROTOCOL)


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
    assert proto.span_grid(doc) == [32, 128, 512]
    assert proto.rq2_window(doc) == 128
    assert proto.rq_ids(doc) == ["RQ1", "RQ2", "RQ3", "RQ4", "RQ5"]
    assert set(proto.groups(doc)) == {"A1", "A2", "A_cap", "B1", "B2", "C1", "C2", "D", "E"}
    assert proto.h2_conditions(doc) == ["H2-A", "H2-D", "H2-E", "H2-CAP"]
    assert len(proto.primary_comparisons(doc)) == 4
    assert set(proto.block_lengths(doc)) == set(proto.datasets(doc))
    assert proto.event_config(doc)["point_adjust"] is False
    assert "protocol_hash" in proto.required_run_fields(doc)


def test_three_anomaly_layers_are_distinct(doc):
    layers = doc["research"]["anomaly_layers"]
    assert set(layers) == {"marginal", "conditional_response", "relational"}
    assert "NOT RELATIONAL" in layers["conditional_response"]["explicit_warning"].upper()
    assert "must not use" in layers["relational"]["input_scope"].lower()


def test_unsealed_protocol_is_rejected(tmp_path):
    src = yaml.safe_load(PROTOCOL.read_text(encoding="utf-8"))
    src["protocol"]["protocol_hash"] = "REVISION_HASH_PENDING"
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


def test_verify_false_skips_record_check(tmp_path):
    src = yaml.safe_load(PROTOCOL.read_text(encoding="utf-8"))
    src["protocol"]["protocol_hash"] = "0" * 64
    p = tmp_path / "noverify.yaml"
    p.write_text(yaml.safe_dump(src, allow_unicode=True, sort_keys=False), encoding="utf-8")
    assert proto.load_protocol(p, verify=False)["protocol"]["protocol_hash"] == "0" * 64
