"""Shared helpers for the independent W1.7-R review.

Deliberately independent of the W1.7 audit code: the review re-implements its own loaders,
rank statistics and bootstrap so that a bug in `src/audit/calibration_transfer.py` cannot be
inherited.  Only standard scientific libraries (numpy/scipy) and read-only file access are used.

Nothing in this package writes to the audited projects except under `reports/w1_7_review/`.
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Optional

import numpy as np

# ---------------------------------------------------------------- paths
P1_ROOT = Path(r"D:/第三篇论文/P1_Multiscale_Stability")
FB_ROOT = Path(r"D:/第三篇论文")
REVIEW_ROOT = P1_ROOT / "reports" / "w1_7_review"
R_DOCS = REVIEW_ROOT / "docs"
R_RESULTS = REVIEW_ROOT / "results"
R_LOGS = REVIEW_ROOT / "logs"
W17_AUDIT = P1_ROOT / "results" / "audit"
W17_TABLES = P1_ROOT / "results" / "tables"
W17_SCRIPTS = P1_ROOT / "scripts"

FB_SCORES = FB_ROOT / "results" / "raw_scores"
FB_METRICS = FB_ROOT / "results" / "metrics"
FB_RUNS_INDEX = FB_METRICS / "runs_index.jsonl"
FB_CANONICAL = FB_ROOT / "data" / "canonical"
FB_PROTOCOL_YAML = FB_ROOT / "configs" / "protocol" / "eval.yaml"

FB_DATASETS = ["msl", "smap", "psm", "swat", "wadi"]
TARGET_FPR = 0.01


def ensure_review_dirs() -> None:
    for d in [REVIEW_ROOT, R_DOCS, R_RESULTS, R_LOGS,
              R_RESULTS / "r1_file_review", R_RESULTS / "r2_cluster_analysis",
              R_RESULTS / "r3_prefix_analysis", R_RESULTS / "r4_run_reconciliation",
              R_RESULTS / "r5_protocol_reconciliation"]:
        d.mkdir(parents=True, exist_ok=True)


# ---------------------------------------------------------------- io helpers
def read_json(path: Path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write_json(path: Path, obj) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(json_safe(obj), indent=2, ensure_ascii=False), encoding="utf-8")
    return path


def write_md(path: Path, text: str) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def write_csv(path: Path, header: List[str], rows: Iterable[Dict]) -> Path:
    import csv

    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=header, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow({k: (f"{v:.10g}" if isinstance(v, float) else v) for k, v in r.items()})
    tmp.replace(path)
    return path


def json_safe(obj):
    if isinstance(obj, dict):
        return {str(k): json_safe(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [json_safe(v) for v in obj]
    if isinstance(obj, np.ndarray):
        return json_safe(obj.tolist())
    if isinstance(obj, (np.floating, np.integer)):
        v = obj.item()
        return None if (isinstance(v, float) and not math.isfinite(v)) else v
    if isinstance(obj, float) and not math.isfinite(obj):
        return None
    return obj


def md_table(header: List[str], rows: List[List[object]]) -> str:
    lines = ["| " + " | ".join(header) + " |", "|" + "|".join(["---"] * len(header)) + "|"]
    for r in rows:
        lines.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(lines)


def fmt(v, nd: int = 4) -> str:
    if v is None:
        return "—"
    if isinstance(v, float):
        return f"{v:.{nd}g}"
    return str(v)


# ---------------------------------------------------------------- independent statistics
def rankdata(x: np.ndarray) -> np.ndarray:
    """Average ranks, ties handled (independent of scipy)."""
    x = np.asarray(x, dtype=np.float64)
    order = np.argsort(x, kind="mergesort")
    ranks = np.empty(len(x), dtype=np.float64)
    i = 0
    while i < len(x):
        j = i
        while j + 1 < len(x) and x[order[j + 1]] == x[order[i]]:
            j += 1
        avg = (i + j + 2) / 2.0
        ranks[order[i: j + 1]] = avg
        i = j + 1
    return ranks


def spearman(x, y) -> Dict[str, float]:
    """Spearman rho with average ranks; p-value via the t approximation and as a label only."""
    x = np.asarray(x, dtype=np.float64)
    y = np.asarray(y, dtype=np.float64)
    mask = np.isfinite(x) & np.isfinite(y)
    x, y = x[mask], y[mask]
    n = len(x)
    if n < 4:
        return {"rho": float("nan"), "p_t": float("nan"), "n": n}
    rx, ry = rankdata(x), rankdata(y)
    rx = rx - rx.mean()
    ry = ry - ry.mean()
    denom = math.sqrt(float(np.sum(rx ** 2)) * float(np.sum(ry ** 2)))
    rho = float(np.sum(rx * ry) / denom) if denom > 0 else float("nan")
    # t approximation, two-sided
    if abs(rho) >= 1.0:
        p = 0.0
    else:
        t = rho * math.sqrt((n - 2) / max(1e-12, 1 - rho ** 2))
        p = float(2.0 * (1.0 - _student_t_cdf(abs(t), n - 2)))
    return {"rho": rho, "p_t": p, "n": n}


def spearman_scipy(x, y) -> Dict[str, float]:
    """Second implementation (scipy) for cross-checking the in-house one."""
    from scipy.stats import spearmanr

    x = np.asarray(x, dtype=np.float64)
    y = np.asarray(y, dtype=np.float64)
    mask = np.isfinite(x) & np.isfinite(y)
    res = spearmanr(x[mask], y[mask])
    return {"rho": float(res.statistic), "p": float(res.pvalue), "n": int(mask.sum())}


def pearson(x, y) -> float:
    x = np.asarray(x, dtype=np.float64)
    y = np.asarray(y, dtype=np.float64)
    mask = np.isfinite(x) & np.isfinite(y)
    x, y = x[mask], y[mask]
    if len(x) < 3 or x.std() == 0 or y.std() == 0:
        return float("nan")
    return float(np.corrcoef(x, y)[0, 1])


def _student_t_cdf(t: float, df: int) -> float:
    """Student-t CDF via the incomplete beta function (no scipy dependency)."""
    if df <= 0:
        return float("nan")
    x = df / (df + t * t)
    ib = _betainc(df / 2.0, 0.5, x)
    return float(1.0 - 0.5 * ib)


def _betainc(a: float, b: float, x: float) -> float:
    """Regularised incomplete beta via continued fraction (Numerical Recipes style)."""
    if x <= 0:
        return 0.0
    if x >= 1:
        return 1.0
    lbeta = math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b)
    front = math.exp(lbeta + a * math.log(x) + b * math.log(1 - x))
    if x < (a + 1) / (a + b + 2):
        return front * _betacf(a, b, x) / a
    return 1.0 - math.exp(lbeta + b * math.log(1 - x) + a * math.log(x)) * _betacf(b, a, 1 - x) / b


def _betacf(a: float, b: float, x: float, max_iter: int = 200, eps: float = 3e-14) -> float:
    qab, qap, qam = a + b, a + 1.0, a - 1.0
    c = 1.0
    d = 1.0 - qab * x / qap
    d = 1.0 / (d if abs(d) > 1e-30 else 1e-30)
    h = d
    for m in range(1, max_iter + 1):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        d = 1.0 / (d if abs(d) > 1e-30 else 1e-30)
        c = 1.0 + aa / c
        c = c if abs(c) > 1e-30 else 1e-30
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        d = 1.0 / (d if abs(d) > 1e-30 else 1e-30)
        c = 1.0 + aa / c
        c = c if abs(c) > 1e-30 else 1e-30
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < eps:
            break
    return h


def bootstrap_ci_stat(values: np.ndarray, statistic, n_reps: int = 2000, seed: int = 20261209,
                      level: float = 0.95) -> Dict[str, float]:
    """Percentile bootstrap CI for an arbitrary statistic over a vector of cluster values."""
    rng = np.random.default_rng(seed)
    v = np.asarray(values, dtype=np.float64)
    v = v[np.isfinite(v)]
    if len(v) < 2:
        return {"point": float(v[0]) if len(v) else float("nan"),
                "ci_low": float("nan"), "ci_high": float("nan"), "n": int(len(v))}
    point = statistic(v)
    draws = np.empty(n_reps, dtype=np.float64)
    for i in range(n_reps):
        idx = rng.integers(0, len(v), size=len(v))
        draws[i] = statistic(v[idx])
    a = (1.0 - level) / 2.0
    return {
        "point": float(point),
        "ci_low": float(np.quantile(draws, a)),
        "ci_high": float(np.quantile(draws, 1 - a)),
        "mean": float(draws.mean()),
        "std": float(draws.std()),
        "n": int(len(v)),
        "n_reps": int(n_reps),
    }


def cluster_bootstrap_rho(df, cluster_col: str, n_reps: int = 2000, seed: int = 20261209,
                          level: float = 0.95) -> Dict[str, object]:
    """Cluster bootstrap of Spearman rho: resample whole clusters with replacement."""
    rng = np.random.default_rng(seed)
    clusters = sorted(df[cluster_col].unique())
    if len(clusters) < 3:
        return {"estimable": False, "n_clusters": len(clusters),
                "reason": "fewer than 3 clusters; cluster bootstrap is not informative"}
    groups = {c: df[df[cluster_col] == c] for c in clusters}
    point = spearman(df["q99_ratio"], df["test_fpr"])
    rhos, ns = [], []
    for _ in range(n_reps):
        pick = rng.integers(0, len(clusters), size=len(clusters))
        parts = [groups[clusters[i]] for i in pick]
        sub = {
            "q99_ratio": np.concatenate([p["q99_ratio"].to_numpy() for p in parts]),
            "test_fpr": np.concatenate([p["test_fpr"].to_numpy() for p in parts]),
        }
        r = spearman(sub["q99_ratio"], sub["test_fpr"])["rho"]
        if np.isfinite(r):
            rhos.append(r)
            ns.append(len(sub["q99_ratio"]))
    rhos = np.asarray(rhos)
    a = (1.0 - level) / 2.0
    return {
        "estimable": True,
        "n_clusters": len(clusters),
        "cluster_sizes": {c: int(len(groups[c])) for c in clusters},
        "point_rho": point["rho"],
        "point_p_t": point["p_t"],
        "n_runs": int(len(df)),
        "ci_low": float(np.quantile(rhos, a)),
        "ci_high": float(np.quantile(rhos, 1 - a)),
        "std": float(rhos.std()),
        "frac_rho_positive": float((rhos > 0).mean()),
        "n_reps_used": int(len(rhos)),
    }
