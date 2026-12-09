"""PREREG-08 training-record tests (run only when PREREG-08 runs exist)."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
RUNS = ROOT / "results/runs"
DATASETS = ["swat", "psm", "msl", "smap", "wadi"]
TARGET_FIT = {"swat": 426060, "psm": 119233, "msl": 52485, "smap": 121665, "wadi": 706114}
TARGET_CALIB = {"swat": 47340, "psm": 13248, "msl": 5832, "smap": 13518, "wadi": 78457}
GROUPS = {"A1", "A2", "A_cap", "B1", "B2", "C1", "C2", "D1", "D2", "D3", "D4", "D4p", "E",
          "B2_w32", "B2_w128", "B2_w512", "H3_joint_32_512", "H4_joint_32_128_512",
          "H4_joint_32_512"}


def _records():
    out = {}
    for ds in DATASETS:
        for run_dir in sorted(RUNS.glob(f"prereg08_{ds}_w128__*"), reverse=True):
            if (run_dir / "run.json").is_file():
                out[ds] = (json.loads((run_dir / "run.json").read_text(encoding="utf-8")),
                           run_dir)
                break
    return out


def test_prereg08_training_runs_are_complete():
    records = _records()
    if not records:
        pytest.skip("PREREG-08 training runs not generated yet")
    for ds, (rec, run_dir) in records.items():
        assert rec["dataset"] == ds
        assert rec["split_id"] == "FB_v1.1_90_10"
        assert rec["fit_rows"] == TARGET_FIT[ds]
        assert rec["calibration_rows"] == TARGET_CALIB[ds]
        assert rec["val_rows"] == 0
        assert rec["test_rows"] > 0
        assert rec["test_accessed"] is False
        assert rec["run_scope"] in ("MODEL_DEVELOPMENT", "TRAINING_VALIDATION")
        assert rec["experiment_authorisation"] == "NOT_GRANTED"
        assert rec["protocol_hash"] == (
            "ea2a57f397c72a48b46d0695a7439dd4524d1a175b8aeb5afe3c9628918bf701")
        assert rec["device"] == "cuda"
        assert GROUPS <= set(rec["groups"])
        assert rec["control_seeds"] == [42, 43, 44, 45, 46]
        assert rec["data_sha256"]["processed_npz_sha256"]
        assert (run_dir / "scores.npz").is_file()
        assert (run_dir / "diagnostics.json").is_file()


def test_prereg08_calibration_scores_match_recorded_rows():
    records = _records()
    if not records:
        pytest.skip("PREREG-08 training runs not generated yet")
    for ds, (rec, run_dir) in records.items():
        with np.load(run_dir / "scores.npz") as z:
            assert z["B2__calib"].shape[0] == rec["calibration_rows"]
            assert z["B2__calib"].shape[0] == TARGET_CALIB[ds]
