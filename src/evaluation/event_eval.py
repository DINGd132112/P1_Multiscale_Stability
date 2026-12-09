"""Event-level evaluation for Paper 1 (revision v1.2; point adjustment DISABLED).

Frozen semantics (YAML `evaluation.event_evaluation`, revision v1.2):

* **event** — a maximal contiguous run of ``label == 1`` in the official test split;
* **raw alarm segment** — a maximal contiguous run of ``alarm == True``;
* **merged alarm segment** — raw segments whose gap is ``<= merge_gap_steps`` merged into one;
* **hit** — an alarm segment whose **start** lies inside
  ``[event_start, event_start + delay_tolerance_steps]`` (inclusive).  Alarms starting before the
  event start are **not** hits; alarms starting after the window are **not** hits (they are
  reported separately as unmatched/late alarms and never counted as detections);
* **matching** — maximum-cardinality one-to-one bipartite matching between events and alarm
  segments; ties are broken by **minimum total detection delay**.  Each event/segment is used at
  most once (no double counting);
* **detection delay** — ``alarm_start - event_start`` (>= 0) computed only for matched pairs;
  missed events are censored, not assigned a delay.

Note on bootstrap scope: only Event Recall has an event-level bootstrap CI.  Precision/delay
intervals are not implemented and must not be claimed.
"""
from __future__ import annotations

from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np

Pair = Tuple[int, int]  # inclusive [start, end]


def extract_events(labels: np.ndarray) -> List[Pair]:
    y = np.asarray(labels).astype(np.int8)
    if y.ndim != 1:
        raise ValueError("labels must be 1-D")
    if not np.isin(y, [0, 1]).all():
        raise ValueError("labels must be binary 0/1")
    events: List[Pair] = []
    n = y.size
    i = 0
    while i < n:
        if y[i] == 1:
            start = i
            while i + 1 < n and y[i + 1] == 1:
                i += 1
            events.append((start, i))
        i += 1
    return events


def raw_alarm_segments(alarm: np.ndarray) -> List[Pair]:
    a = np.asarray(alarm).astype(bool)
    if a.ndim != 1:
        raise ValueError("alarm must be 1-D")
    segs: List[Pair] = []
    n = a.size
    i = 0
    while i < n:
        if a[i]:
            start = i
            while i + 1 < n and a[i + 1]:
                i += 1
            segs.append((start, i))
        i += 1
    return segs


def merge_alarms(alarm: np.ndarray, merge_gap_steps: int = 5) -> List[Pair]:
    if merge_gap_steps < 0:
        raise ValueError("merge_gap_steps must be >= 0")
    raw = raw_alarm_segments(alarm)
    merged: List[Pair] = []
    for seg in raw:
        if merged and seg[0] - merged[-1][1] - 1 <= merge_gap_steps:
            merged[-1] = (merged[-1][0], seg[1])
        else:
            merged.append(seg)
    return merged


# ------------------------------------------------------------------ matching algorithms
def _candidates(events: Sequence[Pair], alarms: Sequence[Pair], delay_tolerance: int):
    cand: Dict[Tuple[int, int], int] = {}
    for ei, (ev_start, _ev_end) in enumerate(events):
        for ai, (al_start, _al_end) in enumerate(alarms):
            if ev_start <= al_start <= ev_start + delay_tolerance:
                cand[(ai, ei)] = int(al_start - ev_start)
    return cand


def find_max_matching(n_left: int, n_right: int, edges: Dict[Tuple[int, int], int]) -> Dict[int, int]:
    """Kuhn's augmenting-path maximum bipartite matching (deterministic order)."""
    adj: Dict[int, List[int]] = {i: [] for i in range(n_left)}
    for (ai, ei) in edges:
        adj[ai].append(ei)
    for i in adj:
        adj[i].sort()
    match_right: Dict[int, int] = {}

    def try_kuhn(u: int, visited: set) -> bool:
        for v in adj[u]:
            if v in visited:
                continue
            visited.add(v)
            if v not in match_right or try_kuhn(match_right[v], visited):
                match_right[v] = u
                return True
        return False

    for u in range(n_left):
        try_kuhn(u, set())
    return match_right


def match_events(events: Sequence[Pair], alarms: Sequence[Pair],
                 delay_tolerance_steps: int = 100) -> Dict[str, object]:
    """Maximum-cardinality matching, then minimum total delay (deterministic min-cost max-flow).

    The candidate graph is tiny in practice; this implementation uses successive shortest
    augmenting paths (Bellman-Ford) with unit capacities.  It returns the same matched pairs as
    ``match_events_greedy`` when greedy is already maximal, and strictly more when it is not.
    """
    events = list(events)
    alarms = list(alarms)
    n_ev, n_al = len(events), len(alarms)
    edges = _candidates(events, alarms, int(delay_tolerance_steps))
    out = {"matched": [], "misses": [], "unmatched_alarms": [], "n_events": n_ev,
           "n_alarm_segments": n_al, "n_raw_alarm_segments": None}
    if n_ev == 0 or n_al == 0 or not edges:
        out["misses"] = [(int(s), int(e)) for s, e in events]
        out["unmatched_alarms"] = [(int(s), int(e)) for s, e in alarms]
        return out

    # min-cost max-flow on: S -> alarm -> event -> T
    S = n_al + n_ev
    T = S + 1
    N = T + 1
    graph: List[List[List[int]]] = [[] for _ in range(N)]  # [to, cap, cost, rev]

    def add(u: int, v: int, cap: int, cost: int) -> None:
        graph[u].append([v, cap, cost, len(graph[v])])
        graph[v].append([u, 0, -cost, len(graph[u]) - 1])

    for ai in range(n_al):
        add(S, ai, 1, 0)
    for (ai, ei), delay in sorted(edges.items()):
        add(ai, n_al + ei, 1, int(delay))
    for ei in range(n_ev):
        add(n_al + ei, T, 1, 0)

    flow = 0
    cost = 0
    while True:
        dist = [10 ** 18] * N
        in_queue = [False] * N
        prev_v = [-1] * N
        prev_e = [-1] * N
        dist[S] = 0
        queue = [S]
        in_queue[S] = True
        while queue:
            u = queue.pop(0)
            in_queue[u] = False
            for k, e in enumerate(graph[u]):
                v, cap, c, _rev = e
                if cap > 0 and dist[u] + c < dist[v]:
                    dist[v] = dist[u] + c
                    prev_v[v] = u
                    prev_e[v] = k
                    if not in_queue[v]:
                        queue.append(v)
                        in_queue[v] = True
        if dist[T] >= 10 ** 18:
            break
        # augment one unit (all capacities are 1)
        v = T
        while v != S:
            u, k = prev_v[v], prev_e[v]
            e = graph[u][k]
            e[1] -= 1
            graph[v][e[3]][1] += 1
            v = u
        flow += 1
        cost += dist[T]
    out["flow"] = flow
    out["total_delay"] = cost

    used_events = set()
    used_alarms = set()
    for ai in range(n_al):
        for e in graph[ai]:
            v, cap, _c, _rev = e
            if n_al <= v < n_al + n_ev and cap == 0:  # edge used (capacity consumed)
                ei = v - n_al
                if ai not in used_alarms and ei not in used_events:
                    used_alarms.add(ai)
                    used_events.add(ei)
                    al_start = alarms[ai][0]
                    ev_start = events[ei][0]
                    out["matched"].append({
                        "event_id": int(ei), "event_start": int(events[ei][0]),
                        "event_end": int(events[ei][1]),
                        "alarm_id": int(ai), "alarm_start": int(alarms[ai][0]),
                        "alarm_end": int(alarms[ai][1]),
                        "delay": int(al_start - ev_start), "match_type": "on_time",
                    })
    out["matched"].sort(key=lambda r: r["event_start"])
    out["misses"] = [(int(s), int(e)) for i, (s, e) in enumerate(events) if i not in used_events]
    out["unmatched_alarms"] = [(int(s), int(e)) for i, (s, e) in enumerate(alarms)
                               if i not in used_alarms]
    return out


def match_events_greedy(events: Sequence[Pair], alarms: Sequence[Pair],
                        delay_tolerance_steps: int = 100) -> Dict[str, object]:
    """Legacy greedy matcher (kept only to demonstrate where greedy is not maximal)."""
    events = list(events)
    alarms = list(alarms)
    used = [False] * len(alarms)
    matched = []
    for ei, (ev_start, _ev_end) in enumerate(events):
        for ai, (al_start, _al_end) in enumerate(alarms):
            if used[ai]:
                continue
            if ev_start <= al_start <= ev_start + delay_tolerance_steps:
                used[ai] = True
                matched.append({"event_id": ei, "alarm_id": ai,
                                "delay": int(al_start - ev_start)})
                break
    return {"matched": matched, "n_matched": len(matched)}


# ------------------------------------------------------------------ metrics
def event_metrics(labels: np.ndarray, alarm: np.ndarray, config: Optional[dict] = None) -> Dict[str, object]:
    """Full event-level metric block (point adjustment is never applied)."""
    cfg = {"merge_gap_steps": 5, "delay_tolerance_steps": 100, "minimum_events": 5}
    if config:
        cfg.update({k: config[k] for k in cfg if k in config})
    events = extract_events(labels)
    raw_segments = raw_alarm_segments(alarm)
    segments = merge_alarms(alarm, int(cfg["merge_gap_steps"]))
    m = match_events(events, segments, int(cfg["delay_tolerance_steps"]))
    n_ev, n_seg = m["n_events"], m["n_alarm_segments"]
    matched = m["matched"]
    delays = [x["delay"] for x in matched]
    recall = len(matched) / n_ev if n_ev else None
    precision = len(matched) / n_seg if n_seg else None
    return {
        "n_events": n_ev,
        "n_matched_events": len(matched),
        "n_missed_events": len(m["misses"]),
        "n_raw_alarm_segments": len(raw_segments),
        "n_merged_alarm_segments": n_seg,
        "n_matched_alarm_segments": len(matched),
        "n_unmatched_alarm_segments": len(m["unmatched_alarms"]),
        "event_recall": recall,
        "event_precision": precision,
        "mean_detection_delay": float(np.mean(delays)) if delays else None,
        "median_detection_delay": float(np.median(delays)) if delays else None,
        "delays": delays,
        "matched": matched,
        "misses": m["misses"],
        "unmatched_alarms": m["unmatched_alarms"],
        "descriptive_only": bool(n_ev < int(cfg["minimum_events"])),
        "point_adjust": False,
        "matching_algorithm": "maximum_cardinality_min_total_delay",
        "hit_window": "alarm_start in [event_start, event_start + delay_tolerance_steps]",
        "late_alarms_policy": "alarms starting after the window are not counted as hits",
        "bootstrap_scope": "event recall only",
    }


def event_bootstrap_recall(labels: np.ndarray, alarm: np.ndarray, config: Optional[dict] = None,
                           n_reps: int = 5000, seed: int = 2026) -> Dict[str, object]:
    """Event-level bootstrap of **recall only** (not precision or delay)."""
    cfg = dict(config or {})
    merge_gap = int(cfg.get("merge_gap_steps", 5))
    tol = int(cfg.get("delay_tolerance_steps", 100))
    events = extract_events(labels)
    segments = merge_alarms(alarm, merge_gap)
    m = match_events(events, segments, tol)
    if not events:
        return {"n_events": 0, "estimable": False, "reason": "no labelled events",
                "bootstrap_scope": "event recall only"}
    matched_ids = {x["event_id"] for x in m["matched"]}
    flags = np.array([1.0 if i in matched_ids else 0.0 for i in range(len(events))])
    rng = np.random.default_rng(seed)
    vals = np.empty(int(n_reps), dtype=np.float64)
    for r in range(int(n_reps)):
        idx = rng.integers(0, len(events), len(events))
        vals[r] = flags[idx].mean()
    return {"n_events": len(events), "estimable": len(events) >= 2,
            "recall": float(flags.mean()),
            "ci_low": float(np.quantile(vals, 0.025)),
            "ci_high": float(np.quantile(vals, 0.975)),
            "n_reps": int(n_reps), "bootstrap_scope": "event recall only"}


def alarms_from_scores(scores: np.ndarray, threshold: float) -> np.ndarray:
    s = np.asarray(scores, dtype=np.float64)
    return s >= float(threshold)
