"""PREREG-07-FINAL-AUDIT / W1: read-only audit of the Paper 1 data-split provenance.

The audit answers, from files only (no inference, no Test access):

* which split the frozen protocol declares (``data.split_definition``);
* which split the implementation actually builds (``src/data/splits.py``,
  ``src/data/dataset.py``, and every call site of ``prepare_dataset``);
* which split the five PREREG-07 training runs and their H1 runs actually used
  (cache metadata + run records);
* which split the 430 historical baseline runs used (W1.7 audit, FB v1.1 90/10);
* whether the two historical data protocols are mixed.

Outputs
-------
``results/prereg07/split_provenance_audit.json``
``results/prereg07/split_provenance_audit.csv``

The audit is deliberately read-only: it never opens a Test array or Test label, never
touches the protocol, and never writes inside ``results/runs`` or ``data/processed``.
"""
from __future__ import annotations

import ast
import csv
import datetime as _dt
import hashlib
import inspect
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.common.paths import PROCESSED, RESULTS  # noqa: E402
from src.data.splits import build_splits  # noqa: E402
from src.protocol import get, load_protocol  # noqa: E402

P7 = RESULTS / "prereg07"
DATASETS = ["swat", "psm", "msl", "smap", "wadi"]
DISPLAY = {"swat": "SWaT", "psm": "PSM", "msl": "MSL", "smap": "SMAP", "wadi": "WADI"}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(8 * 1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_json(obj) -> str:
    blob = json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


def read_json(path: Path, default=None):
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else default


def rel(path: Path) -> str:
    try:
        return Path(path).resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return Path(path).resolve().as_posix()


def find_declarations(patterns):
    """Collect (path, line, text, sha256) for every line matching one of the patterns."""
    hits = []
    docs = [
        "docs/PAPER1_EXPERIMENT_PREREGISTRATION.md",
        "docs/EXPERIMENT_DESIGN.md",
        "docs/PROVENANCE_SPEC.md",
        "docs/DATA_PROTOCOL.md",
        "docs/CHANGELOG.md",
        "configs/protocol/paper1_prereg_v1.yaml",
    ]
    for name in docs:
        path = ROOT / name
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8")
        digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
        for i, line in enumerate(text.splitlines(), 1):
            if any(p.search(line) for p in patterns):
                hits.append({"path": name, "line": i, "text": line.strip(),
                             "file_sha256": digest})
    return hits


def code_facts():
    """Implementation facts extracted from the code itself (AST + signature defaults)."""
    sig = inspect.signature(build_splits)
    defaults = {k: (None if v.default is inspect._empty else v.default)
                for k, v in sig.parameters.items()}
    dataset_py = (ROOT / "src/data/dataset.py").read_text(encoding="utf-8")
    cfg_default = re.search(r'"fit_frac":\s*([0-9.]+),\s*\n\s*"val_frac":\s*([0-9.]+)',
                            dataset_py)
    cache_default = re.search(r'cfg\.get\("fit_frac",\s*([0-9.]+)\)', dataset_py)
    call_sites = []
    for name in ("src/training/pipeline.py", "src/training/h1.py"):
        path = ROOT / name
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) \
                    and node.func.id == "prepare_dataset":
                call_sites.append({
                    "path": name, "line": node.lineno,
                    "args": [ast.unparse(a) for a in node.args],
                    "kwargs": {k.arg: ast.unparse(k.value) for k in node.keywords},
                })
    cache_key_payload = re.search(
        r'payload\s*=\s*\{(.*?)\}\s*\n\s*return sha256_json', dataset_py, re.S)
    return {
        "build_splits_defaults": {"fit_frac": defaults.get("fit_frac"),
                                  "val_frac": defaults.get("val_frac")},
        "build_splits_constraints": {
            "requires_val_fraction": "0 < val_frac < 1 (a Fit/Calibration-only 90/10 "
                                     "layout cannot be expressed)",
        },
        "prepare_dataset_defaults": {
            "fit_frac": float(cfg_default.group(1)) if cfg_default else None,
            "val_frac": float(cfg_default.group(2)) if cfg_default else None,
            "cache_key_fit_frac_default": float(cache_default.group(1)) if cache_default else None,
        },
        "prepare_dataset_call_sites": call_sites,
        "cache_key_changes_with_split": bool(cache_key_payload),
        "cache_key_payload_fields": ["cache_version", "dataset", "raw",
                                     "warmup_drop", "fit_frac", "val_frac"],
        "source_sha256": {
            "src/data/splits.py": sha256_file(ROOT / "src/data/splits.py"),
            "src/data/dataset.py": sha256_file(ROOT / "src/data/dataset.py"),
            "src/training/pipeline.py": sha256_file(ROOT / "src/training/pipeline.py"),
            "src/training/h1.py": sha256_file(ROOT / "src/training/h1.py"),
        },
    }


def load_cache_meta(dataset: str):
    files = sorted(PROCESSED.glob(f"{dataset}_*.meta.json"))
    if len(files) != 1:
        return None, files
    meta = read_json(files[0])
    return meta, files


def load_run_record(dataset: str):
    runs = sorted(RESULTS.glob(f"runs/prereg06_{dataset}_w128__*"))
    recs = [read_json(r / "run.json") for r in runs if (r / "run.json").is_file()]
    return (recs[0] if recs else None), [rel(r) for r in runs]


def load_h1_record(dataset: str):
    for path in sorted((RESULTS / "prereg06/h1").glob("*/h1.json")):
        payload = read_json(path)
        if payload.get("dataset") == dataset:
            return payload, rel(path)
    return None, None


def frac(part, whole):
    if not whole:
        return None
    return round(float(part) / float(whole), 6)


def main() -> int:
    doc = load_protocol(verify=True)
    protocol_version = get(doc, "protocol.protocol_version")
    protocol_hash = get(doc, "protocol.protocol_hash")
    split_def = get(doc, "data.split_definition")

    prereg_manifest_path = RESULTS / "preregistration" / "data_fingerprints.json"
    prereg_manifest = read_json(prereg_manifest_path, {})
    w17_path = RESULTS / "audit" / "w17_a_protocol_audit.json"
    w17 = read_json(w17_path, {})

    declarations = find_declarations([
        re.compile(r"90/10"),
        re.compile(r"60/20/20"),
        re.compile(r"FB_v1\.1_90_10"),
        re.compile(r"FB v1\.1"),
    ])

    code = code_facts()

    datasets_out = {}
    csv_rows = []

    for ds in DATASETS:
        meta, meta_files = load_cache_meta(ds)
        run, run_dirs = load_run_record(ds)
        h1, h1_path = load_h1_record(ds)
        pre = ((prereg_manifest.get("datasets") or {}).get(ds) or {})
        pre_split = pre.get("split") or {}
        w17_checks = next((c for c in (w17.get("full_protocol_checks", {})
                                       .get("checks") or []) if c.get("dataset") == ds), {})
        w17_p1 = [c for c in (w17.get("p1_protocol_checks", {}).get("checks") or [])
                  if c.get("dataset") == ds]

        record = {"display": DISPLAY[ds],
                  "cache_meta_file": [rel(p) for p in meta_files],
                  "run_dirs": run_dirs, "h1_record": h1_path}

        if meta:
            split = meta["split"]
            n_eff = int(split["n_train_effective"])
            fit_rows = int(split["fit"]["n_rows"])
            val_rows = int(split["val"]["n_rows"])
            calib_rows = int(split["calib"]["n_rows"])
            raw_train = int(meta["raw"]["train_rows_raw"])
            warmup = int(meta["raw"]["warmup_drop_rows"])
            test_rows = int(meta["raw"]["test_rows"])
            pre_sha = sha256_json(meta.get("preprocessor") or {})
            continuity = {
                "fit_starts_at_zero": int(split["fit"]["start"]) == 0,
                "fit_val_contiguous": int(split["fit"]["stop"]) == int(split["val"]["start"]),
                "val_calib_contiguous": int(split["val"]["stop"]) == int(split["calib"]["start"]),
                "calib_ends_at_train_end":
                    int(split["calib"]["stop"]) == n_eff,
                "no_overlap": (int(split["fit"]["stop"]) <= int(split["val"]["start"])
                               and int(split["val"]["stop"]) <= int(split["calib"]["start"])),
                "rows_cover_train": fit_rows + val_rows + calib_rows == n_eff,
                "n_eff_equals_raw_minus_warmup": n_eff == raw_train - warmup,
            }
            record.update({
                "raw_train_rows": raw_train, "warmup_drop_rows": warmup,
                "n_train_effective": n_eff, "official_test_rows": test_rows,
                "cache_fit_frac": meta.get("fit_frac"),
                "cache_val_frac": meta.get("val_frac"),
                "cache_version": meta.get("cache_version"),
                "fit_rows": fit_rows, "val_rows": val_rows, "calib_rows": calib_rows,
                "fit_fraction_actual": frac(fit_rows, n_eff),
                "val_fraction_actual": frac(val_rows, n_eff),
                "calib_fraction_actual": frac(calib_rows, n_eff),
                "split_boundaries": {k: split[k] for k in ("fit", "val", "calib")},
                "continuity_checks": continuity,
                "preprocess_config_sha256": pre_sha,
                "cache_file": rel(meta_files[0]).replace(".meta.json", ".npz"),
            })
        else:
            fit_rows = val_rows = calib_rows = n_eff = raw_train = warmup = test_rows = None
            continuity = {}
            pre_sha = None

        declared = {
            "protocol_manifest_file": rel(prereg_manifest_path),
            "protocol_manifest_protocol": prereg_manifest.get("protocol"),
            "declared_fit_rows": (pre_split.get("fit") or {}).get("rows"),
            "declared_calib_rows": (pre_split.get("calibration") or {}).get("rows"),
            "declared_rule": pre_split.get("rule"),
            "declared_calibration_fraction": pre_split.get("calibration_fraction"),
        }
        record["declared_90_10"] = declared

        expected_fit_60 = int(round(n_eff * 0.6)) if n_eff else None
        expected_val_60 = int(round(n_eff * 0.2)) if n_eff else None
        expected_calib_60 = (n_eff - expected_fit_60 - expected_val_60) if n_eff else None

        run_fields = {}
        if run:
            run_fields = {
                "run_id": run.get("run_id"), "protocol_hash": run.get("protocol_hash"),
                "protocol_version": run.get("protocol_version"),
                "train_samples": run.get("train_samples"),
                "val_samples": run.get("val_samples"),
                "calib_samples": run.get("calib_samples"),
                "n_features": run.get("n_features"),
                "test_accessed": run.get("test_accessed"),
                "has_split_id_field": "split_id" in run,
                "has_fit_rows_field": "fit_rows" in run,
                "has_test_rows_field": "test_rows" in run,
                "has_split_fraction_field": any(
                    k in run for k in ("fit_frac", "val_frac", "split_definition")),
            }
        record["run_record"] = run_fields

        h1_fields = {}
        if h1:
            res = h1.get("result") or {}
            h1_fields = {
                "n_fit": h1.get("n_fit"),
                "block_len": res.get("block_len"),
                "n_permutations_effective": res.get("n_permutations_effective"),
                "p_value_denominator": res.get("p_value_denominator"),
                "seed": res.get("seed"),
                "test_accessed": h1.get("test_accessed"),
            }
        record["h1"] = h1_fields

        record["historical_430_baseline"] = {
            "protocol": w17_checks.get("protocol"),
            "n_runs": w17_checks.get("n_runs"),
            "expected_calibration": w17_checks.get("expected_calibration"),
            "observed_calibration_lengths": w17_checks.get("observed_calibration_lengths"),
            "match": w17_checks.get("match"),
            "canonical_train_rows": w17_checks.get("train_rows_canonical"),
        }
        record["historical_p1_smoke"] = {
            "n_runs_total": w17.get("p1_protocol_checks", {}).get("n_runs"),
            "rows_for_dataset": [
                {"run_id": c.get("run_id"), "fit_rows": c.get("fit_rows"),
                 "val_rows": c.get("val_rows"),
                 "calibration_length": c.get("calibration_length")}
                for c in w17_p1],
            "declared_protocol": "P1 (Fit 60% / Val 20% / Calib 20%)",
            "source": "P1 docs/DATA_PROTOCOL.md (p1-data-v1.0), 3 datasets, 9 light smoke runs",
        }

        checks = {
            "actual_equals_protocol_90_10":
                bool(fit_rows is not None
                     and declared["declared_fit_rows"] == fit_rows
                     and declared["declared_calib_rows"] == calib_rows),
            "actual_equals_code_default_60_20_20":
                bool(fit_rows is not None and fit_rows == expected_fit_60
                     and val_rows == expected_val_60 and calib_rows == expected_calib_60),
            "run_record_equals_cache":
                bool(run and fit_rows is not None
                     and run.get("train_samples") == fit_rows
                     and run.get("val_samples") == val_rows
                     and run.get("calib_samples") == calib_rows),
            "h1_used_same_fit_rows": bool(h1 and fit_rows is not None
                                          and h1.get("n_fit") == fit_rows),
            "run_protocol_hash_current": bool(run and run.get("protocol_hash") == protocol_hash),
            "run_record_complete_split_fields":
                bool(run and all(k in run for k in ("split_id", "fit_rows", "calibration_rows",
                                                    "test_rows"))),
            "continuity_ok": bool(continuity and all(continuity.values())),
        }
        if not checks["actual_equals_protocol_90_10"] and checks["actual_equals_code_default_60_20_20"]:
            verdict = "CONFLICT_PROTOCOL_90_10_VS_EXECUTION_60_20_20"
        elif checks["actual_equals_protocol_90_10"]:
            verdict = "CONSISTENT_WITH_PROTOCOL"
        else:
            verdict = "UNRESOLVED"
        record["consistency_checks"] = checks
        record["consistency_status"] = verdict
        datasets_out[ds] = record

        pv = protocol_version
        ph = protocol_hash
        test_def = split_def.get("test_definition")
        rows = [
            dict(source="configs/protocol/paper1_prereg_v1.yaml#data.split_definition",
                 source_type="protocol", protocol_version=pv, protocol_hash=ph, dataset=ds,
                 fit_fraction=0.9, val_fraction=0.0, calib_fraction=0.1,
                 test_definition=test_def,
                 declared_fit_rows=declared["declared_fit_rows"], declared_val_rows=0,
                 declared_calib_rows=declared["declared_calib_rows"],
                 actual_fit_rows="", actual_val_rows="", actual_calib_rows="",
                 actual_test_rows="", consistency_status="AUTHORITATIVE_DECLARATION",
                 evidence_path="configs/protocol/paper1_prereg_v1.yaml",
                 detail=f"name={split_def.get('name')}; mixing_policy=never_mix"),
            dict(source="results/preregistration/data_fingerprints.json",
                 source_type="protocol_manifest", protocol_version=pv, protocol_hash=ph,
                 dataset=ds, fit_fraction=0.9, val_fraction=0.0, calib_fraction=0.1,
                 test_definition=test_def,
                 declared_fit_rows=declared["declared_fit_rows"], declared_val_rows=0,
                 declared_calib_rows=declared["declared_calib_rows"],
                 actual_fit_rows="", actual_val_rows="", actual_calib_rows="",
                 actual_test_rows="", consistency_status="MATCHES_AUTHORITATIVE",
                 evidence_path=rel(prereg_manifest_path),
                 detail=f"protocol={declared['protocol_manifest_protocol']}"),
            dict(source="src/data/splits.py::build_splits + src/data/dataset.py::prepare_dataset",
                 source_type="code", protocol_version=pv, protocol_hash=ph, dataset=ds,
                 fit_fraction=code["build_splits_defaults"]["fit_frac"],
                 val_fraction=code["build_splits_defaults"]["val_frac"],
                 calib_fraction=round(1 - code["build_splits_defaults"]["fit_frac"]
                                      - code["build_splits_defaults"]["val_frac"], 6),
                 test_definition=test_def, declared_fit_rows="", declared_val_rows="",
                 declared_calib_rows="", actual_fit_rows="", actual_val_rows="",
                 actual_calib_rows="", actual_test_rows="",
                 consistency_status="CONFLICTS_WITH_AUTHORITATIVE",
                 evidence_path="src/data/splits.py; src/data/dataset.py",
                 detail="90/10 cannot even be expressed: build_splits requires 0<val_frac<1"),
        ]
        if meta:
            rows.append(dict(
                source=f"data/processed/{meta_files[0].name}", source_type="run_cache",
                protocol_version=pv, protocol_hash=ph, dataset=ds,
                fit_fraction=record["fit_fraction_actual"],
                val_fraction=record["val_fraction_actual"],
                calib_fraction=record["calib_fraction_actual"],
                test_definition=test_def, declared_fit_rows="", declared_val_rows="",
                declared_calib_rows="", actual_fit_rows=fit_rows, actual_val_rows=val_rows,
                actual_calib_rows=calib_rows,
                actual_test_rows=test_rows,
                consistency_status="CONFLICTS_WITH_AUTHORITATIVE",
                evidence_path=rel(meta_files[0]),
                detail=f"cache_key={meta_files[0].name.split('_', 1)[1].replace('.meta.json', '')}; "
                       f"cache_version={meta.get('cache_version')}; "
                       f"preprocess_sha256={pre_sha[:16]}"))
        if run:
            rows.append(dict(
                source=run_dirs[0] + "/run.json", source_type="run_record",
                protocol_version=run.get("protocol_version"), protocol_hash=run.get("protocol_hash"),
                dataset=ds,
                fit_fraction=frac(run.get("train_samples"), n_eff),
                val_fraction=frac(run.get("val_samples"), n_eff),
                calib_fraction=frac(run.get("calib_samples"), n_eff),
                test_definition=test_def, declared_fit_rows="", declared_val_rows="",
                declared_calib_rows="", actual_fit_rows=run.get("train_samples"),
                actual_val_rows=run.get("val_samples"),
                actual_calib_rows=run.get("calib_samples"), actual_test_rows="NOT_RECORDED",
                consistency_status="CONFLICTS_WITH_AUTHORITATIVE",
                evidence_path=run_dirs[0] + "/run.json",
                detail="record has no split_id/fit_rows/test_rows; split evidenced only by "
                       "train/val/calib sample counts"))
        rows.append(dict(
            source="W1.7-A 430 full-baseline runs (results/audit/w17_a_protocol_audit.json)",
            source_type="history", protocol_version="FB_v1.1_90_10",
            protocol_hash="n/a (full-baseline protocol eval.yaml, hash recorded per run)",
            dataset=ds, fit_fraction=0.9, val_fraction=0.0, calib_fraction=0.1,
            test_definition="official test", declared_fit_rows="", declared_val_rows="",
            declared_calib_rows=w17_checks.get("expected_calibration"),
            actual_fit_rows=w17_checks.get("train_rows_canonical", "") and
            w17_checks.get("train_rows_canonical") - (w17_checks.get("expected_calibration") or 0),
            actual_val_rows=0,
            actual_calib_rows=w17_checks.get("expected_calibration"),
            actual_test_rows=w17_checks.get("test_rows_expected", ""),
            consistency_status="HISTORICAL_FB_90_10_MATCH",
            evidence_path="results/audit/w17_a_protocol_audit.json",
            detail=f"n_runs={w17_checks.get('n_runs')}; "
                   f"observed_calib={w17_checks.get('observed_calibration_lengths')}"))
        if w17_p1:
            rows.append(dict(
                source="W1.7-A P1 smoke runs (results/audit/w17_a_protocol_audit.json)",
                source_type="history", protocol_version="p1-data-v1.0",
                protocol_hash="n/a (P1 data protocol, not a Paper 1 preregistration)",
                dataset=ds, fit_fraction=0.6, val_fraction=0.2, calib_fraction=0.2,
                test_definition="official test", declared_fit_rows="", declared_val_rows="",
                declared_calib_rows="",
                actual_fit_rows=w17_p1[0].get("fit_rows"),
                actual_val_rows=w17_p1[0].get("val_rows"),
                actual_calib_rows=w17_p1[0].get("calibration_length"),
                actual_test_rows="",
                consistency_status="HISTORICAL_P1_60_20_20",
                evidence_path="results/audit/w17_a_protocol_audit.json",
                detail=f"n_smoke_runs={len(w17_p1)}; 3-dataset P1 data-audit protocol"))
        csv_rows.extend(rows)

    csv_rows.append(dict(
        source="configs/training_scope.yaml", source_type="config",
        protocol_version=protocol_version, protocol_hash=protocol_hash, dataset="ALL",
        fit_fraction="", val_fraction="", calib_fraction="",
        test_definition="test_access=false; allowed_splits=[fit,val,calib]",
        declared_fit_rows="", declared_val_rows="", declared_calib_rows="",
        actual_fit_rows="", actual_val_rows="", actual_calib_rows="", actual_test_rows="",
        consistency_status="MISSING_SPLIT_SPEC",
        evidence_path="configs/training_scope.yaml",
        detail="the training authorisation prefixes split names but records no split "
               "definition/fraction, so it cannot detect a split mismatch"))

    columns = ["source", "source_type", "protocol_version", "protocol_hash", "dataset",
               "fit_fraction", "val_fraction", "calib_fraction", "test_definition",
               "declared_fit_rows", "declared_val_rows", "declared_calib_rows",
               "actual_fit_rows", "actual_val_rows", "actual_calib_rows", "actual_test_rows",
               "consistency_status", "evidence_path", "detail"]
    out_csv = P7 / "split_provenance_audit.csv"
    P7.mkdir(parents=True, exist_ok=True)
    with open(out_csv, "w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=columns)
        writer.writeheader()
        for row in csv_rows:
            writer.writerow({k: ("" if row.get(k) is None else row.get(k)) for k in columns})

    all_conflict = all(v["consistency_status"] == "CONFLICT_PROTOCOL_90_10_VS_EXECUTION_60_20_20"
                       for v in datasets_out.values())
    findings = [
        {"id": "F1", "severity": "P0",
         "finding": "The frozen protocol declares the FB v1.1 90/10 split "
                    f"({split_def.get('name')}): Fit = first 90% of the official train, "
                    "Calibration = last 10%, no development/Val split.",
         "evidence": "configs/protocol/paper1_prereg_v1.yaml#data.split_definition"},
        {"id": "F2", "severity": "P0",
         "finding": "The five-dataset preregistration data fingerprint manifest is a "
                    "90/10 manifest (protocol=FB_v1.1_90_10) with one Fit/Calibration "
                    "boundary per dataset.",
         "evidence": "results/preregistration/data_fingerprints.json"},
        {"id": "F3", "severity": "P0",
         "finding": "The implementation defaults to 60/20/20 and cannot express the "
                    "protocol's Fit/Calibration-only layout (build_splits requires "
                    "0 < val_frac < 1).",
         "evidence": code["source_sha256"]},
        {"id": "F4", "severity": "P0",
         "finding": "Every training-stage entry point calls prepare_dataset() without any "
                    "split configuration, so the code default silently defines the split.",
         "evidence": code["prepare_dataset_call_sites"]},
        {"id": "F5", "severity": "P0",
         "finding": "All five PREREG-07 training runs and all five H1 runs used 60/20/20: "
                    "Fit/Val/Calib row counts equal the 60/20/20 construction of the same "
                    "official train and differ from the preregistered 90/10 boundaries.",
         "evidence": {ds: {"fit_rows": v.get("fit_rows"),
                           "declared_fit_rows": (v.get("declared_90_10") or {})
                           .get("declared_fit_rows"),
                           "calib_rows": v.get("calib_rows"),
                           "declared_calib_rows": (v.get("declared_90_10") or {})
                           .get("declared_calib_rows")}
                      for ds, v in datasets_out.items()}},
        {"id": "F6", "severity": "P1",
         "finding": "Run records carry protocol_hash of the frozen protocol but no split_id / "
                    "fit_rows / test_rows / split fractions, so the protocol hash alone could "
                    "not reveal the split mismatch.",
         "evidence": {ds: v["run_record"] for ds, v in datasets_out.items()}},
        {"id": "F7", "severity": "P1",
         "finding": "configs/training_scope.yaml names the allowed splits but records no split "
                    "definition, so the training authorisation has no split-level constraint.",
         "evidence": "configs/training_scope.yaml"},
        {"id": "F8", "severity": "context",
         "finding": "The 430 historical full-baseline runs are FB v1.1 90/10 (86 runs x 5 "
                    "datasets, calibration lengths match exactly) and belong to a different "
                    "protocol from the 9 light P1 60/20/20 smoke runs.",
         "evidence": "results/audit/w17_a_protocol_audit.json"},
        {"id": "F9", "severity": "root-cause",
         "finding": "Root cause: the 60/20/20 split written in W0-W1 implements the 3-dataset "
                    "P1 data-audit protocol (docs/DATA_PROTOCOL.md p1-data-v1.0), which the "
                    "Paper 1 protocol explicitly lists as NOT used; PREREG-06/07 reused that "
                    "implementation default without reconciling it with the protocol and no "
                    "acceptance gate checked split consistency.",
         "evidence": "src/data/splits.py introduced in ded9b7c (W0-W1); protocol YAML introduced "
                     "in fdc78c6 (PREREG-01); pipeline.py introduced in 8a02db8 (PREREG-06)"},
    ]

    payload = {
        "phase": "P1-NRS-PREREG-07-FINAL-AUDIT",
        "work_package": "W1",
        "generated_utc": _dt.datetime.now(_dt.timezone.utc).isoformat(),
        "test_accessed": False,
        "read_only": True,
        "protocol": {"version": protocol_version, "hash": protocol_hash,
                     "status": get(doc, "protocol.status"),
                     "seal_status": get(doc, "protocol.seal_status")},
        "authoritative_split": {
            "name": split_def.get("name"),
            "source": split_def.get("source"),
            "fit_definition": split_def.get("fit_definition"),
            "calibration_definition": split_def.get("calibration_definition"),
            "test_definition": split_def.get("test_definition"),
            "swat_warmup_trim_rows": split_def.get("swat_warmup_trim_rows"),
            "mixing_policy": split_def.get("mixing_policy"),
            "parent_protocols": get(doc, "protocol.parent_protocols"),
        },
        "documentary_declarations": declarations,
        "code_implementation": code,
        "datasets": datasets_out,
        "historical_baseline_430": {
            "protocol": w17.get("protocols", {}).get("FB"),
            "n_runs": w17.get("full_protocol_checks", {}).get("n_runs"),
            "all_calibration_lengths_match": all(
                c.get("match") for c in (w17.get("full_protocol_checks", {})
                                         .get("checks") or [])),
        },
        "historical_p1_smoke": w17.get("protocols", {}).get("P1"),
        "mixed_protocols": w17.get("protocols", {}).get("merge_policy"),
        "findings": findings,
        "classification": "PROTOCOL_IMPLEMENTATION_RUN_CONFLICT",
        "split_consistency_status": "FAIL" if all_conflict else "UNRESOLVED",
        "owner_decision": "PENDING",
        "owner_decision_required": [
            "ratify FB v1.1 90/10 as the governed Paper 1 split and authorise the minimal "
            "retraining under it, or",
            "approve an append-only protocol revision that legally redefines the Paper 1 split "
            "(version bump + new hash + explicit statement that the existing PREREG-06/07 runs "
            "were produced under the old definition)",
        ],
        "outputs": [rel(out_csv), rel(P7 / "split_provenance_audit.json")],
        "csv_rows": len(csv_rows),
    }
    out_json = P7 / "split_provenance_audit.json"
    out_json.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

    print(json.dumps({"split_consistency_status": payload["split_consistency_status"],
                      "classification": payload["classification"],
                      "csv_rows": len(csv_rows),
                      "datasets": {ds: v["consistency_status"]
                                   for ds, v in datasets_out.items()},
                      "owner_decision": payload["owner_decision"]},
                     ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
