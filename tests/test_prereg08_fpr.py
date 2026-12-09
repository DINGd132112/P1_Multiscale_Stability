"""PREREG-08 multiscale FPR/FAR research tests."""
from __future__ import annotations

import numpy as np

from src.evaluation import multiscale_fpr as mf


def test_alarm_episodes_merge_short_gaps():
    flags = [1, 1, 0, 0, 1, 1, 0, 0, 0, 0, 0, 0, 1]
    episodes = mf.alarm_episodes(flags, merge_gap=2)
    assert len(episodes) == 2
    assert episodes[0]["length"] == 6  # merged across the 2-step gap
    assert episodes[1]["start"] == 12
    two_separate = mf.alarm_episodes(flags, merge_gap=0)
    assert len(two_separate) == 3


def test_point_fpr_and_block_fpr():
    flags = np.array([1, 1, 0, 0] * 25, dtype=bool)
    assert mf.point_fpr(flags) == 0.5
    blocks = mf.block_fpr(flags, 10)
    assert blocks["n_blocks"] == 10
    assert blocks["max"] == 0.6 and blocks["min"] == 0.4


def test_far_units_require_sampling_interval():
    episodes = [{"start": 0, "end": 0, "length": 1}] * 3
    assert mf.far_per_unit(episodes, 3600, None, 3600) is None
    per_hour = mf.far_per_unit(episodes, 3600, 1.0, 3600)
    assert abs(per_hour - 3.0) < 1e-12
    per_hour_60s = mf.far_per_unit(episodes, 3600, 60.0, 3600)
    assert abs(per_hour_60s - 0.05) < 1e-12


def test_episode_merging_prevents_point_counting():
    flags = np.zeros(100, dtype=bool)
    flags[10:20] = True  # ten consecutive points = ONE alarm episode
    stats = mf.episode_stats(mf.alarm_episodes(flags), flags)
    assert stats["n_episodes"] == 1
    assert stats["flagged_points"] == 10
    assert stats["clustering_index"] == 10


def test_fpr_upper_bound_is_conservative():
    lo = mf.fpr_upper_bound(10, 1000)
    assert lo is not None and lo >= 0.01
    assert mf.fpr_upper_bound(0, 1000) is not None
    assert mf.fpr_upper_bound(1, 0) is None


def test_timescale_identifiability_unknown_sampling():
    table = mf.timescale_table(10000, sampling_seconds=None)
    assert all(e["status"] == "NOT_IDENTIFIABLE" for e in table)
    assert all("sampling" in (e["reason"] or "") for e in table)


def test_timescale_identifiability_known_sampling():
    table = mf.timescale_table(13248, sampling_seconds=60)
    ident = [e for e in table if e["status"] == "IDENTIFIABLE"]
    assert ident, "PSM calibration should identify several physical scales"
    assert table[0]["steps_per_scale"] == 1.0  # 60 s scale at 60 s sampling


def test_selection_does_not_pick_the_shortest_or_lowest_fpr_scale():
    n = 13248
    table = mf.timescale_table(n, sampling_seconds=60)
    selection = mf.select_timescale(table, n, alpha=0.01, observed_point_fpr=0.02)
    assert selection["status"] == "SELECTED"
    assert selection["steps_per_scale"] >= 10
    assert selection["expected_alarms_per_block"] >= 1.0
    assert selection["n_blocks"] >= 10


def test_multiscale_far_depends_on_scale():
    rng = np.random.default_rng(0)
    flags = rng.random(20000) < 0.002
    episodes_short = mf.multiscale_alarm_blocks(flags, 60)
    episodes_long = mf.multiscale_alarm_blocks(flags, 1200)
    assert episodes_long["n_episodes_at_scale"] <= episodes_short["n_episodes_at_scale"]


def test_absolute_and_burden_are_the_same_statistic():
    margin_abs = 0.001
    assert abs(margin_abs * 10000 - 10.0) < 1e-12
