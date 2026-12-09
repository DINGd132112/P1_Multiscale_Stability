"""PREREG-08 seed tests: D/E seeds 42-46 are real runs and never pseudo-samples."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from src.protocol import get, load_protocol

ROOT = Path(__file__).resolve().parents[1]
RUNS = ROOT / "results/runs"


def test_protocol_seed_policy_is_frozen():
    doc = load_protocol(verify=True)
    seeds = get(doc, "research.seed_and_statistical_unit.stochastic_seeds")
    assert seeds == [42, 43, 44, 45, 46]
    assert get(doc, "research.seed_and_statistical_unit.deterministic_seed") == 42
    assert get(doc, "research.seed_and_statistical_unit.seed_role")
    assert get(doc, "research.seed_and_statistical_unit.seed_aggregation."
                    "d_e_ap_aggregation_order") == "per_seed_delta_then_mean"


def test_prereg08_runs_record_five_control_seeds():
    found = 0
    for run_dir in sorted(RUNS.glob("prereg08_*")):
        run_json = run_dir / "run.json"
        if not run_json.is_file():
            continue
        rec = json.loads(run_json.read_text(encoding="utf-8"))
        assert rec["control_seeds"] == [42, 43, 44, 45, 46]
        found += 1
    if found == 0:
        pytest.skip("PREREG-08 training runs not generated yet")
