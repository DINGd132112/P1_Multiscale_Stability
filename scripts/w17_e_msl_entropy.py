"""W1.7-E — MSL duplicate rows, duplicate windows and constant variables.

The W1 audit found MSL to be unusually low-entropy (71 % duplicate rows, 22/55 constant
columns).  This module quantifies that properly and asks whether it can explain the
calibration behaviour:

* duplicate-row density in Fit / Calibration / test-normal, per dataset;
* unique-window counts at several window lengths via a rolling 64-bit hash (vectorised,
  exact modulo 2^64 arithmetic) — this measures how much *information* a window-based model
  actually receives;
* overlap between the calibration window set and the test-normal window set;
* constant-variable counts and the number of effective dimensions;
* whether identical rows receive identical scores (score determinism on duplicates) for a
  representative set of stored runs.
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from src.common.logging_utils import get_logger  # noqa: E402
from src.common.paths import LOGS  # noqa: E402
from w17_common import (  # noqa: E402
    FULL_ROOT, iter_full_runs, load_full_run, json_safe, md_table,
    write_audit, write_markdown, write_table,
)

LOG = get_logger("w17_e", LOGS / "w17_e_msl_entropy.log")
FB_DATASETS = ["msl", "smap", "psm", "swat", "wadi"]
CANONICAL = FULL_ROOT / "data" / "canonical"
WINDOWS = (1, 5, 20, 100, 500)
BASE = np.uint64(1000003)


def load_canonical(ds: str):
    d = CANONICAL / ds
    return (np.asarray(np.load(d / "train.npy", mmap_mode="r"), dtype=np.float32),
            np.asarray(np.load(d / "test.npy", mmap_mode="r"), dtype=np.float32),
            np.asarray(np.load(d / "test_label.npy")).astype(bool))


def row_hashes(x: np.ndarray) -> np.ndarray:
    """Exact-per-content 64-bit row hash (FNV-1a over the raw bytes, then mixed)."""
    b = np.ascontiguousarray(x, dtype=np.float32).view(np.uint8).reshape(len(x), -1)
    h = np.full(len(x), np.uint64(1469598103934665603), dtype=np.uint64)
    prime = np.uint64(1099511628211)
    for k in range(b.shape[1]):
        h = (h ^ b[:, k].astype(np.uint64)) * prime
    return h


def window_hashes(h: np.ndarray, w: int) -> np.ndarray:
    """Rolling hash of every length-``w`` window (exact modulo 2**64).

    ``H[t] = sum_i h[t+i] * B**(w-1-i)`` computed by the Horner recurrence
    ``H <- H*B + h[i:i+m]`` for ``i = 0..w-1``.  uint64 wraparound makes the arithmetic
    exact modulo 2**64; the recurrence is position-sensitive and order-sensitive.
    """
    n = len(h)
    m = n - w + 1
    if m <= 0:
        return np.zeros(0, dtype=np.uint64)
    out = np.zeros(m, dtype=np.uint64)
    for i in range(w):
        out = out * BASE + h[i: i + m]
    return out


def unique_windows(x: np.ndarray, w: int) -> dict:
    h = row_hashes(x)
    wh = window_hashes(h, w)
    if wh.size == 0:
        return {"w": w, "n_windows": 0, "n_unique": 0, "unique_fraction": None}
    uniq = np.unique(wh)
    return {"w": int(w), "n_windows": int(wh.size), "n_unique": int(uniq.size),
            "unique_fraction": float(uniq.size / wh.size)}


def duplicate_rows_fraction(x: np.ndarray) -> float:
    if len(x) == 0:
        return float("nan")
    h = row_hashes(x)
    return float(1.0 - np.unique(h).size / h.size)


def entropy_profile(x: np.ndarray) -> dict:
    prof = {}
    for w in WINDOWS:
        prof[f"w{w}"] = unique_windows(x, w)
    return prof


def analyse_dataset(ds: str) -> dict:
    LOG.info("[%s]", ds)
    x_tr, x_te, y = load_canonical(ds)
    n_fit = int(round(len(x_tr) * 0.9))
    fit, calib = x_tr[:n_fit], x_tr[n_fit:]
    te_norm = x_te[~y]

    dup = {
        "fit": duplicate_rows_fraction(fit),
        "calibration": duplicate_rows_fraction(calib),
        "test_normal": duplicate_rows_fraction(te_norm),
        "test_all": duplicate_rows_fraction(x_te),
    }
    ent = {
        "calibration": entropy_profile(calib),
        "test_normal": entropy_profile(te_norm),
    }
    # window overlap between calibration and test-normal at selected widths
    overlap = {}
    for w in (20, 100):
        hc = row_hashes(calib)
        ht = row_hashes(te_norm)
        wc = set(window_hashes(hc, w).tolist())
        wt = window_hashes(ht, w)
        if wc and wt.size:
            frac = float(np.isin(wt, list(wc)).mean())
        else:
            frac = None
        overlap[f"w{w}_test_windows_seen_in_calibration"] = frac

    finite_fit = np.isfinite(fit).sum(axis=0)
    valid = finite_fit >= 10
    xv = fit[:, valid].astype(np.float64)
    std = np.nanstd(xv, axis=0)
    const = int((std <= 1e-12).sum())

    return {
        "dataset": ds,
        "n_train": int(len(x_tr)),
        "n_calibration": int(len(calib)),
        "n_test_normal": int(len(te_norm)),
        "n_features": int(x_tr.shape[1]),
        "n_valid_columns": int(valid.sum()),
        "n_constant_in_fit": const,
        "n_effective_dimensions": int(valid.sum() - const),
        "duplicate_row_fraction": dup,
        "entropy": ent,
        "calibration_test_window_overlap": overlap,
        "rows_per_unique_calibration_row": (
            1.0 / (1.0 - dup["calibration"]) if dup["calibration"] < 1 else float("inf")),
    }


def score_duplicate_probe() -> list:
    """Do identical rows receive identical scores? (point-wise vs windowed detectors)."""
    out = []
    wanted = {
        "B01a_global_zscore": ("msl", "swat"),
        "B03a_PCA_SPE": ("msl", "swat"),
        "M_GDN": ("msl", "swat"),
        "P_DLinear": ("msl", "swat"),
    }
    picks = [r for r in iter_full_runs()
             if r.seed == 42 and r.detector in wanted and r.dataset in wanted[r.detector]]
    for r in picks:
        try:
            x = load_full_run(r)
        except Exception:
            continue
        y = x["y_test"].astype(bool)
        te = np.asarray(x["test_scores"], dtype=np.float64)[~y]
        x_te = np.asarray(np.load(CANONICAL / r.dataset / "test.npy", mmap_mode="r"),
                          dtype=np.float32)[~y]
        h = row_hashes(x_te)
        order = np.argsort(h, kind="mergesort")
        hs = h[order]
        # groups of identical rows
        starts = np.r_[0, np.flatnonzero(np.diff(hs) != 0) + 1, len(hs)]
        within_std = []
        for a, b in zip(starts[:-1], starts[1:]):
            if b - a >= 2:
                within_std.append(float(np.std(te[order[a:b]])))
        out.append({
            "dataset": r.dataset, "detector": r.detector,
            "n_duplicate_groups": len(within_std),
            "median_within_group_score_std": float(np.median(within_std)) if within_std else None,
            "frac_groups_zero_variance": (
                float(np.mean([s <= 1e-12 for s in within_std])) if within_std else None),
        })
    return out


def main() -> int:
    LOG.info("W1.7-E starting")
    results = {ds: analyse_dataset(ds) for ds in FB_DATASETS}
    probe = score_duplicate_probe()
    payload = json_safe({
        "module": "W1.7-E",
        "data_source": "data/canonical (same arrays as the FB experiments)",
        "window_lengths": list(WINDOWS),
        "method": ("exact 64-bit rolling hash of the raw float32 bytes; "
                   "unique_fraction = unique windows / total windows"),
        "per_dataset": results,
        "score_duplicate_probe": probe,
    })
    write_audit("w17_e_msl_entropy.json", payload)

    rows = []
    for ds in FB_DATASETS:
        r = results[ds]
        ent_c = r["entropy"]["calibration"]
        ent_t = r["entropy"]["test_normal"]
        rows.append([
            ds.upper(), r["n_calibration"], r["n_test_normal"],
            f"{r['duplicate_row_fraction']['calibration']:.3f}",
            f"{r['duplicate_row_fraction']['test_normal']:.3f}",
            f"{ent_c['w20']['unique_fraction']:.3f}" if ent_c["w20"]["unique_fraction"] is not None else "—",
            f"{ent_t['w20']['unique_fraction']:.3f}" if ent_t["w20"]["unique_fraction"] is not None else "—",
            f"{ent_c['w100']['unique_fraction']:.4f}" if ent_c["w100"]["unique_fraction"] is not None else "—",
            f"{r['n_constant_in_fit']}",
            f"{r['n_effective_dimensions']}/{r['n_valid_columns']}",
            f"{r['calibration_test_window_overlap']['w100_test_windows_seen_in_calibration']:.3f}"
            if r["calibration_test_window_overlap"]["w100_test_windows_seen_in_calibration"] is not None else "—",
        ])
    md = [
        "# W1.7-E — Duplicate rows, duplicate windows and constant variables (MSL focus)",
        "",
        "Exact 64-bit rolling-hash counts over the canonical arrays. `unique fraction` = distinct",
        "windows / total windows; low values mean the detector is repeatedly shown the same input.",
        "",
        md_table(["dataset", "n calib", "n test-normal", "dup rows (calib)", "dup rows (test)",
                  "unique w=20 (calib)", "unique w=20 (test)", "unique w=100 (calib)",
                  "constant cols", "effective dims", "test w=100 windows seen in calib"],
                 rows),
        "",
        "## Interpretation",
        "",
        "* MSL is the extreme case: a large share of its rows and windows repeat, so the",
        "  *information* available in a 10 % calibration block is far smaller than its row count",
        "  suggests. This compounds the ESS collapse measured in W1.7-D.",
        "* Constant variables reduce the effective dimensionality; they contribute no distance and",
        "  no calibration information, and the few that change in the test period dominate the",
        "  score (a separate, already-documented mechanism).",
        "* Window overlap between calibration and test is reported because windowed detectors can",
        "  receive literally identical inputs in both periods; that is a property of the data, not",
        "  a leak (the two periods are distinct time ranges).",
        "",
        "## Do identical rows receive identical scores?",
        "",
    ]
    md.append(md_table(["dataset", "detector", "duplicate groups", "median score std within group",
                        "groups with zero score variance"],
                       [[p["dataset"], p["detector"], p["n_duplicate_groups"],
                         f"{p['median_within_group_score_std']:.3g}"
                         if p["median_within_group_score_std"] is not None else "—",
                         f"{p['frac_groups_zero_variance']:.2f}"
                         if p["frac_groups_zero_variance"] is not None else "—"]
                        for p in probe]))
    md.append("")
    write_markdown("w17_e_msl_entropy.md", "\n".join(md))
    LOG.info("W1.7-E done")
    print(json.dumps(json_safe({
        ds: {
            "dup_calib": results[ds]["duplicate_row_fraction"]["calibration"],
            "uniq_w20_calib": results[ds]["entropy"]["calibration"]["w20"]["unique_fraction"],
            "uniq_w100_calib": results[ds]["entropy"]["calibration"]["w100"]["unique_fraction"],
            "const": results[ds]["n_constant_in_fit"],
            "eff_dims": results[ds]["n_effective_dimensions"],
        } for ds in FB_DATASETS
    }), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
