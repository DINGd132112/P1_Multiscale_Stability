"""G89 protocol split-consistency rules (PREREG-07 final audit, upgraded in PREREG-08).

These tests exercise the *rules* of :mod:`src.audit.split_consistency` with synthetic
evidence; no real dataset, protocol or result file is touched.  They encode the failure modes
the formal execution gate must catch, plus the one configuration that may pass.
"""
from __future__ import annotations

import copy

import pytest

from src.audit.split_consistency import (
    REQUIRED_RUN_FIELDS,
    SplitConsistencyError,
    SplitDefinition,
    evaluate_split_consistency,
    split_id_from_definition,
    split_signature,
)

HASH = "e" * 64
GOOD_FIELDS = ["cache_version", "dataset", "raw", "warmup_drop", "split_id",
               "fit_frac", "val_frac", "calib_frac"]
N_EFF = 58317


def paper1_protocol(fit=0.9, dev=0.0, cal=0.1):
    return SplitDefinition(name="FB_v1.1_90_10", fit_fraction=fit,
                           calibration_fraction=cal, development_fraction=dev,
                           source="full-baseline docs/PROTOCOL.md v1.1",
                           test_definition="official test split, evaluated once")


def good_code(fit=0.9, cal=0.1, dev=0.0, fields=None, override_site=False):
    sites = [
        {"path": "src/training/pipeline.py", "line": 163, "passes_split_config": False,
         "uses_legacy_scheme": False},
        {"path": "src/training/h1.py", "line": 32, "passes_split_config": False,
         "uses_legacy_scheme": False},
    ]
    if override_site:
        sites.append({"path": "src/training/other.py", "line": 10,
                      "passes_split_config": True, "uses_legacy_scheme": False})
    return {
        "prepare_dataset_default_split_id": "FB_v1.1_90_10",
        "prepare_dataset_default_fit_fraction": fit,
        "prepare_dataset_default_calibration_fraction": cal,
        "prepare_dataset_default_development_fraction": dev,
        "legacy_default_on_formal_path": False,
        "cache_key_fields": list(fields if fields is not None else GOOD_FIELDS),
        "formal_call_sites": sites,
    }


def good_dataset(protocol, with_rows=True, split_id=None, raw_match=True):
    expected = protocol.expected_rows(N_EFF)
    sid = split_id if split_id is not None else protocol.name
    run = {
        "split_id": sid,
        "fit_rows": expected["fit_rows"] if with_rows else None,
        "calibration_rows": expected["calib_rows"] if with_rows else None,
        "test_rows": 73729,
        "protocol_hash": HASH,
        "raw_match": raw_match,
        "processed_match": raw_match,
        "data_sha256": {"raw": {"train_sha256": "a" * 64}, "processed_npz_sha256": "b" * 64},
        "test_accessed": False,
        "n_groups": 19,
        "groups_with_fit_rows": 19,
        "group_split_overrides": [],
    }
    return {
        "n_train_effective": N_EFF,
        "target": {"fit_rows": expected["fit_rows"], "val_rows": expected["val_rows"],
                   "calib_rows": expected["calib_rows"], "test_rows": 73729},
        "cache": {"fit_rows": expected["fit_rows"], "val_rows": expected["val_rows"],
                  "calib_rows": expected["calib_rows"]},
        "npz_shapes": {"X_fit": [expected["fit_rows"], 55],
                       "X_calib": [expected["calib_rows"], 55],
                       "X_val": [0, 55], "X_test": [73729, 55]},
        "run": run,
        "h1": {"split_id": protocol.name, "n_fit": expected["fit_rows"],
               "test_accessed": False, "input_fit_sha256": "c" * 64,
               "shift_table_sha256": "d" * 64},
    }


def good_datasets(protocol, datasets=("msl", "psm")):
    return {ds: good_dataset(protocol) for ds in datasets}


def good_history(protocol, mixed=False):
    return {"entries": [
        {"protocol": protocol.name, "datasets": ["msl", "psm"], "n_runs": 430,
         "mixed_into_current_results": False},
        {"protocol": "p1-data-v1.0", "declared_split": "Fit 60% / Val 20% / Calib 20%",
         "datasets": ["swat", "psm", "msl"], "n_runs": 9,
         "mixed_into_current_results": mixed},
    ], "mixing_policy": "the two data protocols are never mixed"}


def good_samples():
    return [{"dataset": "msl", "split_signature": "60/20/20", "cache_key": "aaa"},
            {"dataset": "msl", "split_signature": "90/0/10", "cache_key": "bbb"}]


def evaluate(protocol=None, code=None, datasets=None, history=None, samples=None,
             owner="RATIFIED_BY_OWNER", protocol_hash=HASH):
    protocol = protocol or paper1_protocol()
    return evaluate_split_consistency(
        protocol=protocol,
        protocol_hash=protocol_hash,
        code=code or good_code(),
        datasets=datasets if datasets is not None else good_datasets(protocol),
        history=history if history is not None else good_history(protocol),
        cache_key_samples=samples if samples is not None else good_samples(),
        owner_decision=owner,
    )


def statuses(verdict):
    return {c["id"]: c["status"] for c in verdict["checks"]}


# ---------------------------------------------------------------- 1. protocol vs code
def test_protocol_vs_code_default_mismatch_fails():
    verdict = evaluate(code=good_code(fit=0.6, cal=0.2, dev=0.2))
    assert verdict["status"] == "FAIL"
    assert statuses(verdict)["C2"] == "FAIL"
    assert any("fit fraction" in f for f in verdict["findings"])


# ------------------------------------------------- 2. a formal path overrides the protocol
def test_run_configuration_override_fails():
    verdict = evaluate(code=good_code(override_site=True))
    assert verdict["status"] == "FAIL"
    assert statuses(verdict)["C3"] == "FAIL"
    assert any("passes a split configuration" in f for f in verdict["findings"])

    protocol = paper1_protocol()
    datasets = good_datasets(protocol)
    datasets["msl"] = good_dataset(protocol, split_id="p1-data-v1.0")
    verdict = evaluate(datasets=datasets)
    assert verdict["status"] == "FAIL"
    assert statuses(verdict)["C5"] == "FAIL"


# ----------------------------------------------------------- 3. cache key without split
def test_cache_key_without_split_parameters_fails():
    verdict = evaluate(code=good_code(fields=["cache_version", "dataset", "raw",
                                              "warmup_drop"]))
    assert verdict["status"] == "FAIL"
    assert statuses(verdict)["C2"] == "FAIL"
    assert any("cache key does not include" in f for f in verdict["findings"])


# ------------------------------------------------- 4. run record without split fractions
def test_run_record_missing_split_fractions_blocks():
    protocol = paper1_protocol()
    datasets = {ds: good_dataset(protocol, with_rows=False) for ds in ("msl", "psm")}
    verdict = evaluate(datasets=datasets)
    assert verdict["status"] == "BLOCKED"
    assert statuses(verdict)["C6"] == "BLOCKED"
    assert any("missing" in f for f in verdict["findings"])


# --------------------------------------------- 5. different splits sharing a cache key
def test_same_cache_key_for_different_splits_fails():
    samples = [{"dataset": "msl", "split_signature": "60/20/20", "cache_key": "same"},
               {"dataset": "msl", "split_signature": "90/0/10", "cache_key": "same"}]
    verdict = evaluate(samples=samples)
    assert verdict["status"] == "FAIL"
    assert statuses(verdict)["C2"] == "FAIL"
    assert any("share a cache key" in f for f in verdict["findings"])


# ------------------------------------- 6. historical protocol mixed into current results
def test_mixed_historical_protocol_fails():
    protocol = paper1_protocol()
    verdict = evaluate(history=good_history(protocol, mixed=True))
    assert verdict["status"] == "FAIL"
    assert statuses(verdict)["C11"] == "FAIL"
    assert any("mixed into the current results" in f for f in verdict["findings"])


# ---------------------------------------------------- 7. the correct configuration passes
def test_correct_paper1_configuration_passes():
    verdict = evaluate()
    assert verdict["status"] == "PASS"
    assert verdict["n_failed"] == 0
    assert verdict["n_blocked"] == 0
    assert all(c["status"] == "PASS" for c in verdict["checks"])
    assert verdict["gate"] == "G89"


# ------------------------------------------------------------------ guard-rail tests
def test_owner_pending_blocks_even_when_evidence_consistent():
    verdict = evaluate(owner="PENDING")
    assert verdict["status"] == "BLOCKED"
    assert any("owner has not confirmed" in f for f in verdict["findings"])


def test_fail_takes_precedence_over_blocked():
    protocol = paper1_protocol()
    datasets = {ds: good_dataset(protocol, with_rows=False) for ds in ("msl", "psm")}
    verdict = evaluate(code=good_code(fit=0.6, cal=0.2, dev=0.2), datasets=datasets)
    assert verdict["status"] == "FAIL"
    assert verdict["n_blocked"] >= 1


def test_h1_input_mismatch_fails():
    protocol = paper1_protocol()
    datasets = good_datasets(protocol)
    datasets["msl"]["h1"]["n_fit"] = int(round(N_EFF * 0.6))
    verdict = evaluate(datasets=datasets)
    assert verdict["status"] == "FAIL"
    assert statuses(verdict)["C8"] == "FAIL"


def test_test_access_fails():
    protocol = paper1_protocol()
    datasets = good_datasets(protocol)
    datasets["msl"]["run"]["test_accessed"] = True
    verdict = evaluate(datasets=datasets)
    assert verdict["status"] == "FAIL"
    assert statuses(verdict)["C10"] == "FAIL"


def test_invalid_split_fractions_rejected():
    with pytest.raises(SplitConsistencyError):
        SplitDefinition(name="bad", fit_fraction=0.6, calibration_fraction=0.2,
                        development_fraction=0.3)


def test_required_run_fields_are_the_protocol_fields():
    assert REQUIRED_RUN_FIELDS == ("split_id", "fit_rows", "calibration_rows", "test_rows")


def test_split_signature_and_id_are_stable():
    protocol = paper1_protocol()
    assert split_signature(protocol) == "0.9/0/0.1"
    assert split_id_from_definition(protocol) == "FB_v1.1_90_10"


def test_development_split_protocol_cannot_pass_with_a_90_10_code_default():
    protocol = paper1_protocol(fit=0.7, dev=0.2, cal=0.1)
    verdict = evaluate(protocol=protocol, code=good_code())
    assert verdict["status"] == "FAIL"
    assert statuses(verdict)["C2"] == "FAIL"
