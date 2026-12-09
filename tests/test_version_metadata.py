"""Version metadata acceptance tests (PREREG-05 P1-2).

Every preregistration-facing file must carry the v1.3.0 / Acceptance Patch metadata, the protocol
hash must verify, governance flags must remain unchanged, and historical hashes must be retained.
"""
from __future__ import annotations

from pathlib import Path

from src.protocol import compute_protocol_hash, get, hash_record_path, load_protocol, load_yaml

ROOT = Path(__file__).resolve().parents[1]
BASE_HASH = "62bdf4c288b0e0d22e13c1e88dc93baf44cbd0987c6b283fa09a5e5ff61df01d"


def text(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def test_yaml_version_and_acceptance_patch(doc=None):
    doc = load_protocol(verify=True)
    assert get(doc, "protocol.protocol_version") == "p1-nrs-prereg-v1.3.0"
    assert get(doc, "protocol.acceptance_patch") == "PREREG-05"
    assert get(doc, "project.research_phase").startswith("P1-NRS-PREREG-05")
    assert get(doc, "protocol.revision_of_hash") == BASE_HASH
    assert get(doc, "protocol.seal_status") == "DEFERRED_PENDING_REVIEW"
    assert get(doc, "governance.experiment_authorisation") == "NOT_GRANTED"
    assert get(doc, "evaluation.fpr_non_inferiority.status") == "BLOCKED_PENDING_OWNER_DECISION"
    assert get(doc, "evaluation.fpr_non_inferiority.margin") is None


def test_yaml_h1_and_fpr_and_seed_patch_fields():
    doc = load_protocol(verify=True)
    cs = get(doc, "data.window_definition.rq1_circular_shift", {}) or {}
    assert int(cs.get("p_value_denominator", 0)) == 5001
    assert cs.get("all_permutations_required") is True
    assert "NOT_IDENTIFIABLE" in str(cs.get("failure_rule"))
    assert "permutation_failures" in cs["run_record_fields"]
    st = get(doc, "evaluation.fpr_non_inferiority.statistical_test", {}) or {}
    assert set(st.get("required_metrics") or []) == {"abs", "rel", "burden", "block_max"}
    assert "INVALID_CONFIGURATION" in str(st.get("margin_validation"))
    assert "10000 * margin_abs" in str(st.get("unit_consistency_rule"))
    sau = get(doc, "research.seed_and_statistical_unit.seed_aggregation", {}) or {}
    assert sau.get("required_seeds") == [42, 43, 44, 45, 46]


def test_protocol_hash_verifies_and_record_matches():
    doc = load_protocol(verify=True)
    computed = compute_protocol_hash(load_yaml(ROOT / "configs/protocol/paper1_prereg_v1.yaml"))
    assert get(doc, "protocol.protocol_hash") == computed
    record = hash_record_path(doc)
    assert record.is_file()
    assert record.read_text(encoding="utf-8").strip() == computed


def test_historical_hashes_retained():
    retired = sorted(p.name for p in (ROOT / "configs/protocol").glob("*.retired"))
    assert any("v1.1.0" in r for r in retired)
    assert any("v1.2.0" in r for r in retired)


def test_no_v13_sealed_file_exists():
    # PREREG-05 must not execute a final seal
    assert not (ROOT / "configs/protocol/paper1_prereg_v1.sealed.sha256").exists()


def test_document_headers_carry_v13_metadata():
    assert "修订版 v1.3" in text("docs/PAPER1_RESEARCH_OBJECTIVES.md")
    assert "修订版 v1.3" in text("docs/EXPERIMENT_DESIGN.md")
    assert "p1-nrs-prereg-v1.3.0" in text("docs/PAPER1_EXPERIMENT_PREREGISTRATION.md")
    assert "PREREG-05" in text("docs/PAPER1_EXPERIMENT_PREREGISTRATION.md")
    assert "PREREG-05" in text("docs/FPR_NONINFERIORITY_DESIGN.md")
    assert "PREREG-05" in text("docs/SEED_AND_STATISTICAL_UNIT_AUDIT.md")
    assert "PREREG-05" in text("docs/CAPACITY_MATCHING_AUDIT.md")


def test_code_module_headers_carry_v13_metadata():
    assert "PREREG-05" in text("src/protocol.py")
    assert "PREREG-05" in text("scripts/validate_protocol.py")
    assert "v1.3.0, PREREG-05" in text("src/relationships/stability.py").splitlines()[0]


def test_yaml_header_comment_state():
    header = "\n".join(text("configs/protocol/paper1_prereg_v1.yaml").splitlines()[:4])
    assert "v1.3.0" in header
    assert "PREREG-05" in header
