"""W1.3 data-quality audit computations.

All functions are pure (arrays in, dict out) so they can be unit-tested on synthetic data
without touching the real datasets.  Nothing here ever modifies the raw files.
"""
from __future__ import annotations

from typing import Dict, List, Optional

import numpy as np
import pandas as pd

from ..evaluation.events import label_events, summarize_events


# --------------------------------------------------------------------------- missing
def missing_and_inf(df: pd.DataFrame, columns: List[str]) -> Dict[str, object]:
    values = df.to_numpy(dtype=np.float64, copy=False)
    n_rows, n_cols = values.shape
    nan_mask = np.isnan(values)
    inf_mask = np.isinf(values)
    total = int(nan_mask.sum())
    per_col = [
        {"index": i, "column": columns[i], "count": int(nan_mask[:, i].sum()),
         "rate": float(nan_mask[:, i].mean())}
        for i in range(n_cols) if nan_mask[:, i].any()
    ]
    per_col.sort(key=lambda r: -r["count"])
    rows_with_nan = int(nan_mask.any(axis=1).sum())
    summary = {
        "n_rows": int(n_rows),
        "n_cols": int(n_cols),
        "total_missing": total,
        "overall_missing_rate": float(total / (n_rows * n_cols)) if n_rows * n_cols else 0.0,
        "n_columns_with_missing": int(nan_mask.any(axis=0).sum()),
        "columns_with_missing": [c["column"] for c in per_col],
        "top_missing_columns": per_col[:10],
        "rows_with_missing": rows_with_nan,
        "row_missing_rate": float(rows_with_nan / n_rows) if n_rows else 0.0,
        "n_inf": int(inf_mask.sum()),
        "n_scale_overflow": int(np.isinf(values[~nan_mask]).sum()),
    }
    return summary


def missing_run_pattern(df: pd.DataFrame, columns: List[str]) -> Dict[str, object]:
    """Are missing values isolated gaps or long blocks? (natural-gap characterisation)"""
    nan = np.isnan(df.to_numpy(dtype=np.float64, copy=False))
    run_lengths = []
    for j in range(nan.shape[1]):
        col = nan[:, j]
        if not col.any():
            continue
        # run-length encode the NaN mask
        idx = np.flatnonzero(col)
        breaks = np.flatnonzero(np.diff(idx) != 1)
        starts = np.r_[0, breaks + 1]
        ends = np.r_[breaks, len(idx) - 1]
        run_lengths.extend((ends - starts + 1).tolist())
    if not run_lengths:
        return {"status": "no_missing_values", "n_runs": 0}
    runs = np.array(run_lengths)
    return {
        "status": "computed",
        "n_runs": int(runs.size),
        "run_length": {
            "min": int(runs.min()), "median": float(np.median(runs)),
            "mean": float(runs.mean()), "max": int(runs.max()),
        },
        "n_runs_eq_1": int((runs == 1).sum()),
        "n_runs_gt_100": int((runs > 100).sum()),
    }


# --------------------------------------------------------------------------- constants
def constant_columns(train: np.ndarray, test: Optional[np.ndarray], columns: List[str]) -> Dict[str, object]:
    train = np.asarray(train, dtype=np.float64)
    out: Dict[str, object] = {"train": [], "test": []}
    # NaNs are ignored; a column is constant when all finite values are identical.
    for j in range(train.shape[1]):
        col = train[:, j]
        finite = col[np.isfinite(col)]
        if finite.size and np.nanmax(finite) == np.nanmin(finite):
            out["train"].append({"index": j, "column": columns[j], "value": float(finite[0])})
    if test is not None:
        test = np.asarray(test, dtype=np.float64)
        for j in range(test.shape[1]):
            col = test[:, j]
            finite = col[np.isfinite(col)]
            if finite.size and np.nanmax(finite) == np.nanmin(finite):
                out["test"].append({"index": j, "column": columns[j], "value": float(finite[0])})
    out["train_indices"] = [c["index"] for c in out["train"]]
    out["test_indices"] = [c["index"] for c in out["test"]]
    out["n_constant_train"] = len(out["train"])
    out["n_constant_test"] = len(out["test"])
    return out


# --------------------------------------------------------------------------- duplicates
def _row_hashes(df: pd.DataFrame) -> np.ndarray:
    import pandas.util as pdutil

    return pdutil.hash_pandas_object(df, index=False).to_numpy()


def duplicate_rows(df: pd.DataFrame) -> Dict[str, object]:
    h = _row_hashes(df)
    n = int(len(h))
    n_unique = int(len(np.unique(h)))
    return {
        "n_rows": n,
        "n_unique_rows": n_unique,
        "n_duplicate_rows": n - n_unique,
        "duplicate_rate": float((n - n_unique) / n) if n else 0.0,
    }


def consecutive_repeats(df: pd.DataFrame) -> Dict[str, object]:
    """Fraction of rows identical to the immediately preceding row (stuck-sensor proxy)."""
    h = _row_hashes(df)
    if len(h) < 2:
        return {"n_rows": int(len(h)), "n_consecutive_repeats": 0, "rate": 0.0}
    rep = int((h[1:] == h[:-1]).sum())
    return {
        "n_rows": int(len(h)),
        "n_consecutive_repeats": rep,
        "rate": float(rep / (len(h) - 1)),
    }


def row_overlap(train: pd.DataFrame, test: pd.DataFrame, columns: Optional[List[str]] = None) -> Dict[str, object]:
    """How many test rows are byte-identical to some training row.

    ``columns`` restricts the comparison (used to exclude constant columns, which otherwise
    inflate the overlap by making many physically different rows hash identically).
    """
    if columns is not None:
        train = train[columns]
        test = test[columns]
    ht = set(_row_hashes(train).tolist())
    hs = _row_hashes(test)
    n_overlap = int(np.isin(hs, list(ht)).sum())
    return {
        "n_columns_compared": int(train.shape[1]),
        "n_train_unique_row_hashes": int(len(ht)),
        "n_test_rows": int(len(hs)),
        "n_test_rows_identical_to_some_train_row": n_overlap,
        "overlap_rate": float(n_overlap / len(hs)) if len(hs) else 0.0,
    }


# --------------------------------------------------------------------------- extremes
def extreme_values(
    train: np.ndarray, test: np.ndarray, columns: List[str], z_threshold: float = 8.0
) -> Dict[str, object]:
    """Robust-z extremeness, with train statistics only (never test statistics)."""
    train = np.asarray(train, dtype=np.float64)
    test = np.asarray(test, dtype=np.float64)
    med = np.nanmedian(train, axis=0)
    q1 = np.nanpercentile(train, 25, axis=0)
    q3 = np.nanpercentile(train, 75, axis=0)
    iqr = q3 - q1
    scale = np.where(iqr > 0, iqr / 1.349, np.nanstd(train, axis=0))
    scale = np.where(scale > 0, scale, 1.0)
    z_train = np.abs(train - med) / scale
    z_test = np.abs(test - med) / scale
    per_col = []
    for j, name in enumerate(columns):
        zt = z_train[:, j]
        per_col.append(
            {
                "index": j,
                "column": name,
                "train_max_abs_robust_z": float(np.nanmax(zt)) if np.isfinite(zt).any() else float("nan"),
                "test_max_abs_robust_z": float(np.nanmax(z_test[:, j])) if np.isfinite(z_test[:, j]).any() else float("nan"),
                "train_n_beyond": int((zt > z_threshold).sum()),
                "test_n_beyond": int((z_test[:, j] > z_threshold).sum()),
            }
        )
    per_col.sort(key=lambda r: -(r["train_max_abs_robust_z"] if np.isfinite(r["train_max_abs_robust_z"]) else 0))
    return {
        "z_threshold": z_threshold,
        "scale_definition": "IQR/1.349 from the training split, std fallback when IQR==0",
        "train_columns_beyond": int(sum(c["train_n_beyond"] > 0 for c in per_col)),
        "test_columns_beyond": int(sum(c["test_n_beyond"] > 0 for c in per_col)),
        "n_values_beyond_train": int(sum(c["train_n_beyond"] for c in per_col)),
        "n_values_beyond_test": int(sum(c["test_n_beyond"] for c in per_col)),
        "top_train_extreme_columns": per_col[:10],
    }


def column_scale_report(train: np.ndarray, test: np.ndarray, columns: List[str]) -> Dict[str, object]:
    train = np.asarray(train, dtype=np.float64)
    test = np.asarray(test, dtype=np.float64)
    stats = []
    for j, name in enumerate(columns):
        tr = train[:, j]
        te = test[:, j]
        stats.append(
            {
                "index": j,
                "column": name,
                "train_min": float(np.nanmin(tr)), "train_max": float(np.nanmax(tr)),
                "train_mean": float(np.nanmean(tr)), "train_std": float(np.nanstd(tr)),
                "test_min": float(np.nanmin(te)), "test_max": float(np.nanmax(te)),
                "test_mean": float(np.nanmean(te)), "test_std": float(np.nanstd(te)),
                "is_binary_like": bool(
                    np.unique(tr[np.isfinite(tr)]).size <= 3
                ),
            }
        )
    stds = np.array([s["train_std"] for s in stats], dtype=float)
    positive = stds[stds > 0]
    return {
        "columns": stats,
        "n_binary_like": int(sum(s["is_binary_like"] for s in stats)),
        "std_range_ratio": float(positive.max() / positive.min()) if positive.size > 1 else None,
        "global_min": float(np.nanmin(train)), "global_max": float(np.nanmax(train)),
        "global_mean": float(np.nanmean(train)), "global_std": float(np.nanstd(train)),
    }


# --------------------------------------------------------------------------- labels
def label_report(labels: np.ndarray) -> Dict[str, object]:
    labels = np.asarray(labels).astype(np.int8)
    events = label_events(labels)
    rep = {
        "n_steps": int(len(labels)),
        "values": {str(v): int((labels == v).sum()) for v in np.unique(labels)},
        "n_positive": int(labels.sum()),
        "anomaly_rate": float(labels.mean()) if len(labels) else float("nan"),
        "n_events": len(events),
        "starts_at_positive": bool(labels[0] == 1) if len(labels) else False,
        "ends_at_positive": bool(labels[-1] == 1) if len(labels) else False,
        "first_positive_index": int(np.flatnonzero(labels)[0]) if labels.any() else None,
        "last_positive_index": int(np.flatnonzero(labels)[-1]) if labels.any() else None,
    }
    rep.update(summarize_events(events))
    return rep


def label_test_alignment(labels: np.ndarray, test_rows: int) -> Dict[str, object]:
    return {
        "label_length": int(len(labels)),
        "test_rows": int(test_rows),
        "lengths_match": bool(len(labels) == int(test_rows)),
        "alignment_method": "row-order alignment (the distributed label file is row-indexed to test.csv)",
        "timestamps_present": False,
    }


def missing_vs_label(test: pd.DataFrame, labels: np.ndarray) -> Dict[str, object]:
    """Distinguish natural missing values from anomaly labels in the labelled test split."""
    nan_rows = np.isnan(test.to_numpy(dtype=np.float64, copy=False)).any(axis=1)
    labels = np.asarray(labels).astype(bool)
    return {
        "nan_rows_total": int(nan_rows.sum()),
        "nan_rows_in_normal": int(np.logical_and(nan_rows, ~labels).sum()),
        "nan_rows_in_anomaly": int(np.logical_and(nan_rows, labels).sum()),
        "interpretation": (
            "missing values concentrated in the normal region are natural gaps; if they were "
            "label-driven they would concentrate in anomalous steps"
        ),
    }


# --------------------------------------------------------------------------- drift
def warmup_shift(train: np.ndarray, n_drop: int, columns: List[str]) -> Dict[str, object]:
    """Measure the distribution shift between the training head and the remainder.

    This is the evidence used to justify (or reject) dropping a warm-up block; it uses the
    training split only and never touches test labels.
    """
    train = np.asarray(train, dtype=np.float64)
    n_drop = int(n_drop)
    if n_drop <= 0 or n_drop >= len(train):
        return {"applied": False, "n_rows_dropped": 0}
    head = train[:n_drop]
    rest = train[n_drop:]
    rest_mean = np.nanmean(rest, axis=0)
    rest_std = np.nanstd(rest, axis=0)
    scale = np.where(rest_std > 0, rest_std, 1.0)
    shift = np.abs(np.nanmean(head, axis=0) - rest_mean) / scale
    return {
        "applied": True,
        "n_rows_dropped": n_drop,
        "frac_rows_dropped": float(n_drop / len(train)),
        "median_abs_mean_shift_sigma": float(np.nanmedian(shift)),
        "max_abs_mean_shift_sigma": float(np.nanmax(shift)),
        "frac_columns_shift_gt_1sigma": float((shift > 1.0).mean()),
        "top_shifted_columns": [
            {"column": columns[j], "shift_sigma": float(shift[j])}
            for j in np.argsort(-shift)[:10]
        ],
    }


def stuck_sensor_report(train: np.ndarray, test: np.ndarray, columns: List[str]) -> Dict[str, object]:
    """Per-column fraction of zero first differences (stuck / quantised sensors)."""
    train = np.asarray(train, dtype=np.float64)
    test = np.asarray(test, dtype=np.float64)
    out = []
    for j, name in enumerate(columns):
        d_tr = np.diff(train[:, j])
        d_te = np.diff(test[:, j])
        out.append(
            {
                "column": name,
                "train_zero_diff_rate": float(np.mean(d_tr == 0)) if d_tr.size else float("nan"),
                "test_zero_diff_rate": float(np.mean(d_te == 0)) if d_te.size else float("nan"),
            }
        )
    rates = np.array([o["train_zero_diff_rate"] for o in out], dtype=float)
    return {
        "n_columns": len(out),
        "n_always_stuck_train": int(np.sum(rates >= 0.999)),
        "n_mostly_stuck_train_gt_0.9": int(np.sum(rates > 0.9)),
        "top_stuck_columns": sorted(out, key=lambda o: -o["train_zero_diff_rate"])[:10],
    }


# --------------------------------------------------------------------------- assembly
def timestamp_audit() -> Dict[str, object]:
    """The distributed CSVs contain no timestamp column; timestamp checks are not evaluable."""
    return {
        "status": "NOT_EVALUABLE",
        "reason": "no timestamp column exists in the distributed train/test CSVs",
        "checks_not_evaluable": [
            "duplicate timestamps",
            "out-of-order timestamps",
            "cross-file time continuity / gaps",
            "sampling-interval verification from data",
        ],
        "consequence": (
            "timestamps are assumed implicit (row order, fixed documented sampling interval); "
            "see docs/DATA_PROTOCOL.md for the limitation and its impact on online claims"
        ),
    }
