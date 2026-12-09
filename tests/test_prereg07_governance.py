"""PREREG-07 governance/provenance tests."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from src.protocol import get, load_protocol
from src.training.governance import (
    SplitAccessForbidden,
    assert_training_scope,
    load_training_scope,
    request_test_data,
)

ROOT = Path(__file__).resolve().parents[1]
P7 = ROOT / "results" / "prereg07"


def test_scope_covers_five_datasets_for_prereg07():
    scope = load_training_scope()
    # the five-dataset training scope introduced by PREREG-07 carries forward into PREREG-08
    assert scope["task"] in ("P1-NRS-PREREG-07", "P1-NRS-PREREG-08")
    assert set(scope["allowed_datasets"]) == {"swat", "psm", "msl", "smap", "wadi"}
    assert scope["test_access"] is False
    assert scope["protocol_hash"] == "ea2a57f397c72a48b46d0695a7439dd4524d1a175b8aeb5afe3c9628918bf701"


def test_formal_scope_still_forbidden():
    with pytest.raises(Exception):
        assert_training_scope("FORMAL_EXPERIMENT")
    with pytest.raises(SplitAccessForbidden):
        request_test_data()


def test_governance_flags_unchanged():
    doc = load_protocol(verify=True)
    assert get(doc, "governance.experiment_authorisation") == "NOT_GRANTED"
    assert get(doc, "protocol.seal_status") == "DEFERRED_PENDING_REVIEW"
    assert get(doc, "evaluation.fpr_non_inferiority.status") == "BLOCKED_PENDING_OWNER_DECISION"
    assert get(doc, "evaluation.fpr_non_inferiority.margin") is None


def test_provenance_current_hash_matches_protocol():
    p = P7 / "protocol_provenance.json"
    if not p.is_file():
        pytest.skip("provenance not generated yet")
    prov = json.loads(p.read_text(encoding="utf-8"))
    doc = load_protocol(verify=True)
    assert prov["current_protocol"]["hash"] == get(doc, "protocol.protocol_hash")


def test_final_freeze_fingerprint_matches_decision():
    p = P7 / "final_freeze_fingerprint.json"
    if not p.is_file():
        pytest.skip("fingerprint not generated yet")
    f = json.loads(p.read_text(encoding="utf-8"))
    assert f["sha256"].lower() == "f90fff26f9e0058af432e2a9db3b6ceb53b8bb0825b2f3e2ff652cdfb07087ab"
    assert f["p1_modified"] is False
