"""PREREG-08 split tests: the protocol split is the only formal split."""
from __future__ import annotations

import inspect

import pytest

from src.data.dataset import (
    legacy_split_config, prepare_dataset, protocol_split_config,
)
from src.data.splits import (
    SplitError, assert_disjoint_and_ordered, build_protocol_splits, build_splits,
)
from src.protocol import PROTOCOL_SPLIT_REGISTRY, ProtocolError, load_protocol, protocol_split

TARGET = {"swat": (495000, 449919, 21600, 426060, 47340),
          "psm": (132481, 87841, 0, 119233, 13248),
          "msl": (58317, 73729, 0, 52485, 5832),
          "smap": (135183, 427617, 0, 121665, 13518),
          "wadi": (784571, 172803, 0, 706114, 78457)}


def test_prepare_dataset_defaults_to_protocol_scheme():
    sig = inspect.signature(prepare_dataset)
    assert sig.parameters["split_scheme"].default == "protocol"


def test_protocol_split_is_registered_and_registry_is_frozen():
    definition = protocol_split()
    assert definition["split_id"] == "FB_v1.1_90_10"
    assert definition["fit_fraction"] == 0.90
    assert definition["calibration_fraction"] == 0.10
    assert definition["development_fraction"] == 0.00
    assert "FB_v1.1_90_10" in PROTOCOL_SPLIT_REGISTRY
    assert legacy_split_config()["split_id"] != definition["split_id"]


def test_five_dataset_target_rows_match_protocol_rule():
    definition = protocol_split()
    for ds, (n_raw, n_test, warmup, fit, calib) in TARGET.items():
        split = build_protocol_splits(n_raw, n_test, definition, warmup_drop=warmup)
        assert split.fit[1] - split.fit[0] == fit, ds
        assert split.calib[1] - split.calib[0] == calib, ds
        assert split.val[1] - split.val[0] == 0, ds
        assert split.split_id == "FB_v1.1_90_10"
        assert_disjoint_and_ordered(split)


def test_protocol_split_has_no_overlap_and_covers_train():
    definition = protocol_split()
    split = build_protocol_splits(132481, 87841, definition)
    assert split.fit == (0, split.fit[1])
    assert split.val == (split.fit[1], split.fit[1])
    assert split.calib[0] == split.fit[1]
    assert split.calib[1] == split.n_train_effective
    assert split.fit[1] + split.calib[1] - split.calib[0] == split.n_train_effective


def test_legacy_builder_still_reproduces_60_20_20_but_is_not_default():
    legacy = build_splits(58317, 73729)
    assert legacy.fit[1] - legacy.fit[0] == 34990
    assert legacy.val[1] - legacy.val[0] == 11663
    assert legacy.split_id == ""
    with pytest.raises(SplitError):
        build_protocol_splits(1000, 100, {"split_id": "FB_v1.1_90_10",
                                          "fit_fraction": 0.9,
                                          "calibration_fraction": 0.1,
                                          "development_fraction": 0.0},
                              min_rows=200, warmup_drop=950)


def test_protocol_split_config_is_derived_from_protocol():
    cfg = protocol_split_config()
    definition = protocol_split()
    assert cfg["split_id"] == definition["split_id"]
    assert cfg["fit_frac"] == definition["fit_fraction"]
    assert cfg["calib_frac"] == definition["calibration_fraction"]
    assert cfg["val_frac"] == definition["development_fraction"]


def test_unknown_split_id_is_rejected(monkeypatch):
    import src.protocol as protocol_module
    doc = load_protocol(verify=True)
    monkeypatch.setitem(PROTOCOL_SPLIT_REGISTRY, "UNKNOWN_SPLIT", {"fit_fraction": 0.5,
                                                                   "calibration_fraction": 0.5,
                                                                   "development_fraction": 0.0})
    with pytest.raises(ProtocolError):
        protocol_module.protocol_split({"data": {"split_definition": {
            "name": "UNKNOWN_SPLIT", "fit_definition": "0.5", "calibration_definition": "x"}},
            "protocol": {"protocol_version": "x", "protocol_hash": "y"}})
    assert doc is not None


def test_protocol_yaml_not_modified():
    doc = load_protocol(verify=True)
    assert doc["protocol"]["protocol_hash"] == (
        "ea2a57f397c72a48b46d0695a7439dd4524d1a175b8aeb5afe3c9628918bf701")
    assert doc["data"]["split_definition"]["name"] == "FB_v1.1_90_10"
