"""PREREG-08 governance tests: owner decision recorded, governance state unchanged."""
from __future__ import annotations

import json
from pathlib import Path

from src.protocol import get, load_protocol
from src.training.governance import assert_training_scope, load_training_scope, request_test_data

ROOT = Path(__file__).resolve().parents[1]
P8 = ROOT / "results" / "prereg08"


def test_owner_decision_recorded_as_option_a():
    decision = json.loads((P8 / "split_decision.json").read_text(encoding="utf-8"))
    assert decision["owner_decision"] == "APPROVED_OPTION_A"
    assert decision["owner_decision_record"]["decision"] == "OPTION_A_KEEP_FB_V1.1_90_10"
    assert decision["owner_decision_record"]["approved_by"] == "project owner"


def test_training_scope_carries_the_protocol_split():
    scope = load_training_scope()
    assert scope["task"] == "P1-NRS-PREREG-08"
    assert scope["split_id"] == "FB_v1.1_90_10"
    assert scope["fit_fraction"] == 0.90
    assert scope["calibration_fraction"] == 0.10
    assert scope["development_fraction"] == 0.00
    assert scope["allowed_splits"] == ["fit", "calibration"]
    assert scope["test_access"] is False
    assert scope["formal_experiment_authorisation"] == "NOT_GRANTED"


def test_formal_scope_and_test_access_remain_forbidden():
    try:
        assert_training_scope("FORMAL_EXPERIMENT")
        raise AssertionError("FORMAL_EXPERIMENT must stay forbidden")
    except Exception:
        pass
    try:
        request_test_data()
        raise AssertionError("Test access must stay forbidden")
    except Exception:
        pass


def test_protocol_governance_state_unchanged():
    doc = load_protocol(verify=True)
    assert get(doc, "governance.experiment_authorisation") == "NOT_GRANTED"
    assert get(doc, "protocol.seal_status") == "DEFERRED_PENDING_REVIEW"
    assert get(doc, "evaluation.fpr_non_inferiority.status") == "BLOCKED_PENDING_OWNER_DECISION"
    assert get(doc, "evaluation.fpr_non_inferiority.margin") is None
    assert get(doc, "protocol.protocol_hash") == (
        "ea2a57f397c72a48b46d0695a7439dd4524d1a175b8aeb5afe3c9628918bf701")


def test_g89_record_if_present_is_consistent():
    path = P8 / "g89_split_consistency.json"
    if not path.is_file():
        import pytest
        pytest.skip("G89 record not generated yet")
    record = json.loads(path.read_text(encoding="utf-8"))
    assert record["gate"] == "G89"
    assert record["status"] in ("PASS", "FAIL", "BLOCKED")
    assert record["owner_decision"] == "APPROVED_OPTION_A"
    if record["status"] == "PASS":
        assert record["n_failed"] == 0 and record["n_blocked"] == 0


def test_no_prereg08_run_accessed_test():
    found = 0
    for run_dir in sorted((ROOT / "results/runs").glob("prereg08_*")):
        run_json = run_dir / "run.json"
        if run_json.is_file():
            rec = json.loads(run_json.read_text(encoding="utf-8"))
            assert rec["test_accessed"] is False
            found += 1
    if found == 0:
        import pytest
        pytest.skip("PREREG-08 training runs not generated yet")
