"""Shared IO and helpers for the W1.7 calibration-transfer audit.

Reads (never writes) the pre-existing full-baseline artefacts under ``D:/第三篇论文`` and the
P1 artefacts under ``P1_Multiscale_Stability``.  No model is trained and no experiment is
re-run: every number comes from stored scores, stored metrics and stored manifests.
"""
from __future__ import annotations

import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Optional

import numpy as np

P1_ROOT = Path(__file__).resolve().parents[1]
if str(P1_ROOT) not in sys.path:
    sys.path.insert(0, str(P1_ROOT))

from src.common.hashing import sha256_file  # noqa: E402
from src.common.paths import AUDIT, LOGS, MANIFESTS, TABLES, ensure_dir  # noqa: E402
from src.common.runctx import atomic_write_json, atomic_write_text  # noqa: E402

#: the pre-existing five-dataset baseline project (read-only for this audit)
FULL_ROOT = Path(r"D:/第三篇论文")
FULL_SCORES = FULL_ROOT / "results" / "raw_scores"
FULL_METRICS = FULL_ROOT / "results" / "metrics"
FULL_CONFIGS = FULL_ROOT / "configs"

W17_AUDIT = AUDIT
W17_TABLES = TABLES


# --------------------------------------------------------------------------- inventory
@dataclass(frozen=True)
class FullRun:
    detector: str
    dataset: str
    seed: int
    scores_path: Path
    metrics_path: Path

    @property
    def key(self) -> str:
        return f"{self.detector}/{self.dataset}/seed{self.seed}"


def iter_full_runs() -> List[FullRun]:
    """All 430 stored full-baseline runs, discovered from disk (never assumed)."""
    runs: List[FullRun] = []
    if not FULL_SCORES.is_dir():
        return runs
    for p in sorted(FULL_SCORES.rglob("*.npz")):
        rel = p.relative_to(FULL_SCORES).parts
        if len(rel) != 3:
            continue
        detector, dataset, fname = rel
        seed = int(fname.replace("seed", "").replace(".npz", ""))
        metrics = FULL_METRICS / detector / dataset / f"seed{seed}.json"
        runs.append(FullRun(detector, dataset, seed, p, metrics))
    return runs


def load_full_run(run: FullRun) -> Dict[str, object]:
    z = np.load(run.scores_path)
    out = {
        "detector": run.detector,
        "dataset": run.dataset,
        "seed": run.seed,
        "calibration_scores": np.asarray(z["calibration_scores"], dtype=np.float64),
        "test_scores": np.asarray(z["test_scores"], dtype=np.float64),
        "y_test": np.asarray(z["y_test"]).astype(np.int8),
        "thresholds": np.asarray(z["thresholds"], dtype=np.float64),
        "threshold_keys": [str(k) for k in z["threshold_keys"]],
        "budget_thresholds": np.asarray(z["budget_thresholds"], dtype=np.float64),
        "budget_keys": [str(k) for k in z["budget_keys"]],
        "metrics_path": run.metrics_path,
    }
    if run.metrics_path.is_file():
        out["metrics"] = json.loads(run.metrics_path.read_text(encoding="utf-8"))
    else:
        out["metrics"] = None
    return out


def iter_p1_runs() -> List[Dict[str, object]]:
    """Stored P1 smoke runs: (run_id, dataset) with scores.npz + metrics.json."""
    runs = []
    root = P1_ROOT / "results" / "raw"
    if not root.is_dir():
        return runs
    for run_dir in sorted(p for p in root.iterdir() if p.is_dir()):
        for ds_dir in sorted(p for p in run_dir.iterdir() if p.is_dir()):
            scores = ds_dir / "scores.npz"
            metrics = ds_dir / "metrics.json"
            if scores.is_file():
                runs.append({
                    "run_id": run_dir.name,
                    "dataset": ds_dir.name,
                    "scores_path": scores,
                    "metrics_path": metrics if metrics.is_file() else None,
                })
    return runs


def load_p1_run(rec: Dict[str, object]) -> Dict[str, object]:
    z = np.load(rec["scores_path"])
    out = dict(rec)
    out["calibration_scores"] = np.asarray(z["calib"], dtype=np.float64)
    out["test_scores"] = np.asarray(z["test"], dtype=np.float64)
    out["y_test"] = np.asarray(z["y_test"]).astype(np.int8)
    if rec.get("metrics_path"):
        out["metrics"] = json.loads(Path(rec["metrics_path"]).read_text(encoding="utf-8"))
    else:
        out["metrics"] = None
    return out


# --------------------------------------------------------------------------- hashing
_HASH_CACHE: Dict[str, str] = {}


def cached_sha256(path: Path) -> str:
    key = str(path.resolve())
    if key not in _HASH_CACHE:
        _HASH_CACHE[key] = sha256_file(path)
    return _HASH_CACHE[key]


def hash_manifest(paths: Iterable[Path], base: Optional[Path] = None) -> List[Dict[str, object]]:
    out = []
    for p in paths:
        p = Path(p)
        if not p.is_file():
            out.append({"path": str(p), "exists": False})
            continue
        rel = p.relative_to(base).as_posix() if base and p.is_relative_to(base) else p.as_posix()
        out.append({
            "path": rel,
            "exists": True,
            "size_bytes": p.stat().st_size,
            "sha256": cached_sha256(p),
        })
    return out


# --------------------------------------------------------------------------- output helpers
def write_audit(name: str, payload: Dict[str, object]) -> Path:
    ensure_dir(W17_AUDIT)
    path = W17_AUDIT / name
    atomic_write_json(path, payload)
    return path


def write_table(name: str, header: List[str], rows: List[Dict[str, object]]) -> Path:
    import csv

    ensure_dir(W17_TABLES)
    path = W17_TABLES / name
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=header, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow({k: (f"{v:.10g}" if isinstance(v, float) else v) for k, v in r.items()})
    tmp.replace(path)
    return path


def write_markdown(name: str, text: str) -> Path:
    ensure_dir(W17_AUDIT)
    path = W17_AUDIT / name
    atomic_write_text(path, text)
    return path


def json_safe(obj):
    """Recursively convert numpy scalars/arrays to JSON-serialisable objects."""
    if isinstance(obj, dict):
        return {str(k): json_safe(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [json_safe(v) for v in obj]
    if isinstance(obj, np.ndarray):
        return json_safe(obj.tolist())
    if isinstance(obj, (np.floating, np.integer)):
        value = obj.item()
        return None if (isinstance(value, float) and not np.isfinite(value)) else value
    if isinstance(obj, float) and not np.isfinite(obj):
        return None
    return obj


def md_table(header: List[str], rows: List[List[object]]) -> str:
    lines = ["| " + " | ".join(header) + " |",
             "|" + "|".join(["---"] * len(header)) + "|"]
    for r in rows:
        lines.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(lines)


def fmt(v, nd: int = 4) -> str:
    if v is None:
        return "—"
    if isinstance(v, float):
        return f"{v:.{nd}g}"
    return str(v)
