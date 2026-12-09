"""PREREG-07-FINAL-AUDIT / W2: G89 — protocol split consistency gate.

Builds the real evidence from files (protocol YAML, implementation defaults and call
sites, preregistered fingerprint manifest, processed-cache metadata, run records, H1
records, W1.7-A historical protocol audit) and evaluates it with
:mod:`src.audit.split_consistency`.

Output: ``results/prereg07/g89_split_consistency.json``

Read-only with respect to experiments: no Test array/label is read, nothing is retrained,
no historical record is modified.  The gate is *allowed* to FAIL; a FAIL is the honest
result until the protocol/implementation/run conflict recorded in W1 is reconciled by the
project owner.
"""
from __future__ import annotations

import ast
import datetime as _dt
import hashlib
import inspect
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.audit.split_consistency import (  # noqa: E402
    SplitDefinition,
    evaluate_split_consistency,
    split_id_from_definition,
    split_signature,
)
from src.common.paths import PROCESSED, RESULTS  # noqa: E402
from src.data.splits import build_splits  # noqa: E402
from src.protocol import get, load_protocol  # noqa: E402

P7 = RESULTS / "prereg07"
DATASETS = ["swat", "psm", "msl", "smap", "wadi"]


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


def protocol_definition(doc) -> SplitDefinition:
    split = get(doc, "data.split_definition")
    fit_fraction = 0.9
    calibration_fraction = 0.1
    return SplitDefinition(
        name=str(split.get("name")),
        fit_fraction=fit_fraction,
        calibration_fraction=calibration_fraction,
        development_fraction=0.0,
        source=str(split.get("source")),
        test_definition=str(split.get("test_definition")),
        notes=(str(split.get("mixing_policy") or ""),),
    )


def code_evidence() -> dict:
    sig = inspect.signature(build_splits)
    fit_default = sig.parameters["fit_frac"].default
    val_default = sig.parameters["val_frac"].default
    dataset_py = (ROOT / "src/data/dataset.py").read_text(encoding="utf-8")
    cfg = re.search(r'"fit_frac":\s*([0-9.]+),\s*\n\s*"val_frac":\s*([0-9.]+)', dataset_py)
    if cfg:
        fit_default_datasets = float(cfg.group(1))
        val_default_datasets = float(cfg.group(2))
    else:
        fit_default_datasets = float(fit_default)
        val_default_datasets = float(val_default)

    # cache-key payload fields, extracted from the AST of dataset._cache_key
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
    no_split_config = 0
    for name in ("src/training/pipeline.py", "src/training/h1.py"):
        p = ROOT / name
        if not p.is_file():
            continue
        t = ast.parse(p.read_text(encoding="utf-8"))
        for node in ast.walk(t):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) \
                    and node.func.id == "prepare_dataset":
                kwargs = {k.arg for k in node.keywords}
                args = [ast.unparse(a) for a in node.args]
                passes_split = bool(kwargs & {"split_config", "fit_frac", "val_frac",
                                              "split_id", "split_definition"}) \
                    or "split" in " ".join(args)
                if not passes_split:
                    no_split_config += 1
                call_sites.append({"path": name, "line": node.lineno, "args": args,
                                   "kwargs": sorted(k for k in kwargs if k),
                                   "passes_split_config": passes_split})
    return {
        "fit_frac": fit_default_datasets,
        "val_frac": val_default_datasets,
        "build_splits_defaults": {"fit_frac": fit_default, "val_frac": val_default},
        "cache_key_fields": cache_fields,
        "call_sites_without_split_config": no_split_config,
        "call_sites": call_sites,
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
    runs = sorted(RESULTS.glob(f"runs/prereg06_{dataset}_w128__*"))
    for r in runs:
        rec = read_json(r / "run.json")
        if rec:
            return rec, r
    return None, None


def h1_record(dataset: str):
    for path in sorted((RESULTS / "prereg06/h1").glob("*/h1.json")):
        payload = read_json(path)
        if payload.get("dataset") == dataset:
            return payload, path
    return None, None


def build_dataset_evidence(definition: SplitDefinition):
    manifest = read_json(RESULTS / "preregistration" / "data_fingerprints.json", {})
    manifest_protocol = manifest.get("protocol")
    out = {}
    for ds in DATASETS:
        meta, meta_files = cache_meta(ds)
        run, run_dir = run_record(ds)
        h1, h1_path = h1_record(ds)
        pre = ((manifest.get("datasets") or {}).get(ds) or {}).get("split") or {}
        rec = {"display": ds.upper(), "manifest_protocol": manifest_protocol,
               "cache_meta": rel(meta_files[0]) if meta_files else None,
               "run_record": rel(run_dir / "run.json") if run_dir else None,
               "h1_record": rel(h1_path) if h1_path else None}
        if meta:
            split = meta["split"]
            n_eff = int(split["n_train_effective"])
            expected = definition.expected_rows(n_eff)
            rec.update({
                "n_train_effective": n_eff,
                "raw_train_rows": int(meta["raw"]["train_rows_raw"]),
                "warmup_drop_rows": int(meta["raw"]["warmup_drop_rows"]),
                "expected_fit_rows": expected["fit_rows"],
                "declared": {
                    "fit_rows": (pre.get("fit") or {}).get("rows"),
                    "development_rows": 0,
                    "development_rows_note":
                        "the FB v1.1 manifest records only Fit / Calibration / official Test; "
                        "no development (Val) split exists",
                    "calibration_rows": (pre.get("calibration") or {}).get("rows"),
                    "protocol": manifest_protocol,
                },
                "cache": {
                    "fit_rows": int(split["fit"]["n_rows"]),
                    "val_rows": int(split["val"]["n_rows"]),
                    "calib_rows": int(split["calib"]["n_rows"]),
                    "fit_frac": meta.get("fit_frac"),
                    "val_frac": meta.get("val_frac"),
                    "cache_key": meta_files[0].name.split("_", 1)[1].replace(".meta.json", ""),
                    "cache_version": meta.get("cache_version"),
                },
            })
        if run:
            rec["run"] = {
                "present": True,
                "split_id": run.get("split_id"),
                "fit_rows": run.get("fit_rows"),
                "val_rows": run.get("val_rows"),
                "calib_rows": run.get("calibration_rows"),
                "test_rows": run.get("test_rows"),
                "protocol_hash": run.get("protocol_hash"),
                "protocol_version": run.get("protocol_version"),
                "train_samples": run.get("train_samples"),
                "val_samples": run.get("val_samples"),
                "calib_samples": run.get("calib_samples"),
                "test_accessed": run.get("test_accessed"),
            }
        else:
            rec["run"] = {"present": False}
        if h1:
            rec["h1"] = {"n_fit": h1.get("n_fit"),
                         "n_permutations_effective": (h1.get("result") or {})
                         .get("n_permutations_effective"),
                         "test_accessed": h1.get("test_accessed")}
        out[ds] = rec
    return out


def cache_key_samples(datasets_evidence):
    """Show that the implementation's cache key changes when the split changes."""
    samples = []
    for ds in DATASETS:
        rec = datasets_evidence.get(ds) or {}
        if not rec.get("cache"):
            continue
        meta, _ = cache_meta(ds)
        if not meta:
            continue
        hashes = meta.get("raw_sha256") or {}
        warmup = int(meta["raw"]["warmup_drop_rows"])
        base = {"cache_version": meta.get("cache_version"), "dataset": ds, "raw": hashes,
                "warmup_drop": warmup}
        for label, fit_frac, val_frac in (("60/20/20", 0.6, 0.2), ("90/10", 0.9, 0.0)):
            payload = dict(base, fit_frac=fit_frac, val_frac=val_frac)
            samples.append({"dataset": ds, "split_signature": label,
                            "cache_key": sha256_json(payload)[:16]})
    return samples


def history_evidence(doc):
    w17 = read_json(RESULTS / "audit" / "w17_a_protocol_audit.json", {})
    protocols = w17.get("protocols") or {}
    entries = []
    for key, name in (("FB", "FB_v1.1_90_10"), ("P1", "p1-data-v1.0")):
        p = protocols.get(key) or {}
        if not p:
            continue
        entries.append({
            "protocol": name,
            "declared_split": p.get("split"),
            "source": p.get("source"),
            "datasets": p.get("datasets"),
            "n_runs": p.get("n_runs"),
            "n_detectors": p.get("n_detectors"),
            "mixed_into_current_results": False,
        })
    mixing_policy = str(get(doc, "data.split_definition.mixing_policy") or "")
    # cross-check the 430-run calibration lengths against the 90/10 rule
    checks = (w17.get("full_protocol_checks") or {}).get("checks") or []
    return {
        "entries": entries,
        "mixing_policy": mixing_policy,
        "n_baseline_runs": (w17.get("full_protocol_checks") or {}).get("n_runs"),
        "all_calibration_lengths_match": all(c.get("match") for c in checks) if checks else None,
        "w1_7_audit": rel(RESULTS / "audit" / "w17_a_protocol_audit.json"),
    }


def main() -> int:
    doc = load_protocol(verify=True)
    protocol_hash = get(doc, "protocol.protocol_hash")
    definition = protocol_definition(doc)
    code = code_evidence()
    datasets = build_dataset_evidence(definition)
    samples = cache_key_samples(datasets)
    history = history_evidence(doc)

    verdict = evaluate_split_consistency(
        protocol=definition,
        protocol_hash=protocol_hash,
        code=code,
        datasets=datasets,
        history=history,
        cache_key_samples=samples,
        owner_decision="PENDING",
    )
    verdict.update({
        "phase": "P1-NRS-PREREG-07-FINAL-AUDIT",
        "work_package": "W2",
        "generated_utc": _dt.datetime.now(_dt.timezone.utc).isoformat(),
        "test_accessed": False,
        "read_only": True,
        "protocol_version": get(doc, "protocol.protocol_version"),
        "protocol_hash": protocol_hash,
        "split_id": split_id_from_definition(definition),
        "split_signature": split_signature(definition),
        "evidence": {
            "protocol_yaml": "configs/protocol/paper1_prereg_v1.yaml",
            "protocol_yaml_sha256": sha256_file(
                ROOT / "configs/protocol/paper1_prereg_v1.yaml"),
            "fingerprint_manifest": "results/preregistration/data_fingerprints.json",
            "fingerprint_manifest_sha256": sha256_file(
                RESULTS / "preregistration" / "data_fingerprints.json"),
            "datasets": {ds: {k: v.get(k) for k in (
                "cache_meta", "run_record", "h1_record", "n_train_effective",
                "expected_fit_rows", "declared", "cache", "run", "h1")}
                for ds, v in datasets.items()},
            "code": code,
            "history": history,
            "cache_key_samples": samples,
        },
        "owner_decision_required": [
            "ratify FB v1.1 90/10 and authorise retraining under it, or",
            "approve an append-only protocol revision that legally redefines the Paper 1 "
            "split before any Test-based claim",
        ],
        "owner_decision": "PENDING",
        "split_provenance_audit": "results/prereg07/split_provenance_audit.json",
    })
    out = P7 / "g89_split_consistency.json"
    out.write_text(json.dumps(verdict, indent=2, ensure_ascii=False), encoding="utf-8")

    print(json.dumps({
        "gate": verdict["gate"], "status": verdict["status"],
        "n_failed": verdict["n_failed"], "n_blocked": verdict["n_blocked"],
        "checks_not_pass": [(c["id"], c["status"]) for c in verdict["checks"]
                            if c["status"] != "PASS"],
        "owner_decision": verdict["owner_decision"],
    }, ensure_ascii=False, indent=2))
    return 0 if verdict["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
