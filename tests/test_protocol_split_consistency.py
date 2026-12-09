"""G89 protocol split-consistency rules (PREREG-07-FINAL-AUDIT).

These tests exercise the *rules* of :mod:`src.audit.split_consistency` with synthetic
evidence; no real dataset, protocol or result file is touched.  They encode the seven
failure modes the acceptance gate must catch, plus the one configuration that may pass.
"""
from __future__ import annotations

import copy

import pytest

from src.audit.split_consistency import (
    SPLIT_FIELDS_REQUIRED_BY_PROTOCOL,
    SplitConsistencyError,
    SplitDefinition,
    evaluate_split_consistency,
    split_id_from_definition,
    split_signature,
)

HASH = "e" * 64
GOOD_FIELDS = ["cache_version", "dataset", "raw", "warmup_drop", "fit_frac", "val_frac",
               "split_id"]
N_EFF = 58317


def paper1_protocol(fit=0.9, dev=0.0, cal=0.1):
    return SplitDefinition(name="FB_v1.1_90_10", fit_fraction=fit,
                           calibration_fraction=cal, development_fraction=dev,
                           source="full-baseline docs/PROTOCOL.md v1.1",
                           test_definition="official test split, evaluated once")


def good_code(fit=0.9, val=0.0, fields=None, call_sites=0):
    return {"fit_frac": fit, "val_frac": val,
            "cache_key_fields": list(fields if fields is not None else GOOD_FIELDS),
            "call_sites_without_split_config": call_sites,
            "source_sha256": {"src/data/splits.py": "a" * 64}}


def good_dataset(protocol, n_eff=N_EFF, split_id=None, with_fields=True):
    expected = protocol.expected_rows(n_eff)
    sid = split_id if split_id is not None else protocol.name
    run = {"present": True, "protocol_hash": HASH, "test_rows": 73729}
    if with_fields:
        run.update({"split_id": sid,
                    "fit_rows": expected["fit_rows"],
                    "val_rows": expected["val_rows"],
                    "calib_rows": expected["calib_rows"]})
    else:
        run.update({"split_id": None, "fit_rows": None, "val_rows": None, "calib_rows": None})
    return {
        "n_train_effective": n_eff,
        "expected_fit_rows": expected["fit_rows"],
        "declared": {"fit_rows": expected["fit_rows"], "development_rows": 0,
                     "calibration_rows": expected["calib_rows"]},
        "cache": {"fit_rows": expected["fit_rows"], "val_rows": expected["val_rows"],
                  "calib_rows": expected["calib_rows"],
                  "fit_frac": protocol.fit_fraction,
                  "val_frac": protocol.development_fraction},
        "run": run,
        "h1": {"n_fit": expected["fit_rows"]},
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
            {"dataset": "msl", "split_signature": "90/10", "cache_key": "bbb"}]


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
    verdict = evaluate(code=good_code(fit=0.6, val=0.2))
    assert verdict["status"] == "FAIL"
    assert statuses(verdict)["C2"] == "FAIL"
    assert verdict["n_failed"] >= 1
    assert any("implementation split defaults" in f for f in verdict["findings"])


# ------------------------------------------------- 2. run configuration overrides protocol
def test_run_configuration_override_fails():
    protocol = paper1_protocol()
    datasets = good_datasets(protocol)
    bad = copy.deepcopy(datasets["msl"])
    expected_60 = protocol.expected_rows(N_EFF)["fit_rows"]
    bad["run"].update({"split_id": "P1_60_20_20", "fit_rows": int(round(N_EFF * 0.6)),
                       "val_rows": int(round(N_EFF * 0.2)),
                       "calib_rows": N_EFF - int(round(N_EFF * 0.6))
                       - int(round(N_EFF * 0.2))})
    assert bad["run"]["fit_rows"] != expected_60
    datasets["msl"] = bad
    verdict = evaluate(datasets=datasets)
    assert verdict["status"] == "FAIL"
    assert statuses(verdict)["C4"] == "FAIL"
    assert statuses(verdict)["C6"] == "FAIL"
    assert any("run record fit_rows" in f for f in verdict["findings"])


# ----------------------------------------------------------- 3. cache key without split
def test_cache_key_without_split_parameters_fails():
    verdict = evaluate(code=good_code(fields=["cache_version", "dataset", "raw",
                                              "warmup_drop"]))
    assert verdict["status"] == "FAIL"
    assert statuses(verdict)["C9"] == "FAIL"
    assert any("fit fraction" in f for f in verdict["findings"])


# ------------------------------------------------- 4. run record without split fractions
def test_run_record_missing_split_fractions_blocks():
    protocol = paper1_protocol()
    datasets = good_datasets(protocol)
    for ds in datasets:
        datasets[ds] = good_dataset(protocol, with_fields=False)
    verdict = evaluate(datasets=datasets)
    assert verdict["status"] == "BLOCKED"
    assert statuses(verdict)["C5"] == "BLOCKED"
    assert any("split_id" in f for f in verdict["findings"])


# --------------------------------------------- 5. different splits sharing a cache key
def test_same_cache_key_for_different_splits_fails():
    samples = [{"dataset": "msl", "split_signature": "60/20/20", "cache_key": "same"},
               {"dataset": "msl", "split_signature": "90/10", "cache_key": "same"}]
    verdict = evaluate(samples=samples)
    assert verdict["status"] == "FAIL"
    assert statuses(verdict)["C9"] == "FAIL"
    assert any("share a cache key" in f for f in verdict["findings"])


# ------------------------------------- 6. historical protocol mixed into current results
def test_mixed_historical_protocol_fails():
    protocol = paper1_protocol()
    verdict = evaluate(history=good_history(protocol, mixed=True))
    assert verdict["status"] == "FAIL"
    assert statuses(verdict)["C10"] == "FAIL"
    assert any("mixed into the current result set" in f for f in verdict["findings"])


def test_mixed_split_ids_across_runs_fails():
    protocol = paper1_protocol()
    datasets = good_datasets(protocol)
    datasets["psm"] = good_dataset(protocol, split_id="p1-data-v1.0")
    verdict = evaluate(datasets=datasets)
    assert verdict["status"] == "FAIL"
    assert statuses(verdict)["C6"] == "FAIL"


# ---------------------------------------------------- 7. the correct configuration passes
def test_correct_paper1_configuration_passes():
    verdict = evaluate()
    assert verdict["status"] == "PASS"
    assert verdict["n_failed"] == 0
    assert verdict["n_blocked"] == 0
    assert all(c["status"] == "PASS" for c in verdict["checks"])
    assert "G89" == verdict["gate"]


# ------------------------------------------------------------------ guard-rail tests
def test_owner_pending_blocks_even_when_evidence_consistent():
    verdict = evaluate(owner="PENDING")
    assert verdict["status"] == "BLOCKED"
    assert any("owner has not confirmed" in f for f in verdict["findings"])


def test_fail_takes_precedence_over_blocked():
    protocol = paper1_protocol()
    datasets = good_datasets(protocol)
    for ds in datasets:
        datasets[ds] = good_dataset(protocol, with_fields=False)
    verdict = evaluate(code=good_code(fit=0.6, val=0.2), datasets=datasets)
    assert verdict["status"] == "FAIL"
    assert verdict["n_blocked"] >= 1


def test_protocol_with_development_split_cannot_pass_without_one():
    protocol = paper1_protocol(fit=0.7, dev=0.2, cal=0.1)
    code = good_code(fit=0.6, val=0.2)
    datasets = good_datasets(protocol)
    verdict = evaluate(protocol=protocol, code=code, datasets=datasets)
    assert verdict["status"] == "FAIL"
    assert statuses(verdict)["C2"] == "FAIL"


def test_invalid_split_fractions_rejected():
    with pytest.raises(SplitConsistencyError):
        SplitDefinition(name="bad", fit_fraction=0.6, calibration_fraction=0.2,
                        development_fraction=0.3)


def test_required_run_fields_are_the_protocol_fields():
    assert SPLIT_FIELDS_REQUIRED_BY_PROTOCOL == ("split_id", "fit_rows", "calibration_rows",
                                                 "test_rows")


def test_split_id_and_signature_are_stable():
    protocol = paper1_protocol()
    assert split_id_from_definition(protocol) == "FB_v1.1_90_10_fit0.9_dev0_cal0.1"
    assert split_signature(protocol) == "0.9/0/0.1"
