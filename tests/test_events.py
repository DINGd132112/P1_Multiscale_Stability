"""Event-level rules: event extraction, alarm merging, matching, delays and false alarms."""
from __future__ import annotations

import numpy as np
import pytest

from src.evaluation import events


def test_label_events_runs():
    labels = np.array([0, 1, 1, 0, 0, 1, 0], dtype=np.int8)
    ev = events.label_events(labels)
    assert [(e.start, e.end) for e in ev] == [(1, 2), (5, 5)]
    assert [e.length for e in ev] == [2, 1]


def test_no_events_when_all_normal():
    assert events.label_events(np.zeros(50, dtype=np.int8)) == []


def test_event_touching_edges():
    labels = np.array([1, 0, 0, 1], dtype=np.int8)
    ev = events.label_events(labels)
    assert [(e.start, e.end) for e in ev] == [(0, 0), (3, 3)]


def test_alarm_merging_gap_rule():
    alarms = np.zeros(20, dtype=np.int8)
    alarms[[2, 3, 8, 9, 10]] = 1
    merged_0 = events.alarm_events(alarms, merge_gap=0)
    assert [(e.start, e.end) for e in merged_0] == [(2, 3), (8, 10)]
    merged_5 = events.alarm_events(alarms, merge_gap=5)
    assert [(e.start, e.end) for e in merged_5] == [(2, 10)]


def test_event_detection_and_delay():
    labels = np.zeros(30, dtype=np.int8)
    labels[10:15] = 1   # event A
    labels[25:28] = 1   # event B (not detected)
    alarms = np.zeros(30, dtype=np.int8)
    alarms[12] = 1      # 2 steps into A
    out = events.event_detection(labels, alarms)
    assert out["n_events"] == 2
    assert out["n_detected"] == 1
    assert out["event_recall"] == pytest.approx(0.5)
    assert out["first_detection_delays"] == [2]
    assert out["mean_first_detection_delay"] == pytest.approx(2.0)
    assert len(out["missed_events"]) == 1


def test_alarm_before_event_does_not_count_as_detection():
    labels = np.zeros(20, dtype=np.int8)
    labels[10:13] = 1
    alarms = np.zeros(20, dtype=np.int8)
    alarms[9] = 1  # one step early => false alarm, not detection
    out = events.event_detection(labels, alarms)
    assert out["n_detected"] == 0


def test_false_alarm_stats():
    labels = np.zeros(100, dtype=np.int8)
    labels[40:45] = 1
    alarms = np.zeros(100, dtype=np.int8)
    alarms[[0, 10, 41]] = 1
    fa = events.false_alarm_stats(labels, alarms, merge_gap=0)
    assert fa["fp_steps"] == 2
    assert fa["n_normal_steps"] == 95
    assert fa["far_per_10k_normal"] == pytest.approx(1e4 * 2 / 95)
    assert fa["n_alarm_events"] == 3
    assert fa["fp_alarm_events"] == 2


def test_repeat_alarms_do_not_add_false_alarms():
    labels = np.zeros(50, dtype=np.int8)
    labels[20:30] = 1
    dense = np.zeros(50, dtype=np.int8)
    dense[20:30] = 1
    fa_dense = events.false_alarm_stats(labels, dense, merge_gap=0)
    assert fa_dense["fp_steps"] == 0


def test_event_coverage_overlap():
    labels = np.array([0, 1, 1, 0], dtype=np.int8)
    alarms = np.array([0, 1, 0, 0], dtype=np.int8)
    assert events.event_coverage_overlap(labels, alarms) == pytest.approx(0.5)


def test_event_ids_monotone():
    labels = np.array([0, 1, 0, 1, 1], dtype=np.int8)
    ids = events.event_labels_from_binary(labels)
    assert ids.tolist() == [0, 1, 0, 2, 2]
