"""PREREG-06 training pipeline: Fit -> Val/Calib scoring, controls, diagnostics, run records.

Scope (see src/training/governance.py): only MODEL_DEVELOPMENT / TRAINING_VALIDATION are allowed.
The official Test split is never part of the training view and every record asserts
``test_accessed=false``.

Closed-form relationship models are not "trained" with gradients; their Fit step estimates the
reference structure / regression coefficients and the saved checkpoint contains those arrays.
GPU acceleration is used for the heavy rolling relational scoring (cuBLAS batched covariances).
"""
from __future__ import annotations

import datetime as _dt
import time
from pathlib import Path
from typing import Dict, List, Optional

import numpy as np

from ..common.paths import RESULTS, ensure_dir
from ..common.runctx import atomic_write_json, new_run_id
from ..data.dataset import prepare_dataset
from ..evaluation.pointwise import auprc_ap, auroc
from ..protocol import compute_protocol_hash, get, load_protocol, load_yaml
from ..relationships import PearsonCorrelation
from ..relationships.capacity import capacity_profile, match_capacity
from ..relationships.controls import (
    column_shuffle_within_blocks, fixed_margin_break_relation, random_reference,
    rewired_reference,
)
from ..scoring.conditional import ConditionalResidualScorer
from ..scoring.marginal import UnivariateARScorer, ZScoreScorer
from ..scoring.relational import RelationalStructureScorer
from . import gpu_relational
from .estimators import estimator_parameters
from .governance import (
    assert_run_is_training_only, assert_training_scope, training_view,
)

ROOT = Path(__file__).resolve().parents[2]
TRAINING_RESULTS = RESULTS / "prereg06"
RUNS_ROOT = RESULTS / "runs"
DEFAULT_WINDOW = 128
MULTISCALE_WINDOWS = (32, 128, 512)
CONTROL_SEEDS = (42, 43, 44, 45, 46)


# ------------------------------------------------------------------ fusion helpers
class EqualRankFusion:
    """Equal-weight ECDF rank fusion of several score series (calibration ECDF frozen)."""

    def __init__(self) -> None:
        self._sorted: List[np.ndarray] = []

    def fit(self, calib_scores: List[np.ndarray]) -> "EqualRankFusion":
        self._sorted = []
        for s in calib_scores:
            a = np.asarray(s, dtype=np.float64)
            a = a[np.isfinite(a)]
            if a.size == 0:
                raise ValueError("calibration score series must contain finite values")
            self._sorted.append(np.sort(a))
        return self

    def score(self, scores: List[np.ndarray]) -> np.ndarray:
        if not self._sorted:
            raise RuntimeError("fit() must be called before score()")
        if len(scores) != len(self._sorted):
            raise ValueError("one score series per fitted component is required")
        vals = np.asarray(scores[0], dtype=np.float64)
        finite = np.ones(vals.shape, dtype=bool)
        for s in scores:
            finite &= np.isfinite(s)
        out = np.full(vals.shape, np.nan, dtype=np.float64)
        if not finite.any():
            return out
        acc = np.zeros(int(finite.sum()), dtype=np.float64)
        for sorted_calib, s in zip(self._sorted, scores):
            a = np.asarray(s, dtype=np.float64)[finite]
            acc += np.searchsorted(sorted_calib, a, side="right") / float(sorted_calib.size)
        out[finite] = acc / len(self._sorted)
        return out


# ------------------------------------------------------------------ diagnostics
def _series_stats(s: np.ndarray) -> Dict[str, object]:
    a = np.asarray(s, dtype=np.float64)
    fin = a[np.isfinite(a)]
    if fin.size == 0:
        return {"n": int(a.size), "n_finite": 0}
    q = np.quantile(fin, [0.5, 0.9, 0.99, 0.999])
    return {
        "n": int(a.size), "n_finite": int(fin.size), "finite_fraction": float(fin.size / a.size),
        "mean": float(fin.mean()), "std": float(fin.std()), "min": float(fin.min()),
        "max": float(fin.max()), "q50": float(q[0]), "q90": float(q[1]), "q99": float(q[2]),
        "q999": float(q[3]),
    }


def _ess(s: np.ndarray) -> Optional[float]:
    a = np.asarray(s, dtype=np.float64)
    a = a[np.isfinite(a)]
    if a.size < 10:
        return None
    a = a - a.mean()
    denom = float(np.dot(a, a)) or 1.0
    rho = float(np.dot(a[:-1], a[1:]) / denom)
    rho = float(np.clip(rho, -0.999, 0.999))
    return float(a.size * (1.0 - rho) / (1.0 + rho))


def _ks(calib: np.ndarray, val: np.ndarray) -> Optional[float]:
    from scipy.stats import ks_2samp

    a = calib[np.isfinite(calib)]
    b = val[np.isfinite(val)]
    if a.size < 10 or b.size < 10:
        return None
    return float(ks_2samp(a, b).statistic)


def _rank_corr(a: np.ndarray, b: np.ndarray, max_n: int = 200_000) -> Optional[float]:
    fin = np.isfinite(a) & np.isfinite(b)
    if fin.sum() < 10:
        return None
    idx = np.where(fin)[0]
    if idx.size > max_n:
        idx = idx[np.linspace(0, idx.size - 1, max_n).astype(int)]
    from scipy.stats import spearmanr

    return float(spearmanr(a[idx], b[idx]).statistic)


def diagnostic_block(val: np.ndarray, calib: np.ndarray, alphas=(0.001, 0.005, 0.01, 0.02, 0.05)
                     ) -> Dict[str, object]:
    val = np.asarray(val, dtype=np.float64)
    calib = np.asarray(calib, dtype=np.float64)
    fin_c = calib[np.isfinite(calib)]
    out: Dict[str, object] = {"val": _series_stats(val), "calib": _series_stats(calib),
                              "ks_calib_vs_val": _ks(calib, val), "ess_calib": _ess(calib),
                              "val_labeled_metrics": {
                                  "status": "NOT_AVAILABLE",
                                  "reason": "Val is normal-only; labels exist only in Test"}}
    if fin_c.size >= 10:
        thr = {f"alpha_{a}": float(np.quantile(fin_c, 1.0 - a)) for a in alphas}
        exceed = {}
        val_fin = val[np.isfinite(val)]
        for a in alphas:
            t = thr[f"alpha_{a}"]
            exceed[f"alpha_{a}"] = float(np.mean(val_fin > t)) if val_fin.size else None
        out["calib_thresholds"] = thr
        out["val_exceedance"] = exceed
    return out


def _score_or_empty(scorer, X: np.ndarray) -> np.ndarray:
    """Score a split; the frozen protocol has no development split, so Val may be empty."""
    X = np.asarray(X, dtype=np.float64)
    if X.shape[0] == 0:
        return np.zeros(0, dtype=np.float64)
    return scorer.score(X)


def _relational_or_empty(X: np.ndarray, g_ref: np.ndarray, window: int, device: str,
                         batch_size: int) -> Dict[str, object]:
    X = np.asarray(X, dtype=np.float64)
    if X.shape[0] == 0:
        return {"scores": np.zeros(0, dtype=np.float64), "device": device,
                "n_windows": 0}
    return gpu_relational.relational_scores(X, g_ref, window, device=device,
                                            batch_size=batch_size, estimator="R-P")


# ------------------------------------------------------------------ main runner
def run_dataset(dataset: str, window: int = DEFAULT_WINDOW, device: str = "cuda",
                batch_size: int = 2048, seed: int = 42,
                out_root: Optional[Path] = None,
                run_prefix: str = "prereg08") -> Dict[str, object]:
    scope = assert_training_scope("TRAINING_VALIDATION")
    if dataset not in (scope.get("allowed_datasets") or []):
        raise ValueError(f"dataset {dataset!r} is outside the training scope")
    bundle = prepare_dataset(dataset, verbose=False)
    view = training_view(bundle, "TRAINING_VALIDATION")
    out_root = Path(out_root or RUNS_ROOT)
    run_id = new_run_id(run_prefix, dataset, f"w{window}")
    run_dir = ensure_dir(out_root / run_id)
    t_start = time.time()
    start_iso = _dt.datetime.now(_dt.timezone.utc).isoformat()
    protocol_doc = load_protocol(verify=True)
    protocol_hash = get(protocol_doc, "protocol.protocol_hash")
    gpu = gpu_relational.gpu_name()
    dev = device if gpu_relational.gpu_available() else "cpu"

    X_fit, X_val, X_calib = view.X_fit, view.X_val, view.X_calib
    has_val = int(len(X_val)) > 0
    print(f"[{dataset}] split={bundle.split.split_id} fit={len(X_fit)} "
          f"val={len(X_val)} calib={len(X_calib)}", flush=True)

    # reference relationship on the full Fit split (closed-form Fit step)
    est = PearsonCorrelation()
    est.fit(X_fit)
    g_ref = est.estimate(X_fit).matrix
    p = X_fit.shape[1]
    n_edges = int(np.count_nonzero(np.abs(g_ref) > 0) // 2)

    scores: Dict[str, Dict[str, np.ndarray]] = {}
    meta: Dict[str, object] = {"groups": {}, "controls": {}, "references": {}}

    # ---- A1 / A2 / A_cap / B1 (closed-form, CPU; matrices are small)
    cpu_groups = {
        "A1": ZScoreScorer(variable_names=list(bundle.columns)),
        "A2": UnivariateARScorer(variable_names=list(bundle.columns), lags=16, alpha=1.0),
        "A_cap": UnivariateARScorer(variable_names=list(bundle.columns), lags=32, alpha=1.0),
        "B1": ConditionalResidualScorer(variable_names=list(bundle.columns), lags=16, alpha=1.0),
    }
    for name, scorer in cpu_groups.items():
        print(f"[{dataset}] fitting {name} ...", flush=True)
        t_g = time.time()
        scorer.fit(X_fit)
        scores[name] = {"val": _score_or_empty(scorer, X_val),
                        "calib": _score_or_empty(scorer, X_calib)}
        meta["groups"][name] = {
            **scorer.describe(),
            "device": "cpu",
            "fit_seconds": round(time.time() - t_g, 3),
            "parameter_count": int(
                (16 * p * p + p) if name == "B1" else (16 * p if name == "A2" else
                                                       (32 * p if name == "A_cap" else 2 * p))),
            "capacity": match_capacity("pearson", p),
        }

    # ---- B2 at the primary window and at the multiscale windows (GPU cuBLAS)
    b2_device = dev
    for w in (window, *[x for x in MULTISCALE_WINDOWS if x != window]):
        print(f"[{dataset}] GPU B2 window={w} ...", flush=True)
        t_g = time.time()
        v = _relational_or_empty(X_val, g_ref, w, dev, batch_size)
        c = gpu_relational.relational_scores(X_calib, g_ref, w, device=dev,
                                             batch_size=batch_size, estimator="R-P")
        key = "B2" if w == window else f"B2_w{w}"
        scores[key] = {"val": v["scores"], "calib": c["scores"]}
        meta["groups"][key] = {
            "name": "B2-relational-structure", "level": "relational", "window": int(w),
            "metric": "frobenius", "estimator": "R-P", "device": v["device"],
            "fit_seconds": round(time.time() - t_g, 3),
            "parameter_count": 0,
            "effective_dof": p * (p - 1) // 2,
            "n_edges_ref": n_edges,
            "capacity": match_capacity("pearson", p),
        }

    # ---- C1 / C2 and multiscale fusions (calibration ECDF frozen, no labels)
    scores["B2_w128"] = {"val": scores["B2"]["val"], "calib": scores["B2"]["calib"]}
    meta["groups"]["B2_w128"] = {**meta["groups"]["B2"], "window": 128, "alias_of": "B2"}
    fusion_defs = {
        "C1": ["A2", "B1"],
        "C2": ["A2", "B2"],
    }
    for name, comps in fusion_defs.items():
        fus = EqualRankFusion().fit([scores[c]["calib"] for c in comps])
        scores[name] = {"val": fus.score([scores[c]["val"] for c in comps]),
                        "calib": fus.score([scores[c]["calib"] for c in comps])}
        meta["groups"][name] = {"name": f"{name}-rank-fusion", "level": "fusion",
                                "components": comps, "device": "cpu"}
    for name, comps in {
        "H3_joint_32_512": ["B2_w32", "B2_w512"],
        "H4_joint_32_128_512": ["B2_w32", "B2_w128", "B2_w512"],
        "H4_joint_32_512": ["B2_w32", "B2_w512"],
        "B2_w128": ["B2_w128"],
    }.items():
        if len(comps) == 1:
            scores[name] = {"val": scores[comps[0]]["val"], "calib": scores[comps[0]]["calib"]}
        else:
            fus = EqualRankFusion().fit([scores[c]["calib"] for c in comps])
            scores[name] = {"val": fus.score([scores[c]["val"] for c in comps]),
                            "calib": fus.score([scores[c]["calib"] for c in comps])}
        meta["groups"][name] = {"name": name, "level": "fusion", "components": comps,
                                "device": "cpu"}

    # ---- D / E controls, five seeds 42..46 (never copied)
    ref_sources = {
        "G_ref": g_ref,
    }
    # D1: within-block column shuffle of the evaluation data; original reference
    # D2: wrong reference estimated on block-shuffled Fit
    fit_shuffled, shuf_meta = column_shuffle_within_blocks(X_fit, block_len=max(2, window),
                                                           seed=2029)
    est2 = PearsonCorrelation(); est2.fit(fit_shuffled)
    ref_wrong = est2.estimate(fit_shuffled).matrix
    ref_rewired, rew_meta = rewired_reference(g_ref, seed=2031)
    ref_random, rnd_meta = random_reference(g_ref, seed=2030)
    ref_sources.update({"G_wrong": ref_wrong, "G_rewired": ref_rewired, "G_random": ref_random})
    meta["references"] = {
        "G_ref_norm": float(np.linalg.norm(g_ref)), "n_edges": n_edges,
        "G_wrong": shuf_meta, "G_rewired": rew_meta, "G_random": rnd_meta,
    }

    control_scores: Dict[str, Dict[str, Dict[int, np.ndarray]]] = {}
    for cname in ("D1", "D2", "D3", "D4", "D4p", "E"):
        control_scores[cname] = {"val": {}, "calib": {}}
        meta["controls"][cname] = {"seeds": list(CONTROL_SEEDS), "preserved": [], "destroyed": [],
                                    "reference": "G_ref"}
    meta["controls"]["D2"]["reference"] = "G_wrong(block-shuffled Fit)"
    meta["controls"]["D4"]["reference"] = "G_rewired"
    meta["controls"]["E"]["reference"] = "G_random"
    for seed_i in CONTROL_SEEDS:
        print(f"[{dataset}] D/E controls seed={seed_i} ...", flush=True)
        for cname in ("D1", "D2", "D3", "D4", "D4p", "E"):
            if cname == "D1":
                if has_val:
                    xv, m = column_shuffle_within_blocks(X_val, block_len=max(2, window),
                                                         seed=2029 + seed_i)
                else:
                    xv = np.zeros((0, p), dtype=np.float64)
                    m = {"control": "column_permutation_within_block",
                         "preserved": ["marginals", "autocorrelation"],
                         "destroyed": ["within-block cross-variable alignment"]}
                xc, _ = column_shuffle_within_blocks(X_calib, block_len=max(2, window),
                                                     seed=2029 + seed_i)
                ref_used = g_ref
            elif cname == "D2":
                xv, xc, ref_used = X_val, X_calib, ref_wrong
            elif cname == "D3":
                xv = _time_misaligned(X_val)
                xc = _time_misaligned(X_calib)
                ref_used = g_ref
                m = {"control": "time_misalignment", "preserved": ["marginals", "autocorrelation"],
                     "destroyed": ["cross-variable lag alignment"]}
            elif cname == "D4":
                xv, xc, ref_used = X_val, X_calib, ref_rewired
                m = rew_meta
            elif cname == "D4p":
                if has_val:
                    xv, m = fixed_margin_break_relation(X_val, min_shift=window,
                                                        seed=2028 + seed_i)
                else:
                    xv = np.zeros((0, p), dtype=np.float64)
                    m = {"control": "fixed_margin_break_relation",
                         "preserved": ["marginals", "within-variable autocorrelation"],
                         "destroyed": ["cross-variable alignment"]}
                xc, _ = fixed_margin_break_relation(X_calib, min_shift=window,
                                                    seed=2028 + seed_i)
                ref_used = g_ref
            else:  # E
                xv, xc, ref_used = X_val, X_calib, ref_random
                m = rnd_meta
            v = _relational_or_empty(xv, ref_used, window, dev, batch_size)
            c = gpu_relational.relational_scores(xc, ref_used, window, device=dev,
                                                 batch_size=batch_size, estimator="R-P")
            control_scores[cname]["val"][seed_i] = v["scores"]
            control_scores[cname]["calib"][seed_i] = c["scores"]
            if seed_i == CONTROL_SEEDS[0]:
                meta["controls"][cname].update({
                    "preserved": m.get("preserved", []), "destroyed": m.get("destroyed", []),
                    "device": v["device"], "parameter_count": 0,
                    "effective_dof": p * (p - 1) // 2,
                    "input_information": {"n_variables": p, "window": int(window)},
                })

    # aggregate controls across seeds (mean score series; seeds are not independent samples)
    for cname in control_scores:
        vs = np.vstack([control_scores[cname]["val"][s] for s in CONTROL_SEEDS])
        cs = np.vstack([control_scores[cname]["calib"][s] for s in CONTROL_SEEDS])
        def _safe_mean(arr):
            import warnings
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", category=RuntimeWarning)
                with np.errstate(invalid="ignore"):
                    return np.nanmean(arr, axis=0)

        scores[cname] = {"val": _safe_mean(vs), "calib": _safe_mean(cs)}
        meta["groups"][cname] = meta["controls"][cname]

    # ---- diagnostics
    t_diag = time.time()
    diagnostics: Dict[str, object] = {}
    for gname, d in scores.items():
        diagnostics[gname] = diagnostic_block(d["val"], d["calib"])
        diagnostics[gname]["val_labeled_metrics"] = {
            "status": "NOT_AVAILABLE",
            "reason": ("Val is normal-only by the frozen split; labels exist only in the official "
                       "Test split, which is outside the training scope"),
        }
    cross = {}
    diag_split = "val" if has_val else "calib"
    keys = [k for k in ("A2", "B1", "B2", "D1", "D2", "D3", "D4", "D4p", "E") if k in scores]
    for i, a in enumerate(keys):
        for b in keys[i + 1:]:
            r = _rank_corr(scores[a][diag_split], scores[b][diag_split])
            if r is not None:
                cross[f"{a}_vs_{b}"] = r
    diagnostics[f"_cross_group_rank_corr_{diag_split}"] = cross
    diagnostics["_diagnostic_score_split"] = diag_split
    if not has_val:
        diagnostics["_no_development_split"] = (
            "the frozen protocol has no development split; training-stage diagnostics are "
            "computed on Calibration scores and are descriptive only (never used for model "
            "selection or threshold choice)")
    diagnostics["_diagnostics_seconds"] = round(time.time() - t_diag, 3)

    print(f"[{dataset}] saving checkpoints ...", flush=True)
    # ---- save checkpoints / score series / references
    np.savez_compressed(run_dir / "scores.npz",
                        **{f"{g}__{split}": scores[g][split]
                           for g in scores for split in ("val", "calib")})
    np.savez_compressed(run_dir / "references.npz", **ref_sources)
    np.savez_compressed(run_dir / "fit_coefficients.npz",
                        A2_coef=cpu_groups["A2"]._coef if hasattr(cpu_groups["A2"], "_coef") else
                        np.zeros((0,)),
                        B1_coef=cpu_groups["B1"]._coef if hasattr(cpu_groups["B1"], "_coef") else
                        np.zeros((0,)))
    checkpoint_files = ["scores.npz", "references.npz", "fit_coefficients.npz"]
    atomic_write_json(run_dir / "diagnostics.json", diagnostics)

    elapsed = time.time() - t_start
    split_dict = bundle.split.as_dict()
    processed_path = ROOT / "data/processed" / str(bundle.meta.get("cache_file", ""))
    import hashlib as _hashlib

    def _file_sha256(path: Path) -> Optional[str]:
        if not path.is_file():
            return None
        h = _hashlib.sha256()
        with open(path, "rb") as fh:
            for chunk in iter(lambda: fh.read(8 * 1024 * 1024), b""):
                h.update(chunk)
        return h.hexdigest()

    record = {
        "run_id": run_id, "run_scope": "TRAINING_VALIDATION", "dataset": dataset,
        "display_name": view.display_name, "model": "Paper1-A/B/C/D/E", "experiment_group": "ALL",
        "seed": int(seed), "control_seeds": list(CONTROL_SEEDS),
        "protocol_version": get(protocol_doc, "protocol.protocol_version"),
        "protocol_hash": protocol_hash,
        "training_scope_file": "configs/training_scope.yaml",
        "experiment_authorisation": get(protocol_doc, "governance.experiment_authorisation"),
        "fpr_non_inferiority_status": get(protocol_doc,
                                          "evaluation.fpr_non_inferiority.status"),
        "git_commit": _git_commit(), "data_fingerprint": _data_fingerprint(dataset),
        "data_sha256": {
            "raw": bundle.meta.get("raw_sha256"),
            "processed_npz": str(bundle.meta.get("cache_file")),
            "processed_npz_sha256": _file_sha256(processed_path),
        },
        "split_id": bundle.split.split_id,
        "fit_rows": int(len(X_fit)),
        "calibration_rows": int(len(X_calib)),
        "val_rows": int(len(X_val)),
        "test_rows": int(bundle.split.n_test),
        "split": split_dict,
        "split_definition_source": bundle.meta.get("split_scheme"),
        "config_hash": compute_protocol_hash(load_yaml(ROOT / "configs" / "training_scope.yaml")),
        "start_time": start_iso,
        "end_time": None, "device": dev, "gpu_model": gpu,
        "cuda_version": _cuda_version(), "torch_version": _torch_version(),
        "train_samples": int(len(X_fit)), "val_samples": int(len(X_val)),
        "calib_samples": int(len(X_calib)), "n_features": int(p),
        "test_accessed": False,
        "training_status": "COMPLETED",
        "validation_status": ("COMPLETED_UNLABELED_VAL" if has_val
                              else "NO_DEVELOPMENT_SPLIT_BY_PROTOCOL"),
        "val_metrics": ("NOT_AVAILABLE_NO_LABELS_IN_VAL" if has_val
                        else "NO_VAL_SPLIT_IN_FROZEN_PROTOCOL"),
        "training_seconds": round(elapsed, 3),
        "gpu_peak_memory_mb": _gpu_peak_mb(),
        "window": int(window), "multiscale_windows": list(MULTISCALE_WINDOWS),
        "checkpoint_path": str(run_dir), "checkpoint_files": checkpoint_files,
        "diagnostics_path": str(run_dir / "diagnostics.json"),
        "n_edges_ref": n_edges, "reference_norm": float(np.linalg.norm(g_ref)),
        "groups": list(scores), "notes": "closed-form Fit (no gradient training); GPU used for "
                                        "batched relational scoring; Test not accessed",
    }
    record["end_time"] = _dt.datetime.now(_dt.timezone.utc).isoformat()
    assert_run_is_training_only(record)
    atomic_write_json(run_dir / "run.json", record)
    atomic_write_json(run_dir / "status.json", {"state": "COMPLETED", "test_accessed": False})
    _append_run_index(record)
    return record


def _time_misaligned(X: np.ndarray) -> np.ndarray:
    """Small per-variable circular shifts: preserves marginals/autocorrelation, breaks alignment."""
    X = np.asarray(X, dtype=np.float64)
    out = np.empty_like(X)
    for j in range(X.shape[1]):
        shift = 1 + (j % 7)
        out[:, j] = np.roll(X[:, j], shift)
    return out


def _git_commit() -> str:
    import subprocess

    return subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True,
                          text=True).stdout.strip()


def _cuda_version() -> str:
    try:
        import torch
        return str(torch.version.cuda)
    except Exception:  # pragma: no cover
        return ""


def _torch_version() -> str:
    try:
        import torch
        return str(torch.__version__)
    except Exception:  # pragma: no cover
        return ""


def _gpu_peak_mb() -> float:
    try:
        import torch
        if torch.cuda.is_available():
            return round(torch.cuda.max_memory_allocated(0) / (1024 ** 2), 2)
    except Exception:  # pragma: no cover
        pass
    return 0.0


def _data_fingerprint(dataset: str) -> str:
    from ..data.dataset import _cached_sha256
    from ..data.specs import get_spec

    spec = get_spec(dataset)
    h = {"train": _cached_sha256(spec.train_path)[:16], "test": _cached_sha256(spec.test_path)[:16],
         "label": _cached_sha256(spec.label_path)[:16]}
    return f"train={h['train']};test={h['test']};label={h['label']}"


def _append_run_index(record: Dict[str, object]) -> None:
    import json

    ensure_dir(RUNS_ROOT)
    line = json.dumps(record, ensure_ascii=False, default=str)
    with open(RUNS_ROOT / "_index.jsonl", "a", encoding="utf-8", newline="\n") as fh:
        fh.write(line + "\n")


def run_stage1(datasets=("swat", "psm", "msl"), window: int = DEFAULT_WINDOW,
               device: str = "cuda", **kwargs) -> List[Dict[str, object]]:
    return [run_dataset(d, window=window, device=device, **kwargs) for d in datasets]
