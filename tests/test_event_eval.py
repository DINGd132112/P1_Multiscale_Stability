"""Event-level evaluation tests (point adjustment disabled).

Synthetic arrays verify code semantics only; they are not research results.
"""
from __future__ import annotations

import numpy as np
import pytest

from src.evaluation.event_eval import (
    alarms_from_scores,
    event_bootstrap_recall,
    event_metrics,
    extract_events,
    match_events,
    merge_alarms,
)


def _labels(n, runs):
    y = np.zeros(n, dtype=int)
    for a, b in runs:
        y[a:b + 1] = 1
    return y


def test_extract_events_boundaries():
    y = _labels(20, [(0, 0), (5, 8), (19, 19)])
    assert extract_events(y) == [(0, 0), (5, 8), (19, 19)]


def test_extract_events_all_zero():
    assert extract_events(np.zeros(10, dtype=int)) == []


def test_merge_alarms_gap_equal_threshold_merges():
    a = np.zeros(20, dtype=bool)
    a[2] = True
    a[8] = True  # gap = 8 - 2 - 1 = 5
    assert merge_alarms(a, merge_gap_steps=5) == [(2, 8)]
    assert merge_alarms(a, merge_gap_steps=4) == [(2, 2), (8, 8)]


def test_merge_alarms_gap_just_above_threshold_stays_separate():
    a = np.zeros(20, dtype=bool)
    a[2] = True
    a[9] = True  # gap = 6
    assert merge_alarms(a, merge_gap_steps=5) == [(2, 2), (9, 9)]


def test_single_event_single_alarm():
    y = _labels(50, [(10, 19)])
    a = np.zeros(50, dtype=bool)
    a[12:15] = True
    m = event_metrics(y, a)
    assert m["n_events"] == 1 and m["n_matched"] == 1
    assert m["event_recall"] == pytest.approx(1.0)
    assert m["event_precision"] == pytest.approx(1.0)
    assert m["mean_detection_delay"] == pytest.approx(2.0)
    assert m["point_adjust"] is False


def test_single_event_multiple_alarms_merged_no_double_count():
    y = _labels(60, [(10, 19)])
    a = np.zeros(60, dtype=bool)
    a[11:13] = True
    a[15:17] = True  # gap 2 <= merge gap -> one segment
    m = event_metrics(y, a, {"merge_gap_steps": 5})
    assert m["n_alarm_segments"] == 1
    assert m["n_matched"] == 1 and m["n_missed_events"] == 0


def test_multiple_separated_alarms_same_event_counts_unmatched():
    y = _labels(80, [(10, 19)])
    a = np.zeros(80, dtype=bool)
    a[10:12] = True
    a[40:42] = True  # far after event and beyond tolerance -> unmatched segment
    m = event_metrics(y, a, {"merge_gap_steps": 5, "delay_tolerance_steps": 5})
    assert m["n_events"] == 1 and m["n_matched"] == 1
    assert m["n_unmatched_alarms"] == 1
    assert m["event_precision"] == pytest.approx(0.5)


def test_cross_event_alarm_matches_one_event_only():
    y = _labels(100, [(10, 19), (30, 39)])
    a = np.zeros(100, dtype=bool)
    a[15:35] = True  # overlaps both events but is one segment -> only the first matches
    m = event_metrics(y, a, {"merge_gap_steps": 5})
    assert m["n_events"] == 2
    assert m["n_matched"] == 1 and m["n_missed_events"] == 1


def test_alarm_before_event_without_overlap_is_miss():
    y = _labels(60, [(20, 29)])
    a = np.zeros(60, dtype=bool)
    a[5:7] = True
    m = event_metrics(y, a, {"delay_tolerance_steps": 5})
    assert m["n_matched"] == 0 and m["event_recall"] == pytest.approx(0.0)


def test_alarm_within_delay_tolerance_matches():
    y = _labels(100, [(20, 29)])
    a = np.zeros(100, dtype=bool)
    a[60] = True  # starts 31 after event end; tolerance 40 -> match
    m = event_metrics(y, a, {"delay_tolerance_steps": 40})
    assert m["n_matched"] == 1
    assert m["mean_detection_delay"] == pytest.approx(40.0)


def test_alarm_beyond_tolerance_is_miss():
    y = _labels(100, [(20, 29)])
    a = np.zeros(100, dtype=bool)
    a[80] = True
    m = event_metrics(y, a, {"delay_tolerance_steps": 10})
    assert m["n_matched"] == 0 and m["n_unmatched_alarms"] == 1


def test_no_alarms():
    y = _labels(50, [(10, 19)])
    m = event_metrics(y, np.zeros(50, dtype=bool))
    assert m["n_alarm_segments"] == 0
    assert m["event_recall"] == pytest.approx(0.0)
    assert m["event_precision"] is None


def test_no_events():
    y = np.zeros(50, dtype=int)
    a = np.zeros(50, dtype=bool)
    a[10:12] = True
    m = event_metrics(y, a)
    assert m["n_events"] == 0
    assert m["event_recall"] is None
    assert m["event_precision"] == pytest.approx(0.0)


def test_descriptive_only_when_few_events():
    y = _labels(100, [(10, 14), (40, 44)])  # 2 events < 5
    a = np.zeros(100, dtype=bool)
    a[10] = True
    m = event_metrics(y, a)
    assert m["descriptive_only"] is True
    y2 = _labels(300, [(10 * i, 10 * i + 4) for i in range(1, 7)])
    m2 = event_metrics(y2, a[:300] if a.size >= 300 else np.zeros(300, dtype=bool))
    assert m2["descriptive_only"] is False


def test_event_bootstrap_recall_ci():
    y = _labels(300, [(10 * i, 10 * i + 4) for i in range(1, 7)])
    a = np.zeros(300, dtype=bool)
    for i in range(1, 6):
        a[10 * i] = True
    out = event_bootstrap_recall(y, a, n_reps=200, seed=7)
    assert out["estimable"] is True
    assert 0.0 <= out["ci_low"] <= out["recall"] <= out["ci_high"] <= 1.0


def test_match_events_is_one_to_one():
    y = _labels(100, [(10, 19), (40, 49)])
    a = np.zeros(100, dtype=bool)
    a[12] = True
    a[42] = True
    m = match_events(extract_events(y), merge_alarms(a), delay_tolerance_steps=5)
    starts = [x["event_start"] for x in m["matched"]]
    assert starts == [10, 40]
    assert m["unmatched_alarms"] == []


def test_alarms_from_scores_threshold_inclusive():
    s = np.array([0.0, 0.5, 1.0])
    assert alarms_from_scores(s, 0.5).tolist() == [False, True, True]
