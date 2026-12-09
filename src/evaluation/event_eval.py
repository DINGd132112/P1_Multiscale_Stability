"""Event-level evaluation for Paper 1 (point adjustment DISABLED).

Definitions are frozen in the preregistration (`evaluation.event_evaluation`):

* **event** — a maximal contiguous run of ``label == 1`` in the official test split;
* **alarm segment** — a maximal contiguous run of ``alarm == True`` after merging segments whose
  gap is ``<= merge_gap_steps``;
* **match** — an alarm segment matches an event when it overlaps the event or starts within
  ``delay_tolerance_steps`` after the event start; each event and each alarm segment can be matched
  at most once (no double counting);
* **detection delay** — ``max(0, alarm_start - event_start)`` for matched pairs; misses are censored.

No labels are used for scoring or threshold selection; this module only *evaluates* an existing
binary alarm sequence.
"""
from __future__ import annotations

from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np

Pair = Tuple[int, int]  # inclusive [start, end]


def extract_events(labels: np.ndarray) -> List[Pair]:
    """Maximal contiguous runs of ``label == 1`` as inclusive ``(start, end)`` pairs."""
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


def merge_alarms(alarm: np.ndarray, merge_gap_steps: int = 5) -> List[Pair]:
    """Merge contiguous alarm runs separated by at most ``merge_gap_steps`` steps."""
    a = np.asarray(alarm).astype(bool)
    if a.ndim != 1:
        raise ValueError("alarm must be 1-D")
    if merge_gap_steps < 0:
        raise ValueError("merge_gap_steps must be >= 0")
    raw: List[Pair] = []
    n = a.size
    i = 0
    while i < n:
        if a[i]:
            start = i
            while i + 1 < n and a[i + 1]:
                i += 1
            raw.append((start, i))
        i += 1
    merged: List[Pair] = []
    for seg in raw:
        if merged and seg[0] - merged[-1][1] - 1 <= merge_gap_steps:
            merged[-1] = (merged[-1][0], seg[1])
        else:
            merged.append(seg)
    return merged


def match_events(events: Sequence[Pair], alarms: Sequence[Pair],
                 delay_tolerance_steps: int = 100) -> Dict[str, object]:
    """Greedy one-to-one matching preserving event order (no double counting)."""
    events = list(events)
    alarms = list(alarms)
    used = [False] * len(alarms)
    matched: List[Dict[str, int]] = []
    misses: List[Pair] = []
    for ev_start, ev_end in events:
        choice: Optional[int] = None
        for k, (al_start, al_end) in enumerate(alarms):
            if used[k]:
                continue
            overlaps = not (al_end < ev_start or al_start > ev_end)
            starts_in_window = ev_start <= al_start <= ev_end + delay_tolerance_steps
            if overlaps or starts_in_window:
                choice = k
                break
        if choice is None:
            misses.append((ev_start, ev_end))
            continue
        used[choice] = True
        al_start, _ = alarms[choice]
        matched.append({"event_start": ev_start, "event_end": ev_end,
                        "alarm_start": al_start, "alarm_end": alarms[choice][1],
                        "delay": int(max(0, al_start - ev_start))})
    unmatched_alarms = [alarms[k] for k, u in enumerate(used) if not u]
    return {"matched": matched, "misses": misses, "unmatched_alarms": unmatched_alarms,
            "n_events": len(events), "n_alarm_segments": len(alarms)}


def event_metrics(labels: np.ndarray, alarm: np.ndarray, config: Optional[dict] = None) -> Dict[str, object]:
    """Full event-level metric block (point adjustment is never applied)."""
    cfg = {"merge_gap_steps": 5, "delay_tolerance_steps": 100, "minimum_events": 5}
    if config:
        cfg.update({k: config[k] for k in cfg if k in config})
    events = extract_events(labels)
    segments = merge_alarms(alarm, int(cfg["merge_gap_steps"]))
    m = match_events(events, segments, int(cfg["delay_tolerance_steps"]))
    n_ev = m["n_events"]
    n_seg = m["n_alarm_segments"]
    recall = (len(m["matched"]) / n_ev) if n_ev else None
    precision = (len(m["matched"]) / n_seg) if n_seg else None
    delays = [x["delay"] for x in m["matched"]]
    return {
        "n_events": n_ev,
        "n_alarm_segments": n_seg,
        "n_matched": len(m["matched"]),
        "n_missed_events": len(m["misses"]),
        "n_unmatched_alarms": len(m["unmatched_alarms"]),
        "event_recall": recall,
        "event_precision": precision,
        "mean_detection_delay": float(np.mean(delays)) if delays else None,
        "median_detection_delay": float(np.median(delays)) if delays else None,
        "descriptive_only": bool(n_ev < int(cfg["minimum_events"])),
        "point_adjust": False,
        "matched": m["matched"],
        "misses": m["misses"],
        "unmatched_alarms": m["unmatched_alarms"],
    }


def event_bootstrap_recall(labels: np.ndarray, alarm: np.ndarray, config: Optional[dict] = None,
                           n_reps: int = 5000, seed: int = 2026) -> Dict[str, object]:
    """Event-level bootstrap of recall (resampling label events with replacement)."""
    cfg = dict(config or {})
    merge_gap = int(cfg.get("merge_gap_steps", 5))
    tol = int(cfg.get("delay_tolerance_steps", 100))
    events = extract_events(labels)
    segments = merge_alarms(alarm, merge_gap)
    m = match_events(events, segments, tol)
    if not events:
        return {"n_events": 0, "estimable": False, "reason": "no labelled events"}
    matched_flags = np.zeros(len(events), dtype=np.float64)
    matched_starts = {x["event_start"] for x in m["matched"]}
    for i, (s, _e) in enumerate(events):
        matched_flags[i] = 1.0 if s in matched_starts else 0.0
    rng = np.random.default_rng(seed)
    vals = np.empty(int(n_reps), dtype=np.float64)
    for r in range(int(n_reps)):
        idx = rng.integers(0, len(events), len(events))
        vals[r] = matched_flags[idx].mean()
    return {"n_events": len(events), "estimable": len(events) >= 2,
            "recall": float(matched_flags.mean()),
            "ci_low": float(np.quantile(vals, 0.025)),
            "ci_high": float(np.quantile(vals, 0.975)),
            "n_reps": int(n_reps)}


def alarms_from_scores(scores: np.ndarray, threshold: float) -> np.ndarray:
    s = np.asarray(scores, dtype=np.float64)
    return s >= float(threshold)
