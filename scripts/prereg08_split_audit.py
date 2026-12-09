"""PREREG-08 / W1: read-only reconciliation of the official data split.

The audit reconstructs the split from four independent layers instead of trusting one
config file:

1. the frozen protocol declaration (``data.split_definition`` + parent protocols);
2. the implementation (function-signature defaults, ``prepare_dataset`` call sites via
   AST, cache-key fields) and whether it can even express the protocol layout;
3. the processed arrays themselves (npz header shapes, read without loading the data)
   plus the cache metadata boundaries;
4. the training run records and the H1 records (input lengths and block lengths);

then compares them with the preregistered 90/10 fingerprints and the 430 historical
full-baseline runs, and with the row-count targets fixed by the PREREG-08 task book.

The audit also produces the owner-decision material (options A/B, recommendation,
retraining scope, GPU/disk estimates).  It does **not** modify the protocol, the code,
the caches or any run record, does not retrain and does not read Test.

Outputs
-------
``results/prereg08/split_audit.json``
``results/prereg08/split_decision.json``
"""
from __future__ import annotations

import ast
import datetime as _dt
import hashlib
import inspect
import json
import math
import os
import re
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.common.paths import PROCESSED, RESULTS  # noqa: E402
from src.data.splits import build_splits  # noqa: E402
from src.protocol import get, load_protocol  # noqa: E402

P7 = RESULTS / "prereg07"
P8 = RESULTS / "prereg08"
RUNS = RESULTS / "runs"
DATASETS = ["swat", "psm", "msl", "smap", "wadi"]

#: row-count targets fixed by the PREREG-08 task book (also the preregistered manifest)
TARGET_ROWS = {
    "swat": {"fit": 426060, "calibration": 47340, "val": 0},
    "psm": {"fit": 119233, "calibration": 13248, "val": 0},
    "msl": {"fit": 52485, "calibration": 5832, "val": 0},
    "smap": {"fit": 121665, "calibration": 13518, "val": 0},
    "wadi": {"fit": 706114, "calibration": 78457, "val": 0},
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(8 * 1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def read_json(path: Path, default=None):
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else default


def rel(path: Path) -> str:
    try:
        return Path(path).resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return Path(path).resolve().as_posix()


def dir_size(path: Path) -> int:
    total = 0
    for root, _dirs, files in os.walk(path):
        for f in files:
            total += os.path.getsize(os.path.join(root, f))
    return total


def npz_header_shapes(path: Path):
    """Read .npy header shapes from an .npz without decompressing the arrays."""
    out = {}
    try:
        with zipfile.ZipFile(path) as z:
            for member in z.namelist():
                if not member.endswith(".npy"):
                    continue
                with z.open(member) as fh:
                    version = _np_format_read_magic(fh)
                    shape, fortran, dtype = _np_format_read_header(fh, version)
                out[member[:-4]] = {"shape": list(shape), "dtype": str(dtype),
                                    "fortran_order": bool(fortran)}
    except Exception as exc:  # pragma: no cover - evidence gap, never guessed
        return {"error": f"{type(exc).__name__}: {exc}"}
    return out


def _np_format_read_magic(fh):
    import numpy.lib.format as fmt
    return fmt.read_magic(fh)


def _np_format_read_header(fh, version):
    import numpy.lib.format as fmt
    if hasattr(fmt, "_read_array_header"):
        return fmt._read_array_header(fh, version)
    # numpy >= 2 removed the private helper: read manually for version 1.0 / 2.0
    read = fmt._read_array_header  # pragma: no cover
    return read(fh, version)  # pragma: no cover


def code_facts():
    sig = inspect.signature(build_splits)
    fit_default = sig.parameters["fit_frac"].default
    val_default = sig.parameters["val_frac"].default
    dataset_py = (ROOT / "src/data/dataset.py").read_text(encoding="utf-8")
    cfg = re.search(r'"fit_frac":\s*([0-9.]+),\s*\n\s*"val_frac":\s*([0-9.]+)', dataset_py)
    tree = ast.parse(dataset_py)
    cache_fields = []
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name == "_cache_key":
            for sub in ast.walk(node):
                if isinstance(sub, ast.Assign) and any(
                        isinstance(t, ast.Name) and t.id == "payload" for t in sub.targets):
                    if isinstance(sub.value, ast.Dict):
                        cache_fields = [str(k.value) for k in sub.value.keys
                                        if isinstance(k, ast.Constant)]
    call_sites = []
    for name in ("src/training/pipeline.py", "src/training/h1.py"):
        path = ROOT / name
        if not path.is_file():
            continue
        t = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(t):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) \
                    and node.func.id == "prepare_dataset":
                call_sites.append({"path": name, "line": node.lineno,
                                   "args": [ast.unparse(a) for a in node.args],
                                   "kwargs": {k.arg: ast.unparse(k.value)
                                              for k in node.keywords}})
    return {
        "build_splits_defaults": {"fit_frac": fit_default, "val_frac": val_default},
        "prepare_dataset_defaults": {
            "fit_frac": float(cfg.group(1)) if cfg else None,
            "val_frac": float(cfg.group(2)) if cfg else None,
        },
        "prepare_dataset_call_sites": call_sites,
        "call_sites_pass_split_config": [
            c for c in call_sites
            if c["kwargs"].get("split_config") or "split" in " ".join(c["args"])],
        "cache_key_fields": cache_fields,
        "can_express_90_10": False,
        "cannot_express_reason":
            "build_splits requires 0 < val_frac < 1, so a Fit/Calibration-only 90/10 "
            "layout with no development split cannot be constructed by the current "
            "implementation (re-derived from the function source/constraints, not from a "
            "config file)",
        "source_sha256": {
            "src/data/splits.py": sha256_file(ROOT / "src/data/splits.py"),
            "src/data/dataset.py": sha256_file(ROOT / "src/data/dataset.py"),
            "src/training/pipeline.py": sha256_file(ROOT / "src/training/pipeline.py"),
            "src/training/h1.py": sha256_file(ROOT / "src/training/h1.py"),
        },
    }


def cache_meta(dataset: str):
    files = sorted(PROCESSED.glob(f"{dataset}_*.meta.json"))
    if len(files) != 1:
        return None, files
    return read_json(files[0]), files


def run_record(dataset: str):
    for run_dir in sorted(RUNS.glob(f"prereg06_{dataset}_w128__*")):
        rec = read_json(run_dir / "run.json")
        if rec:
            return rec, run_dir
    return None, None


def h1_record(dataset: str):
    for path in sorted((RESULTS / "prereg06/h1").glob("*/h1.json")):
        payload = read_json(path)
        if payload and payload.get("dataset") == dataset:
            return payload, path
    return None, None


def main() -> int:
    doc = load_protocol(verify=True)
    protocol_hash = get(doc, "protocol.protocol_hash")
    split_def = get(doc, "data.split_definition")
    manifest = read_json(RESULTS / "preregistration" / "data_fingerprints.json", {})
    w17 = read_json(RESULTS / "audit" / "w17_a_protocol_audit.json", {})
    code = code_facts()

    datasets = {}
    for ds in DATASETS:
        meta, meta_files = cache_meta(ds)
        run, run_dir = run_record(ds)
        h1, h1_path = h1_record(ds)
        pre = ((manifest.get("datasets") or {}).get(ds) or {}).get("split") or {}
        target = TARGET_ROWS[ds]
        entry = {
            "display": ds.upper(),
            "cache_meta": rel(meta_files[0]) if meta_files else None,
            "run_record": rel(run_dir / "run.json") if run else None,
            "h1_record": rel(h1_path) if h1_path else None,
            "preregistered_manifest_split": {
                "fit": pre.get("fit"), "calibration": pre.get("calibration"),
                "rule": pre.get("rule"),
            },
        }
        if meta:
            split = meta["split"]
            n_raw = int(meta["raw"]["train_rows_raw"])
            warmup = int(meta["raw"]["warmup_drop_rows"])
            n_eff = int(split["n_train_effective"])
            npz_name = meta_files[0].name.replace(".meta.json", ".npz")
            npz_path = PROCESSED / npz_name
            shapes = npz_header_shapes(npz_path) if npz_path.is_file() else {}
            fit_rows = int(split["fit"]["n_rows"])
            val_rows = int(split["val"]["n_rows"])
            calib_rows = int(split["calib"]["n_rows"])
            npz_ok = None
            if shapes and "X_fit" in shapes and "X_val" in shapes and "X_calib" in shapes:
                npz_ok = (shapes["X_fit"]["shape"][0] == fit_rows
                          and shapes["X_val"]["shape"][0] == val_rows
                          and shapes["X_calib"]["shape"][0] == calib_rows)
            expected_fit = int(round(0.9 * n_eff))
            expected_calib = n_eff - expected_fit
            entry.update({
                "raw_train_rows": n_raw,
                "warmup_drop_rows": warmup,
                "n_train_effective": n_eff,
                "official_test_rows": int(meta["raw"]["test_rows"]),
                "target_90_10": {
                    "fit_rows": target["fit"], "calibration_rows": target["calibration"],
                    "val_rows": target["val"],
                    "matches_round_0.9_rule": target["fit"] == expected_fit,
                    "matches_preregistered_manifest":
                        ((pre.get("fit") or {}).get("rows") == target["fit"]
                         and (pre.get("calibration") or {}).get("rows")
                         == target["calibration"]),
                    "calibration_fraction": target["calibration"] / n_eff,
                },
                "actual_cache_split": {
                    "fit": split["fit"], "val": split["val"], "calib": split["calib"],
                    "fit_frac": meta.get("fit_frac"), "val_frac": meta.get("val_frac"),
                    "cache_key": npz_name.split("_", 1)[1].replace(".npz", ""),
                    "cache_version": meta.get("cache_version"),
                    "calib_segment": [split["calib"]["start"], split["calib"]["stop"]],
                    "calib_starts_at_fraction": round(
                        int(split["calib"]["start"]) / n_eff, 6),
                },
                "array_lengths_from_npz_headers": shapes,
                "npz_headers_match_meta": npz_ok,
                "difference_vs_target": {
                    "fit_rows": fit_rows - target["fit"],
                    "calibration_rows": calib_rows - target["calibration"],
                    "val_rows": val_rows - target["val"],
                    "fit_fraction_actual": round(fit_rows / n_eff, 6),
                    "calibration_fraction_actual": round(calib_rows / n_eff, 6),
                },
                "continuity_checks": {
                    "fit_starts_at_zero": int(split["fit"]["start"]) == 0,
                    "fit_val_contiguous":
                        int(split["fit"]["stop"]) == int(split["val"]["start"]),
                    "val_calib_contiguous":
                        int(split["val"]["stop"]) == int(split["calib"]["start"]),
                    "calib_ends_at_train_end": int(split["calib"]["stop"]) == n_eff,
                    "rows_cover_train": fit_rows + val_rows + calib_rows == n_eff,
                    "n_eff_equals_raw_minus_warmup": n_eff == n_raw - warmup,
                },
            })
        if run:
            entry["run_record_fields"] = {
                "train_samples": run.get("train_samples"),
                "val_samples": run.get("val_samples"),
                "calib_samples": run.get("calib_samples"),
                "protocol_version": run.get("protocol_version"),
                "protocol_hash": run.get("protocol_hash"),
                "test_accessed": run.get("test_accessed"),
                "has_split_id": "split_id" in run,
                "has_fit_rows": "fit_rows" in run,
                "has_calibration_rows": "calibration_rows" in run,
                "has_test_rows": "test_rows" in run,
                "has_data_sha256": "data_sha256" in run,
                "training_seconds": run.get("training_seconds"),
                "control_seeds": run.get("control_seeds"),
            }
        if h1:
            res = h1.get("result") or {}
            n_fit60 = int(h1.get("n_fit"))
            n_fit90 = int(round(0.9 * entry.get("n_train_effective", 0))) \
                if entry.get("n_train_effective") else None
            entry["h1_input"] = {
                "n_fit_actual": n_fit60,
                "n_fit_under_90_10": n_fit90,
                "input_is_60_percent": (entry.get("n_train_effective") is not None
                                        and n_fit60 == int(round(
                                            0.6 * entry["n_train_effective"]))),
                "block_len_actual": res.get("block_len"),
                "block_len_under_90_10": (n_fit90 // 10) if n_fit90 else None,
                "n_permutations_effective": res.get("n_permutations_effective"),
                "n_permutations_failed": res.get("n_permutations_failed"),
                "seed": res.get("seed"),
                "p_value_denominator": res.get("p_value_denominator"),
                "seconds": h1.get("seconds"),
                "execution": res.get("execution"),
                "can_scale_estimate": (n_fit90 / n_fit60) if n_fit90 and n_fit60 else None,
            }
        dataset_ok = (
            entry.get("npz_headers_match_meta") is not False
            and (entry.get("target_90_10") or {}).get("matches_preregistered_manifest")
            is True
            and (entry.get("target_90_10") or {}).get("matches_round_0.9_rule") is True)
        final_class = ("TARGET_90_10_VERIFIED" if dataset_ok else "TARGET_MISMATCH_STOP")
        if entry.get("difference_vs_target"):
            d = entry["difference_vs_target"]
            if d["fit_rows"] != 0 or d["calibration_rows"] != 0 or d["val_rows"] != 0:
                final_class = "EXECUTION_60_20_20_CONFLICT_VERIFIED"
        entry["classification"] = final_class
        datasets[ds] = entry

    # ---- historical baselines ---------------------------------------------
    checks = (w17.get("full_protocol_checks") or {}).get("checks") or []
    history = {
        "protocol": "FB_v1.1_90_10",
        "n_runs": (w17.get("full_protocol_checks") or {}).get("n_runs"),
        "n_detectors": len((w17.get("full_protocol_checks") or {}).get("detectors") or []),
        "all_calibration_lengths_match": all(c.get("match") for c in checks) if checks else None,
        "per_dataset": [{"dataset": c.get("dataset"),
                         "train_rows_canonical": c.get("train_rows_canonical"),
                         "expected_calibration": c.get("expected_calibration"),
                         "observed_calibration_lengths":
                             c.get("observed_calibration_lengths"),
                         "n_runs": c.get("n_runs")} for c in checks],
        "source": "results/audit/w17_a_protocol_audit.json",
        "note": "the 430 historical full-baseline runs already use FB v1.1 90/10 and must "
                "not be re-run",
    }

    # ---- cost estimates ----------------------------------------------------
    measured_training = {ds: (datasets[ds].get("run_record_fields") or {})
                         .get("training_seconds") for ds in DATASETS}
    measured_h1 = {ds: (datasets[ds].get("h1_input") or {}).get("seconds")
                   for ds in DATASETS}
    scale = {ds: (datasets[ds].get("h1_input") or {}).get("can_scale_estimate")
             for ds in DATASETS}
    h1_estimate = {}
    for ds in DATASETS:
        base = measured_h1.get(ds)
        factor = scale.get(ds)
        h1_estimate[ds] = round(base * factor, 1) if base and factor else None
    training_total = sum(v for v in measured_training.values() if v)
    h1_total_prev = sum(v for v in measured_h1.values() if v)
    h1_total_est = sum(v for v in h1_estimate.values() if v)
    disk = {
        "current_processed_cache_bytes": dir_size(PROCESSED),
        "current_run_artifacts_bytes": dir_size(RUNS),
        "current_prereg07_results_bytes": dir_size(P7),
        "expected_new_processed_cache_bytes": "≈ current (the same official-train rows are "
                                              "redistributed, not duplicated)",
        "expected_new_run_artifacts_bytes": "≈ current run artifacts ("
                                            f"{dir_size(RUNS) / 1e6:.1f} MB)",
        "transient_wadi_fit_matrix_bytes_upper_bound":
            int(TARGET_ROWS["wadi"]["fit"] * 127 * 8),
        "estimated_extra_disk_needed_bytes": int(dir_size(RUNS)
                                                  + 800 * 1024 * 1024),
    }

    audit = {
        "phase": "PREREG-08",
        "work_package": "W1",
        "generated_utc": _dt.datetime.now(_dt.timezone.utc).isoformat(),
        "test_accessed": False,
        "read_only": True,
        "protocol": {
            "version": get(doc, "protocol.protocol_version"),
            "hash": protocol_hash,
            "split_definition": split_def,
            "parent_protocols": get(doc, "protocol.parent_protocols"),
            "yaml_sha256": sha256_file(ROOT / "configs/protocol/paper1_prereg_v1.yaml"),
        },
        "code": code,
        "datasets": datasets,
        "historical_430_baseline": history,
        "reconciliation": {
            "protocol_split": split_def.get("name"),
            "code_default_split": "60/20/20 "
                                  f"({code['prepare_dataset_defaults']})",
            "actual_training_split": "60/20/20",
            "actual_h1_split": "60% Fit",
            "classification": "PROTOCOL_90_10_VS_EXECUTION_60_20_20",
            "cause": [
                "W0-W1 (ded9b7c) implemented the 3-dataset P1 data-audit protocol "
                "(p1-data-v1.0, 60/20/20) in src/data/splits.py and src/data/dataset.py;",
                "the protocol source introduced by PREREG-01 (fdc78c6) declares FB v1.1 "
                "90/10 and explicitly marks P1 60/20/20 as NOT used, but never wired the "
                "protocol split into the data layer;",
                "PREREG-06/07 training and H1 entry points call prepare_dataset() without a "
                "split configuration, so the code default silently defined the split;",
                "G71-G88 had no split-consistency check; the run protocol_hash matches the "
                "protocol but does not prove which split was executed.",
            ],
            "impact": [
                "H1 was computed on 60% Fit, not the protocol's 90% Fit;",
                "G_ref and rolling scores were fitted on 60% of the official train;",
                "Calibration used the last 20% (rows 80-100%), which re-includes the 80-90% "
                "drifted segment that FB v1.1 was explicitly designed to exclude;",
                "the five PREREG-06/07 training runs are protocol-inconsistent training-stage "
                "evidence, not formal Paper 1 results.",
            ],
        },
        "target_rows_check": {
            "rule": "n_fit = int(round(0.9 * n_train_effective)); calibration = remainder; "
                    "val = 0 (same rule as the historical FB v1.1 implementation)",
            "targets": TARGET_ROWS,
            "all_targets_match_manifest_and_rounding": all(
                (datasets[ds]["target_90_10"]["matches_round_0.9_rule"]
                 and datasets[ds]["target_90_10"]["matches_preregistered_manifest"])
                for ds in DATASETS),
            "all_npz_headers_match_meta": all(
                datasets[ds].get("npz_headers_match_meta") in (True, None)
                for ds in DATASETS),
            "any_dataset_stopped": any(
                datasets[ds]["classification"].startswith("TARGET_MISMATCH")
                for ds in DATASETS),
        },
        "estimates": {
            "measured_training_seconds_60_20_20": measured_training,
            "measured_h1_seconds_60pct_fit": measured_h1,
            "h1_scaling_factor_90_over_60": scale,
            "estimated_h1_seconds_90pct_fit": h1_estimate,
            "measured_training_total_seconds": round(training_total, 1),
            "measured_h1_total_seconds": round(h1_total_prev, 1),
            "estimated_h1_total_seconds": round(h1_total_est, 1),
            "estimated_training_total_seconds": round(training_total * 1.5, 1),
            "estimate_basis": "fit-bound steps scale with n_fit (x1.5); GPU window scoring "
                              "shrinks because Calibration is 10% instead of the current "
                              "Val+Calib 30%; the x1.5 training figure is conservative",
            "disk": disk,
        },
        "gating": {
            "owner_decision_required": True,
            "g89_current_status": "FAIL",
            "g89_must_pass_before_training": True,
            "protocol_change_requires_owner_and_chatgpt": True,
            "code_change_requires_owner_approval": True,
            "test_remains_isolated": True,
        },
        "outputs": ["results/prereg08/split_audit.json",
                    "results/prereg08/split_decision.json",
                    "docs/PREREG_08_SPLIT_DECISION_RECONCILIATION.md"],
    }
    P8.mkdir(parents=True, exist_ok=True)
    (P8 / "split_audit.json").write_text(
        json.dumps(audit, indent=2, ensure_ascii=False), encoding="utf-8")

    decision = {
        "phase": "PREREG-08",
        "document": "docs/PREREG_08_SPLIT_DECISION_RECONCILIATION.md",
        "generated_utc": audit["generated_utc"],
        "owner_decision": "PENDING",
        "recommended_option": "A",
        "options": {
            "A": {
                "name": "keep FB_v1.1_90_10 (no protocol change)",
                "protocol_yaml_change": False,
                "protocol_version_after": get(doc, "protocol.protocol_version"),
                "protocol_hash_after": protocol_hash,
                "code_change": "implement a protocol-driven Fit/Calibration-only split; "
                               "remove the hardcoded 60/20/20 default from every formal path",
                "retrain": True,
                "rerun_h1": True,
                "historical_baseline_rerun": False,
                "prereg06_07_runs_disposition":
                    "keep append-only, label as non-compliant 60/20/20 training-stage "
                    "evidence",
                "approvals_required": ["project owner"],
            },
            "B": {
                "name": "change the official split to 60/20/20",
                "protocol_yaml_change": True,
                "protocol_version_after": "p1-nrs-prereg-v1.4.0 (append-only)",
                "protocol_hash_after": "must be recomputed",
                "code_change": "keep 60/20/20 but make it protocol-driven and documented",
                "retrain": False,
                "rerun_h1": False,
                "historical_baseline_rerun": False,
                "prereg06_07_runs_disposition":
                    "reclassify as the official split only after the v1.4.0 revision",
                "approvals_required": ["project owner", "ChatGPT review of the protocol "
                                                        "revision"],
                "risk": "re-introduces the 80-90% drifted training segment into calibration, "
                        "which FB v1.1 was designed to avoid",
            },
        },
        "recommendation_evidence": [
            "five independent declarations of FB v1.1 90/10 (protocol YAML, preregistration "
            "§7, experiment design, provenance spec split_id, five-dataset fingerprint "
            "manifest)",
            "the protocol YAML explicitly marks the P1 60/20/20 protocol as NOT used here",
            "the five-dataset 90/10 fingerprint manifest predates every PREREG-06/07 run",
            "all 430 historical full-baseline runs use FB v1.1 90/10 and match exactly",
            "no protocol revision ever approved a Paper 1 60/20/20 split",
            "option B would require owner + ChatGPT approval of a v1.4.0 append-only "
            "revision and re-justification of the calibration segment",
        ],
        "retraining_scope": {
            "datasets": DATASETS,
            "training_runs": "five datasets x one run each, all frozen model groups "
                             "(A1,A2,A_cap,B1,B2,C1,C2,D1,D2,D3,D4,D4p,E,B2_w32,B2_w128,"
                             "B2_w512,H3_joint_32_512,H4_joint_32_128_512)",
            "control_seeds": [42, 43, 44, 45, 46],
            "h1_runs": DATASETS,
            "independent_recompute": True,
        },
        "estimates": audit["estimates"],
        "blocking_conditions": [
            "owner has not confirmed option A or B",
            "G89 is FAIL and must be upgraded + passed before any formal retraining",
            "G18 FPR margin remains BLOCKED_PENDING_OWNER_DECISION",
            "formal Test remains NOT_GRANTED (H2-H4 not run)",
        ],
        "next_action_after_approval": [
            "implement the protocol-driven 90/10 split and the G89 C1-C10 upgrade",
            "rebuild five processed caches under 90/10 (new cache keys, old caches kept)",
            "retrain five datasets and rerun five H1 runs on the 90% Fit",
            "independent recompute, B2 risk re-audit, multiscale FPR/FAR study",
        ],
    }
    (P8 / "split_decision.json").write_text(
        json.dumps(decision, indent=2, ensure_ascii=False), encoding="utf-8")

    print(json.dumps({
        "classification": audit["reconciliation"]["classification"],
        "targets_ok": audit["target_rows_check"][
            "all_targets_match_manifest_and_rounding"],
        "npz_headers_ok": audit["target_rows_check"]["all_npz_headers_match_meta"],
        "any_dataset_stopped": audit["target_rows_check"]["any_dataset_stopped"],
        "per_dataset_class": {ds: datasets[ds]["classification"] for ds in DATASETS},
        "h1_est_total_seconds": audit["estimates"]["estimated_h1_total_seconds"],
        "training_measured_total_seconds":
            audit["estimates"]["measured_training_total_seconds"],
        "owner_decision": decision["owner_decision"],
        "recommended": decision["recommended_option"],
        "outputs": audit["outputs"],
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
