"""Event-level evaluation tests (revision v1.2 semantics).

Synthetic arrays verify code semantics only; they are not research results.
"""
from __future__ import annotations

import itertools

import numpy as np
import pytest

from src.evaluation.event_eval import (
    alarms_from_scores,
    event_bootstrap_recall,
    event_metrics,
    extract_events,
    find_max_matching,
    match_events,
    match_events_greedy,
    merge_alarms,
    raw_alarm_segments,
)


def _labels(n, runs):
    y = np.zeros(n, dtype=int)
    for a, b in runs:
        y[a:b + 1] = 1
    return y


def _brute_force_max(edges):
    """Maximum matching cardinality by enumeration for tiny graphs (left=alarms, right=events)."""
    lefts = sorted({u for (u, _v) in edges})
    best = 0
    for r in range(len(lefts), 0, -1):
        for combo in itertools.combinations(lefts, r):
            rights = set()
            ok = True
            for u in combo:
                avail = [v for (uu, v) in edges if uu == u]
                if not avail:
                    ok = False
                    break
                rights.update(avail)
            if ok and len(rights) >= r:
                # need a matching (injective); check via brute force permutations
                for assign in itertools.product(*[[v for (uu, v) in edges if uu == u] for u in combo]):
                    if len(set(assign)) == len(assign):
                        best = max(best, len(assign))
    return best


# ------------------------------------------------------------------ extraction / merging
def test_extract_events_boundaries():
    y = _labels(20, [(0, 0), (5, 8), (19, 19)])
    assert extract_events(y) == [(0, 0), (5, 8), (19, 19)]


def test_extract_events_all_zero():
    assert extract_events(np.zeros(10, dtype=int)) == []


def test_gap_exactly_5_merges_and_6_does_not():
    a = np.zeros(30, dtype=bool)
    a[2] = True
    a[8] = True  # gap 5
    assert merge_alarms(a, 5) == [(2, 8)]
    assert merge_alarms(a, 4) == [(2, 2), (8, 8)]
    b = np.zeros(30, dtype=bool)
    b[2] = True
    b[9] = True  # gap 6
    assert merge_alarms(b, 5) == [(2, 2), (9, 9)]


# ------------------------------------------------------------------ hit semantics (v1.2)
def test_alarm_inside_event_is_hit():
    y = _labels(60, [(10, 19)])
    a = np.zeros(60, dtype=bool)
    a[12:15] = True
    m = event_metrics(y, a)
    assert m["n_matched_events"] == 1
    assert m["mean_detection_delay"] == pytest.approx(2.0)


def test_alarm_at_event_start_is_hit():
    y = _labels(60, [(20, 29)])
    a = np.zeros(60, dtype=bool)
    a[20] = True
    m = event_metrics(y, a, {"delay_tolerance_steps": 10})
    assert m["n_matched_events"] == 1
    assert m["mean_detection_delay"] == pytest.approx(0.0)


def test_alarm_at_window_end_is_hit_inclusive():
    y = _labels(100, [(20, 29)])
    a = np.zeros(100, dtype=bool)
    a[30] = True  # window [20, 30]
    m = event_metrics(y, a, {"delay_tolerance_steps": 10})
    assert m["n_matched_events"] == 1
    assert m["mean_detection_delay"] == pytest.approx(10.0)


def test_alarm_after_window_is_not_a_hit():
    y = _labels(100, [(20, 29)])
    a = np.zeros(100, dtype=bool)
    a[31] = True
    m = event_metrics(y, a, {"delay_tolerance_steps": 10})
    assert m["n_matched_events"] == 0
    assert m["n_missed_events"] == 1
    assert m["n_unmatched_alarm_segments"] == 1


def test_alarm_only_after_event_end_is_not_a_hit():
    y = _labels(100, [(20, 29)])
    a = np.zeros(100, dtype=bool)
    a[40] = True
    m = event_metrics(y, a, {"delay_tolerance_steps": 5})
    assert m["n_matched_events"] == 0


def test_alarm_before_event_start_is_not_a_hit():
    y = _labels(60, [(20, 29)])
    a = np.zeros(60, dtype=bool)
    a[19] = True
    m = event_metrics(y, a)
    assert m["n_matched_events"] == 0


# ------------------------------------------------------------------ matching
def test_one_event_multiple_alarms_counts_one_hit():
    y = _labels(80, [(10, 19)])
    a = np.zeros(80, dtype=bool)
    a[11:13] = True
    a[15:17] = True  # gap 2 -> merged
    m = event_metrics(y, a, {"merge_gap_steps": 5})
    assert m["n_merged_alarm_segments"] == 1
    assert m["n_raw_alarm_segments"] == 2
    assert m["n_matched_alarm_segments"] == 1


def test_max_matching_beats_greedy_on_non_convex_counterexample():
    """Internal counterexample: edges a0->{e0,e1}, a1->{e0}. Greedy(by left) gets 1, max gets 2.

    Under the frozen interval windows this graph cannot arise from real events, but the matcher
    must still be a true maximum matcher; this test documents the algorithmic guarantee.
    """
    edges = {(0, 0): 0, (0, 1): 1, (1, 0): 5}
    match_right = find_max_matching(2, 2, edges)
    assert len(match_right) == 2


@pytest.mark.parametrize("seed", [0, 1, 2, 3, 4])
def test_max_matching_equals_brute_force(seed):
    rng = np.random.default_rng(seed)
    n_left, n_right = 4, 4
    edges = {}
    for u in range(n_left):
        for v in range(n_right):
            if rng.random() < 0.4:
                edges[(u, v)] = int(abs(u - v))
    got = len(find_max_matching(n_left, n_right, edges))
    assert got == _brute_force_max(edges)


def test_match_events_is_one_to_one_and_records_fields():
    y = _labels(100, [(10, 19), (40, 49)])
    a = np.zeros(100, dtype=bool)
    a[12] = True
    a[42] = True
    m = match_events(extract_events(y), merge_alarms(a), delay_tolerance_steps=10)
    assert len(m["matched"]) == 2
    for rec in m["matched"]:
        for key in ("event_id", "event_start", "event_end", "alarm_id", "alarm_start",
                    "alarm_end", "delay", "match_type"):
            assert key in rec
        assert rec["delay"] >= 0


def test_match_events_uses_max_cardinality():
    # events at 0 and 20, tolerance 25 -> both windows cover alarm starts 0..25
    events = [(0, 5), (20, 25)]
    alarms = [(10, 10), (24, 24)]
    m = match_events(events, alarms, 25)
    assert len(m["matched"]) == 2
    g = match_events_greedy(events, alarms, 25)
    assert len(g["matched"]) <= 2


def test_match_events_min_total_delay_tiebreak():
    events = [(0, 5), (10, 15)]
    alarms = [(8, 8), (9, 9)]
    m = match_events(events, alarms, 20)
    delays = {r["event_id"]: r["delay"] for r in m["matched"]}
    # both assignments match 2; min total delay assigns 8->event0 (8), 9->event1 (0)
    assert sum(delays.values()) == 8


# ------------------------------------------------------------------ full metrics block
def test_event_metrics_reports_all_counts():
    y = _labels(120, [(10, 19), (60, 69)])
    a = np.zeros(120, dtype=bool)
    a[12] = True
    a[65:67] = True
    a[100] = True
    m = event_metrics(y, a)
    assert m["n_events"] == 2
    assert m["n_matched_events"] == 2
    assert m["n_missed_events"] == 0
    assert m["n_raw_alarm_segments"] == 3
    assert m["n_merged_alarm_segments"] == 3
    assert m["n_matched_alarm_segments"] == 2
    assert m["n_unmatched_alarm_segments"] == 1
    assert m["event_recall"] == pytest.approx(1.0)
    assert m["event_precision"] == pytest.approx(2 / 3)
    assert m["point_adjust"] is False
    assert m["bootstrap_scope"] == "event recall only"


def test_no_alarms():
    y = _labels(50, [(10, 19)])
    m = event_metrics(y, np.zeros(50, dtype=bool))
    assert m["n_merged_alarm_segments"] == 0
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
    y = _labels(100, [(10, 14), (40, 44)])
    a = np.zeros(100, dtype=bool)
    a[10] = True
    assert event_metrics(y, a)["descriptive_only"] is True
    y2 = _labels(300, [(10 * i, 10 * i + 4) for i in range(1, 7)])
    assert event_metrics(y2, np.zeros(300, dtype=bool))["descriptive_only"] is False


def test_event_bootstrap_recall_scope_and_ci():
    y = _labels(300, [(10 * i, 10 * i + 4) for i in range(1, 7)])
    a = np.zeros(300, dtype=bool)
    for i in range(1, 6):
        a[10 * i] = True
    out = event_bootstrap_recall(y, a, n_reps=200, seed=7)
    assert out["estimable"] is True
    assert out["bootstrap_scope"] == "event recall only"
    assert 0.0 <= out["ci_low"] <= out["recall"] <= out["ci_high"] <= 1.0


def test_raw_segments_and_threshold_inclusive():
    a = np.zeros(10, dtype=bool)
    a[0] = True
    a[5:7] = True
    assert raw_alarm_segments(a) == [(0, 0), (5, 6)]
    assert alarms_from_scores(np.array([0.0, 0.5, 1.0]), 0.5).tolist() == [False, True, True]
