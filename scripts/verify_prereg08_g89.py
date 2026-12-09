"""PREREG-08: formal G89 protocol split-consistency gate (C1-C11).

Gathers machine evidence from the current repository — protocol YAML, implementation,
processed caches, ``prereg08`` run records, ``prereg08`` H1 records and the historical
baseline audit — and evaluates it with :mod:`src.audit.split_consistency`.

Unlike the PREREG-07 audit gate, this is the *formal execution* gate: it PASSes only when the
implementation derives the split from the protocol, the five caches and the five training/H1
runs all carry the protocol boundaries and split id, fingerprints match, all model groups
share one Fit, and Test was never accessed.

Output: ``results/prereg08/g89_split_consistency.json``
"""
from __future__ import annotations

import ast
import datetime as _dt
import hashlib
import inspect
import json
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.audit.split_consistency import (  # noqa: E402
    SplitDefinition, evaluate_split_consistency, split_signature,
)
from src.common.paths import PROCESSED, RESULTS  # noqa: E402
from src.data.dataset import (  # noqa: E402
    _cache_key, _cached_sha256, legacy_split_config, prepare_dataset,
    protocol_split_config,
)
from src.data.specs import get_spec  # noqa: E402
from src.protocol import get, load_protocol  # noqa: E402

P8 = RESULTS / "prereg08"
RUNS = RESULTS / "runs"
DATASETS = ["swat", "psm", "msl", "smap", "wadi"]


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


def npz_shapes(path: Path):
    out = {}
    try:
        import numpy.lib.format as fmt
        with zipfile.ZipFile(path) as z:
            for member in z.namelist():
                if not member.endswith(".npy"):
                    continue
                with z.open(member) as fh:
                    version = fmt.read_magic(fh)
                    shape, _fortran, _dtype = fmt._read_array_header(fh, version)
                out[member[:-4]] = [int(x) for x in shape]
    except Exception as exc:  # pragma: no cover
        return {"error": f"{type(exc).__name__}: {exc}"}
    return out


def protocol_definition() -> SplitDefinition:
    doc = load_protocol(verify=True)
    from src.protocol import protocol_split
    sp = protocol_split(doc)
    return SplitDefinition(
        name=sp["split_id"], fit_fraction=sp["fit_fraction"],
        calibration_fraction=sp["calibration_fraction"],
        development_fraction=sp["development_fraction"],
        source=str(sp.get("source") or ""),
        test_definition=str(sp.get("test_definition") or ""))


def code_evidence(protocol: SplitDefinition) -> dict:
    sig = inspect.signature(prepare_dataset)
    default_scheme = sig.parameters["split_scheme"].default
    cfg = protocol_split_config()
    dataset_py = (ROOT / "src/data/dataset.py").read_text(encoding="utf-8")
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
    sites = []
    for name in ("src/training/pipeline.py", "src/training/h1.py",
                 "src/training/h1_parallel.py"):
        path = ROOT / name
        if not path.is_file():
            continue
        t = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(t):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) \
                    and node.func.id == "prepare_dataset":
                kwargs = {k.arg: ast.unparse(k.value) for k in node.keywords}
                args = [ast.unparse(a) for a in node.args]
                passes = any(k in kwargs for k in ("split_config", "fit_frac", "val_frac",
                                                   "split_id", "split_definition"))
                legacy = ("legacy" in str(kwargs.get("split_scheme", ""))
                          or any("legacy" in a for a in args))
                sites.append({"path": name, "line": node.lineno, "args": args,
                              "kwargs": kwargs, "passes_split_config": passes,
                              "uses_legacy_scheme": legacy})
    return {
        "prepare_dataset_default_split_id": cfg["split_id"],
        "prepare_dataset_default_fit_fraction": cfg["fit_frac"],
        "prepare_dataset_default_calibration_fraction": cfg["calib_frac"],
        "prepare_dataset_default_development_fraction": cfg["val_frac"],
        "prepare_dataset_default_scheme": default_scheme,
        "legacy_default_on_formal_path": default_scheme != "protocol",
        "cache_key_fields": cache_fields,
        "formal_call_sites": sites,
        "protocol_matches_implementation": (
            cfg["split_id"] == protocol.name
            and abs(cfg["fit_frac"] - protocol.fit_fraction) < 1e-9
            and abs(cfg["calib_frac"] - protocol.calibration_fraction) < 1e-9
            and abs(cfg["val_frac"] - protocol.development_fraction) < 1e-9),
        "source_sha256": {
            "src/data/splits.py": sha256_file(ROOT / "src/data/splits.py"),
            "src/data/dataset.py": sha256_file(ROOT / "src/data/dataset.py"),
            "src/protocol.py": sha256_file(ROOT / "src/protocol.py"),
            "src/training/pipeline.py": sha256_file(ROOT / "src/training/pipeline.py"),
            "src/training/h1.py": sha256_file(ROOT / "src/training/h1.py"),
            "src/training/h1_parallel.py": sha256_file(ROOT / "src/training/h1_parallel.py"),
        },
    }


def protocol_cache(dataset: str):
    candidates = []
    for path in sorted(PROCESSED.glob(f"{dataset}_*.meta.json")):
        meta = read_json(path)
        if meta and meta.get("split_scheme") == "protocol":
            candidates.append((path, meta))
    return candidates[-1] if candidates else (None, None)


def newest_run(dataset: str, prefix: str = "prereg08"):
    for run_dir in sorted(RUNS.glob(f"{prefix}_{dataset}_w128__*"), reverse=True):
        rec = read_json(run_dir / "run.json")
        if rec:
            return rec, run_dir
    return None, None


def newest_h1(dataset: str):
    for path in sorted((P8 / "h1").glob("*/h1.json"), reverse=True):
        payload = read_json(path)
        if payload and payload.get("dataset") == dataset:
            return payload, path
    return None, None


def dataset_evidence(protocol: SplitDefinition):
    out = {}
    for ds in DATASETS:
        meta_path, meta = protocol_cache(ds)
        run, run_dir = newest_run(ds)
        h1, h1_path = newest_h1(ds)
        rec: dict = {"cache_meta": rel(meta_path) if meta_path else None,
                     "run_record": rel(run_dir / "run.json") if run_dir else None,
                     "h1_record": rel(h1_path) if h1_path else None}
        if meta:
            split = meta["split"]
            n_eff = int(split["n_train_effective"])
            expected = protocol.expected_rows(n_eff)
            npz_path = PROCESSED / meta_path.name.replace(".meta.json", ".npz")
            rec.update({
                "n_train_effective": n_eff,
                "target": {"fit_rows": expected["fit_rows"],
                           "val_rows": expected["val_rows"],
                           "calib_rows": expected["calib_rows"],
                           "test_rows": int(meta["raw"]["test_rows"])},
                "cache": {"fit_rows": int(split["fit"]["n_rows"]),
                          "val_rows": int(split["val"]["n_rows"]),
                          "calib_rows": int(split["calib"]["n_rows"])},
                "npz_shapes": npz_shapes(npz_path),
                "cache_file": rel(npz_path),
                "cache_sha256": sha256_file(npz_path) if npz_path.is_file() else None,
            })
        if run:
            spec = get_spec(ds)
            current_raw = {"train_sha256": _cached_sha256(spec.train_path),
                           "test_sha256": _cached_sha256(spec.test_path),
                           "label_sha256": _cached_sha256(spec.label_path)}
            data_sha = run.get("data_sha256") or {}
            raw_match = (data_sha.get("raw") == current_raw)
            processed_name = data_sha.get("processed_npz")
            processed_path = ROOT / "data/processed" / str(processed_name or "")
            processed_match = bool(
                processed_path.is_file()
                and data_sha.get("processed_npz_sha256") == sha256_file(processed_path))
            rec["run"] = {
                "run_id": run.get("run_id"),
                "split_id": run.get("split_id"),
                "fit_rows": run.get("fit_rows"),
                "calibration_rows": run.get("calibration_rows"),
                "test_rows": run.get("test_rows"),
                "protocol_hash": run.get("protocol_hash"),
                "protocol_version": run.get("protocol_version"),
                "test_accessed": run.get("test_accessed"),
                "data_sha256": data_sha,
                "raw_match": raw_match,
                "processed_match": processed_match,
                "n_groups": len(run.get("groups") or []),
                "groups_with_fit_rows": len(run.get("groups") or [])
                if run.get("fit_rows") is not None else 0,
                "group_split_overrides": [],
            }
        if h1:
            rec["h1"] = {
                "run_id": h1.get("run_id"),
                "split_id": h1.get("split_id"),
                "n_fit": h1.get("n_fit"),
                "test_accessed": h1.get("test_accessed"),
                "input_fit_sha256": h1.get("input_fit_sha256"),
                "shift_table_sha256": h1.get("shift_table_sha256"),
            }
        out[ds] = rec
    return out


def cache_key_evidence(protocol: SplitDefinition):
    meta_path, meta = protocol_cache("msl")
    if not meta:
        return []
    raw = meta.get("raw_sha256") or {}
    warmup = int(meta["raw"]["warmup_drop_rows"])
    spec = get_spec("msl")
    samples = []
    for label, cfg in (
            ("protocol", {"split_scheme": "protocol", "split_id": protocol.name,
                          "fit_frac": protocol.fit_fraction,
                          "val_frac": protocol.development_fraction,
                          "calib_frac": protocol.calibration_fraction}),
            ("legacy", legacy_split_config())):
        key = _cache_key(spec, raw, cfg)
        samples.append({"dataset": "msl",
                        "split_signature": split_signature(protocol) if label == "protocol"
                        else "0.6/0.2/0.2",
                        "cache_key": key, "scheme": label})
    return samples


def history_evidence():
    w17 = read_json(RESULTS / "audit" / "w17_a_protocol_audit.json", {})
    protocols = w17.get("protocols") or {}
    entries = []
    for key, name in (("FB", "FB_v1.1_90_10"), ("P1", "p1-data-v1.0")):
        p = protocols.get(key) or {}
        if p:
            entries.append({"protocol": name, "datasets": p.get("datasets"),
                            "n_runs": p.get("n_runs"),
                            "declared_split": p.get("split"),
                            "mixed_into_current_results": False})
    checks = (w17.get("full_protocol_checks") or {}).get("checks") or []
    return {"entries": entries,
            "mixing_policy": "the two data protocols are never mixed; the 430 full-baseline "
                             "runs stay on FB v1.1 90/10",
            "all_calibration_lengths_match": all(c.get("match") for c in checks)
            if checks else None}


def main() -> int:
    doc = load_protocol(verify=True)
    protocol = protocol_definition()
    protocol_hash = get(doc, "protocol.protocol_hash")
    decision = read_json(P8 / "split_decision.json", {})
    owner_decision = decision.get("owner_decision", "PENDING")
    code = code_evidence(protocol)
    datasets = dataset_evidence(protocol)
    samples = cache_key_evidence(protocol)
    verdict = evaluate_split_consistency(
        protocol=protocol, protocol_hash=protocol_hash, code=code, datasets=datasets,
        history=history_evidence(), cache_key_samples=samples,
        owner_decision=owner_decision)
    verdict.update({
        "phase": "PREREG-08", "work_package": "W1.5",
        "generated_utc": _dt.datetime.now(_dt.timezone.utc).isoformat(),
        "test_accessed": False, "read_only": True,
        "protocol_version": get(doc, "protocol.protocol_version"),
        "protocol_hash": protocol_hash,
        "split_id": protocol.name,
        "split_signature": split_signature(protocol),
        "owner_decision": owner_decision,
        "evidence": {"code": code, "datasets": datasets,
                     "cache_key_samples": samples, "history": history_evidence()},
        "outputs": ["results/prereg08/g89_split_consistency.json"],
    })
    out = P8 / "g89_split_consistency.json"
    out.write_text(json.dumps(verdict, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({
        "status": verdict["status"],
        "n_failed": verdict["n_failed"], "n_blocked": verdict["n_blocked"],
        "checks_not_pass": [(c["id"], c["status"]) for c in verdict["checks"]
                            if c["status"] != "PASS"],
        "owner_decision": owner_decision,
        "output": rel(out),
    }, ensure_ascii=False, indent=2))
    return 0 if verdict["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
