"""Event-level definitions, alarm merging and matching rules.

Frozen rules (mirrored in docs/DATA_PROTOCOL.md §9 and docs/BASELINE_PROTOCOL.md §4)
-----------------------------------------------------------------------------------
Ground-truth event
    A maximal run of consecutive ``label == 1`` steps ``[start, end]`` (inclusive).
    Events are never merged across a gap, because the provided labels define the events.

Alarm
    A maximal run of consecutive predicted-positive steps.  Two alarm runs separated by
    a gap of at most ``merge_gap`` steps are merged into a single alarm event, where
    ``merge_gap`` is fixed per experiment (default 0 = only adjacent positives fuse).
    This is the *repeat-alarm* rule: further alarms inside an already-alarmed event are
    not counted as new detections and do not add to the false-alarm count.

Event detected
    A ground-truth event is detected iff at least one alarm step falls inside
    ``[start, end]`` (the event window).  Detection *before* the event start does not
    count as detection of that event (it is a false alarm).

First-detection delay
    ``min{alarm t in [start, end]} - start`` in steps.  Undetected events are excluded
    from the delay summary and counted separately.

False alarm rate
    ``1e4 * (# alarm steps with label==0) / (# normal steps)`` — "false alarms per
    10,000 normal timesteps".  Computed on the final test split only.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence

import numpy as np


@dataclass(frozen=True)
class Event:
    start: int
    end: int  # inclusive

    @property
    def length(self) -> int:
        return self.end - self.start + 1

    def as_dict(self) -> Dict[str, int]:
        return {"start": int(self.start), "end": int(self.end), "length": int(self.length)}


def _runs(binary: np.ndarray) -> List[Event]:
    b = np.asarray(binary).astype(bool)
    if b.ndim != 1:
        raise ValueError("expected a 1-D binary array")
    if not b.any():
        return []
    padded = np.concatenate(([False], b, [False]))
    diff = np.diff(padded.astype(np.int8))
    starts = np.flatnonzero(diff == 1)
    ends = np.flatnonzero(diff == -1) - 1
    return [Event(int(s), int(e)) for s, e in zip(starts, ends)]


def label_events(labels: np.ndarray) -> List[Event]:
    """Ground-truth events = maximal runs of label == 1 (no gap merging)."""
    return _runs(labels)


def alarm_events(alarms: np.ndarray, merge_gap: int = 0) -> List[Event]:
    """Alarm runs, merging runs separated by <= ``merge_gap`` normal steps."""
    base = _runs(alarms)
    if merge_gap <= 0 or len(base) <= 1:
        return base
    merged = [base[0]]
    for ev in base[1:]:
        prev = merged[-1]
        if ev.start - prev.end - 1 <= merge_gap:
            merged[-1] = Event(prev.start, max(prev.end, ev.end))
        else:
            merged.append(ev)
    return merged


def event_detection(labels: np.ndarray, alarms: np.ndarray, merge_gap: int = 0) -> Dict[str, object]:
    """Event-level recall + first-detection delays under the frozen matching rule."""
    events = label_events(labels)
    alarms = np.asarray(alarms).astype(bool)
    detected, delays, missed = 0, [], []
    for ev in events:
        idx = np.flatnonzero(alarms[ev.start: ev.end + 1])
        if idx.size:
            detected += 1
            delays.append(int(idx[0]))
        else:
            missed.append(ev.as_dict())
    total = len(events)
    return {
        "n_events": total,
        "n_detected": detected,
        "event_recall": (detected / total) if total else float("nan"),
        "first_detection_delays": delays,
        "mean_first_detection_delay": float(np.mean(delays)) if delays else float("nan"),
        "median_first_detection_delay": float(np.median(delays)) if delays else float("nan"),
        "max_first_detection_delay": float(np.max(delays)) if delays else float("nan"),
        "missed_events": missed,
        "merge_gap": int(merge_gap),
    }


def false_alarm_stats(labels: np.ndarray, alarms: np.ndarray, merge_gap: int = 0) -> Dict[str, object]:
    """Step-level false alarms and false alarms per 10,000 normal steps."""
    labels = np.asarray(labels).astype(bool)
    alarms = np.asarray(alarms).astype(bool)
    normal = ~labels
    n_normal = int(normal.sum())
    fp_steps = int(np.logical_and(alarms, normal).sum())
    alarm_ev = alarm_events(alarms, merge_gap=merge_gap)
    fp_alarm_events = 0
    for ev in alarm_ev:
        if not labels[ev.start: ev.end + 1].any():
            fp_alarm_events += 1
    return {
        "n_normal_steps": n_normal,
        "fp_steps": fp_steps,
        "far_per_10k_normal": (1e4 * fp_steps / n_normal) if n_normal else float("nan"),
        "n_alarm_events": len(alarm_ev),
        "fp_alarm_events": fp_alarm_events,
        "merge_gap": int(merge_gap),
    }


def event_coverage_overlap(labels: np.ndarray, alarms: np.ndarray) -> float:
    """Fraction of anomalous steps that are alarmed (descriptive, not an event metric)."""
    labels = np.asarray(labels).astype(bool)
    alarms = np.asarray(alarms).astype(bool)
    n = int(labels.sum())
    return float(np.logical_and(labels, alarms).sum() / n) if n else float("nan")


def summarize_events(events: Sequence[Event]) -> Dict[str, object]:
    if not events:
        return {"n_events": 0}
    lengths = np.array([e.length for e in events])
    gaps = np.array([events[i + 1].start - events[i].end - 1 for i in range(len(events) - 1)])
    out = {
        "n_events": len(events),
        "total_positive_steps": int(lengths.sum()),
        "length": {
            "min": int(lengths.min()),
            "median": float(np.median(lengths)),
            "mean": float(lengths.mean()),
            "max": int(lengths.max()),
        },
    }
    if gaps.size:
        out["gap"] = {
            "min": int(gaps.min()),
            "median": float(np.median(gaps)),
            "max": int(gaps.max()),
        }
    return out


def event_labels_from_binary(labels: np.ndarray) -> np.ndarray:
    """Point-level event annotation: each anomalous step carries its event id (1-based)."""
    events = label_events(labels)
    out = np.zeros(len(labels), dtype=np.int32)
    for i, ev in enumerate(events, start=1):
        out[ev.start: ev.end + 1] = i
    return out
