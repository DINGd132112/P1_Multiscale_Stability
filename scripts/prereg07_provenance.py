"""PREREG-07 W4: protocol hash, data fingerprint and final_freeze provenance.

Computes the current protocol hash independently, reconstructs the protocol-hash history from
Git, links run records to the protocol they actually used, fingerprints all five datasets
(raw CSV + processed npz), and records the frozen external final_freeze.json.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.common.paths import RESULTS, ensure_dir  # noqa: E402
from src.common.runctx import atomic_write_json  # noqa: E402
from src.data.dataset import _cached_sha256  # noqa: E402
from src.data.specs import get_spec  # noqa: E402
from src.protocol import compute_protocol_hash, get, load_protocol  # noqa: E402

OUT = RESULTS / "prereg07"
YAML_REL = "configs/protocol/paper1_prereg_v1.yaml"
RAW_ROOT = Path(r"D:/第三篇论文/data/raw")
PROCESSED = ROOT / "data" / "processed"
FREEZE = Path(r"D:/第三篇论文/manifests/final_freeze.json")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(8 * 1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def git(*args) -> str:
    return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True,
                          text=True).stdout.strip()


def protocol_hash_at(commit: str) -> dict:
    try:
        text = subprocess.run(["git", "-C", str(ROOT), "show", f"{commit}:{YAML_REL}"],
                              capture_output=True, text=True, check=True).stdout
    except subprocess.CalledProcessError:
        return {"commit": commit, "yaml_present": False}
    with tempfile.NamedTemporaryFile("w", suffix=".yaml", delete=False, encoding="utf-8") as fh:
        fh.write(text)
        tmp = Path(fh.name)
    try:
        parsed = yaml.safe_load(text)
        return {"commit": commit, "yaml_present": True,
                "declared_hash": (parsed.get("protocol") or {}).get("protocol_hash"),
                "computed_hash": compute_protocol_hash(parsed)}
    finally:
        tmp.unlink(missing_ok=True)


def main() -> int:
    ensure_dir(OUT)
    doc = load_protocol(verify=True)
    current = {"version": get(doc, "protocol.protocol_version"),
               "hash": get(doc, "protocol.protocol_hash"),
               "file_sha256": sha256_file(ROOT / YAML_REL),
               "head": git("rev-parse", "HEAD")}

    commits = git("log", "--format=%H", "--", YAML_REL).splitlines()
    history = [protocol_hash_at(c) for c in commits]

    run_links = []
    for run in sorted((RESULTS / "runs").glob("prereg06_*")):
        rj = run / "run.json"
        if not rj.is_file():
            continue
        rec = json.loads(rj.read_text(encoding="utf-8"))
        run_links.append({
            "run_id": rec["run_id"], "dataset": rec["dataset"],
            "protocol_version": rec.get("protocol_version"),
            "protocol_hash": rec.get("protocol_hash"),
            "git_commit": rec.get("git_commit"),
            "matches_current_hash": rec.get("protocol_hash") == current["hash"],
            "config_hash": rec.get("config_hash"),
        })

    scope = yaml.safe_load((ROOT / "configs/training_scope.yaml").read_text(encoding="utf-8"))
    scope_auth = scope["training_authorisation"]

    datasets = {}
    for name in ("swat", "psm", "msl", "smap", "wadi"):
        spec = get_spec(name)
        entry = {
            "raw_sha256": {"train": _cached_sha256(spec.train_path),
                           "test": _cached_sha256(spec.test_path),
                           "label": _cached_sha256(spec.label_path)},
            "raw_sizes": {"train": spec.train_path.stat().st_size,
                          "test": spec.test_path.stat().st_size,
                          "label": spec.label_path.stat().st_size},
            "processed": None,
        }
        for npz in sorted(PROCESSED.glob(f"{name}_*.npz")):
            meta = npz.with_suffix(".meta.json")
            entry["processed"] = {"path": str(npz), "size": npz.stat().st_size,
                                  "sha256": sha256_file(npz),
                                  "meta": json.loads(meta.read_text(encoding="utf-8"))
                                  if meta.is_file() else None}
        datasets[name] = entry

    freeze = {
        "path": str(FREEZE), "exists": FREEZE.is_file(),
        "sha256": sha256_file(FREEZE) if FREEZE.is_file() else None,
        "size": FREEZE.stat().st_size if FREEZE.is_file() else None,
        "external_repo_head": subprocess.run(["git", "-C", str(FREEZE.parents[1]), "rev-parse",
                                              "HEAD"], capture_output=True, text=True).stdout.strip(),
        "external_git_status": subprocess.run(
            ["git", "-C", str(FREEZE.parents[1]), "status", "--porcelain", str(FREEZE)],
            capture_output=True, text=True).stdout.strip(),
        "decision": "keep as historical frozen record (PREREG-06 owner decision)",
        "decision_document": "docs/PREREG_06_FINAL_FREEZE_DECISION.md",
        "p1_modified": False,
    }

    atomic_write_json(OUT / "protocol_provenance.json", {
        "phase": "PREREG-07 W4", "current_protocol": current,
        "protocol_yaml_history": history, "runs": run_links,
        "training_scope": {"task": scope_auth.get("task"),
                           "base_commit": scope_auth.get("base_commit"),
                           "protocol_hash": scope_auth.get("protocol_hash"),
                           "allowed_datasets": scope_auth.get("allowed_datasets"),
                           "test_access": scope_auth.get("test_access")},
        "note": ("The protocol hash changed after the PREREG-05 acceptance commit when the H1 "
                 "input lock was added (0f0497d). PREREG-06 runs record the post-lock hash; the "
                 "PREREG-05 report cites the pre-lock hash. Historical records are not rewritten."),
    })
    atomic_write_json(OUT / "data_fingerprints.json", {
        "phase": "PREREG-07",
        "scheme": "sha256 of raw CSV files and of the P1 processed npz per dataset",
        "datasets": datasets,
    })
    atomic_write_json(OUT / "final_freeze_fingerprint.json", freeze)
    print(json.dumps({
        "protocol_version": current["version"], "protocol_hash": current["hash"],
        "history": [{"commit": h["commit"][:8], "declared": (h.get("declared_hash") or "")[:12],
                     "computed": (h.get("computed_hash") or "")[:12],
                     "match": h.get("declared_hash") == h.get("computed_hash")}
                    for h in history],
        "runs_matching_current": sum(1 for r in run_links if r["matches_current_hash"]),
        "n_runs": len(run_links),
        "freeze_sha256": freeze["sha256"],
        "datasets": {k: {"processed": (v["processed"] or {}).get("sha256", "")[:12]}
                     for k, v in datasets.items()},
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
