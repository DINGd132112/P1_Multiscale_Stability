"""Build the revision baseline for P1-NRS-PREREG-02.

Collects, read-only:
* repository state (HEAD, branch, clean tree) and the five target-file hashes;
* the protocol hash in force before the revision;
* W1.7 / W1.7-R protected evidence blob hashes;
* governance authorisation and the absence of formal run records;
* the exact composition of the 430 historical baseline runs (datasets, detectors,
  dataset-detector pairs, seeds) so that the "26 x 5 x 5" misstatement can be corrected;
* a **quantile audit** of the 430 historical thresholds: linear vs `higher`, recomputed from the
  stored calibration scores only (no retraining);
* ACF-based decorrelation lengths of calibration and test score series, aggregated per dataset,
  which the preregistration freezes as the primary block-bootstrap lengths.

Writes `results/preregistration/revision_baseline.json`. Never writes to the audited project.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.common.paths import RESULTS, ensure_dir  # noqa: E402
from src.provenance import sha256_file  # noqa: E402

FB_ROOT = Path(r"D:/第三篇论文")
FB_SCORES = FB_ROOT / "results" / "raw_scores"
FB_INDEX = FB_ROOT / "results" / "metrics" / "runs_index.jsonl"
FB_METRICS = FB_ROOT / "results" / "metrics"
OUT = RESULTS / "preregistration" / "revision_baseline.json"

TARGET_FILES = [
    "docs/PAPER1_RESEARCH_OBJECTIVES.md",
    "docs/EXPERIMENT_DESIGN.md",
    "docs/PAPER1_EXPERIMENT_PREREGISTRATION.md",
    "configs/protocol/paper1_prereg_v1.yaml",
    "docs/ACCEPTANCE_REPORT.md",
]
PROTECTED = [
    "docs/W1.7_CALIBRATION_TRANSFER_DIAGNOSIS.md",
    "docs/W1.7_PROTOCOL_RECOMMENDATION.md",
    "docs/W1.7_ACCEPTANCE.md",
    "results/audit/w17_g_synthesis.json",
]


def git(*args, timeout: int = 120) -> str:
    p = subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True,
                       timeout=timeout)
    return p.stdout.strip() if p.returncode == 0 else ""


def blob_hash(rel: str) -> str:
    return git("hash-object", rel)


def acf_first_below(values: np.ndarray, thresh: float = 1.0 / np.e, max_lag: int = 5000) -> int:
    """First lag whose autocorrelation drops below ``thresh`` (FFT-based); >=1."""
    x = np.asarray(values, dtype=np.float64)
    x = x[np.isfinite(x)]
    n = x.size
    if n < 8:
        return 1
    x = x - x.mean()
    # FFT autocorrelation
    nfft = 1 << int(np.ceil(np.log2(2 * n)))
    f = np.fft.rfft(x, nfft)
    acf = np.fft.irfft(f * np.conj(f), nfft)[:n]
    if acf[0] == 0:
        return 1
    acf = acf / acf[0]
    limit = min(max_lag, n - 1)
    for lag in range(1, limit + 1):
        if acf[lag] < thresh:
            return lag
    return limit


def load_runs() -> list:
    runs = []
    for p in sorted(FB_SCORES.rglob("*.npz")):
        parts = p.relative_to(FB_SCORES).parts
        if len(parts) != 3:
            continue
        detector, dataset, fname = parts
        seed = int(fname.replace("seed", "").replace(".npz", ""))
        runs.append({"detector": detector, "dataset": dataset, "seed": seed, "path": p})
    return runs


def quantile_audit(runs: list) -> dict:
    lin_exact = hig_exact = 0
    lin_mismatch = []
    per_run = []
    for r in runs:
        try:
            z = np.load(r["path"])
            calib = np.asarray(z["calibration_scores"], dtype=np.float64)
            keys = [str(k) for k in z["threshold_keys"]]
            thr = np.asarray(z["thresholds"], dtype=np.float64)
        except Exception as exc:  # pragma: no cover
            per_run.append({"run": f"{r['detector']}/{r['dataset']}/{r['seed']}",
                            "status": f"READ_FAILED:{exc!r}"})
            continue
        if "0.01" not in keys:
            continue
        i = keys.index("0.01")
        q_lin = float(np.quantile(calib, 0.99, method="linear"))
        q_hig = float(np.quantile(calib, 0.99, method="higher"))
        ok_lin = abs(q_lin - float(thr[i])) <= 1e-12
        ok_hig = abs(q_hig - float(thr[i])) <= 1e-12
        lin_exact += int(ok_lin)
        hig_exact += int(ok_hig)
        if not ok_lin:
            lin_mismatch.append({"run": f"{r['detector']}/{r['dataset']}/{r['seed']}",
                                 "stored": float(thr[i]), "linear": q_lin, "higher": q_hig})
        per_run.append({"run": f"{r['detector']}/{r['dataset']}/{r['seed']}",
                        "linear_exact": ok_lin, "higher_exact": ok_hig,
                        "stored": float(thr[i]), "linear": q_lin, "higher": q_hig})
    return {"n_runs": len(per_run), "linear_exact": lin_exact, "higher_exact": hig_exact,
            "linear_mismatches": lin_mismatch[:10],
            "conclusion": ("stored thresholds were produced with numpy linear interpolation"
                           if lin_exact > hig_exact else
                           "stored thresholds were produced with the 'higher' method")}


def acf_lengths(runs: list) -> dict:
    cal = defaultdict(list)
    test = defaultdict(list)
    for r in runs:
        try:
            z = np.load(r["path"])
            c = np.asarray(z["calibration_scores"], dtype=np.float64)
            t = np.asarray(z["test_scores"], dtype=np.float64)
        except Exception:  # pragma: no cover
            continue
        cal[r["dataset"]].append(acf_first_below(c))
        test[r["dataset"]].append(acf_first_below(t))
    out = {}
    for ds in sorted(set(cal) | set(test)):
        c = np.asarray(cal.get(ds, []), dtype=np.float64)
        t = np.asarray(test.get(ds, []), dtype=np.float64)
        out[ds] = {
            "calibration_n": int(c.size), "calibration_median": float(np.median(c)) if c.size else None,
            "calibration_p90": float(np.quantile(c, 0.9)) if c.size else None,
            "test_n": int(t.size),
            "test_median": float(np.median(t)) if t.size else None,
            "test_p90": float(np.quantile(t, 0.9)) if t.size else None,
        }
    return out


def run_composition(runs: list) -> dict:
    datasets = Counter(r["dataset"] for r in runs)
    detectors = Counter(r["detector"] for r in runs)
    pairs = Counter((r["dataset"], r["detector"]) for r in runs)
    seeds = Counter(r["seed"] for r in runs)
    per_pair = Counter(pairs.values())
    return {
        "n_runs": len(runs),
        "n_datasets": len(datasets),
        "n_detectors": len(detectors),
        "n_dataset_detector_pairs": len(pairs),
        "n_seeds": len(seeds),
        "runs_per_dataset": dict(sorted(datasets.items())),
        "runs_per_detector": dict(sorted(detectors.items())),
        "runs_per_pair_distribution": {str(k): v for k, v in sorted(per_pair.items())},
        "seeds": sorted(seeds),
        "full_grid_26x5x5_would_be": 26 * 5 * 5,
        "is_full_grid": len(runs) == 26 * 5 * 5,
        "note": ("430 completed runs are not the full 26 detectors x 5 datasets x 5 seeds grid; "
                 "the exact composition above comes from the stored score files"),
    }


def main() -> int:
    ensure_dir(OUT.parent)
    runs = load_runs()
    head = git("rev-parse", "HEAD")
    status = git("status", "--porcelain")
    governance = None
    try:
        from src.protocol import load_protocol
        doc = load_protocol(verify=True)
        governance = doc["governance"]["experiment_authorisation"]
        protocol = {"version": doc["protocol"]["protocol_version"],
                    "hash": doc["protocol"]["protocol_hash"],
                    "status": doc["protocol"]["status"]}
    except Exception as exc:  # noqa: BLE001
        protocol = {"error": repr(exc)}
    targets = {}
    for rel in TARGET_FILES:
        p = ROOT / rel
        targets[rel] = {"exists": p.is_file(),
                        "size": p.stat().st_size if p.is_file() else 0,
                        "git_blob": blob_hash(rel) if p.is_file() else None,
                        "sha256": sha256_file(p) if p.is_file() else None}
    protected = {}
    for rel in PROTECTED:
        p = ROOT / rel
        protected[rel] = {"git_blob": blob_hash(rel), "sha256": sha256_file(p)}
    runs_dir = ROOT / "results" / "runs"
    formal = [p for p in runs_dir.rglob("*") if p.is_file()] if runs_dir.exists() else []

    payload = {
        "phase": "P1-NRS-PREREG-02",
        "baseline_commit": head,
        "branch": git("rev-parse", "--abbrev-ref", "HEAD"),
        "worktree_clean_at_start": status == "",
        "worktree_status": status.splitlines()[:20],
        "protocol_before_revision": protocol,
        "governance_authorisation": governance,
        "target_files": targets,
        "protected_evidence": protected,
        "formal_run_records_present": len(formal),
        "historical_run_composition": run_composition(runs),
        "quantile_audit": quantile_audit(runs),
        "acf_decorrelation_lengths": acf_lengths(runs),
        "protected_files_unchanged": None,
    }
    OUT.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({
        "baseline_commit": head,
        "worktree_clean": payload["worktree_clean_at_start"],
        "protocol_version": protocol.get("version"),
        "protocol_hash": protocol.get("hash"),
        "governance": governance,
        "n_runs": len(runs),
        "run_composition": payload["historical_run_composition"]["runs_per_pair_distribution"],
        "quantile_linear_exact": payload["quantile_audit"]["linear_exact"],
        "quantile_higher_exact": payload["quantile_audit"]["higher_exact"],
        "acf_median": {k: v["calibration_median"] for k, v in
                       payload["acf_decorrelation_lengths"].items()},
        "formal_runs": len(formal),
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
