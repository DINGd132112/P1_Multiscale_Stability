"""Run provenance records for Paper 1.

Every formal run must carry the fields required by `configs/protocol/paper1_prereg_v1.yaml`
(`provenance.required_run_fields`). A record missing any required field is rejected: the run
cannot be marked formally completed. Records are written atomically and appended to an
append-only ledger; duplicate executions are detected by
`(protocol_hash, dataset, config_hash, seed)`.

This module performs no training.
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import json
import os
import platform
import subprocess
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

PROJECT_ROOT = Path(__file__).resolve().parents[1]
FINGERPRINT_MANIFEST = PROJECT_ROOT / "results" / "preregistration" / "data_fingerprints.json"


class ProvenanceError(RuntimeError):
    pass


class IncompleteRecordError(ProvenanceError):
    pass


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def canonical_json(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def sha256_file(path: Path, chunk: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        while True:
            b = fh.read(chunk)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def git_commit(repo: Path = PROJECT_ROOT) -> str:
    try:
        out = subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"],
                             capture_output=True, text=True, timeout=20)
        return out.stdout.strip() if out.returncode == 0 else "UNKNOWN"
    except Exception:
        return "UNKNOWN"


def utcnow() -> str:
    return _dt.datetime.utcnow().replace(microsecond=0).isoformat() + "Z"


def config_hash(config: Dict[str, Any]) -> str:
    return _sha256_text(canonical_json(config))[:16]


# ------------------------------------------------------------------ data fingerprint
def load_fingerprints(path: Path = FINGERPRINT_MANIFEST) -> Dict[str, Any]:
    path = Path(path)
    if not path.is_file():
        raise ProvenanceError(
            f"data fingerprint manifest missing: {path}; run scripts/build_data_fingerprints.py")
    return json.loads(path.read_text(encoding="utf-8"))


def dataset_fingerprint(dataset: str, path: Path = FINGERPRINT_MANIFEST) -> str:
    """Stable fingerprint of the exact canonical arrays + split boundaries of a dataset."""
    man = load_fingerprints(path)
    rec = (man.get("datasets") or {}).get(dataset)
    if not rec:
        raise ProvenanceError(f"no fingerprint recorded for dataset {dataset!r}")
    payload = {
        "dataset": dataset,
        "train_array_sha256": rec.get("train_array_sha256"),
        "test_array_sha256": rec.get("test_array_sha256"),
        "test_label_array_sha256": rec.get("test_label_array_sha256"),
        "split": rec.get("split"),
        "protocol": man.get("protocol"),
    }
    return _sha256_text(canonical_json(payload))


# ------------------------------------------------------------------ run record
@dataclass
class RunRecord:
    # required (checked against the protocol document, not hard-coded here)
    protocol_version: str
    protocol_hash: str
    git_commit: str
    data_fingerprint: str
    config_hash: str
    seed: int
    dataset: str
    split_id: str
    fit_rows: int
    calibration_rows: int
    test_rows: int
    device: str
    torch_version: str
    cuda_version: str
    started_utc: str
    finished_utc: str
    status: str
    # recommended
    run_id: str = ""
    model_version: Optional[str] = None
    model_weight_sha256: Optional[str] = None
    score_file_sha256: Optional[str] = None
    failure_reason: Optional[str] = None
    protocol_yaml_sha256: Optional[str] = None
    extra: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def validate_record(rec: Dict[str, Any], required_fields: List[str]) -> List[str]:
    """Return the list of required fields that are absent/empty in ``rec``."""
    problems: List[str] = []
    for name in required_fields:
        if name not in rec or rec[name] is None or rec[name] == "":
            problems.append(f"missing required field: {name}")
    if "status" in rec and rec.get("status") not in ("completed", "failed", "running"):
        problems.append(f"invalid status: {rec.get('status')!r}")
    if "seed" in rec and not isinstance(rec.get("seed"), int):
        problems.append("seed must be an int")
    for numeric in ("fit_rows", "calibration_rows", "test_rows"):
        if numeric in rec and not isinstance(rec.get(numeric), int):
            problems.append(f"{numeric} must be an int")
    return problems


def write_record(base_dir: Path, rec: Dict[str, Any], required_fields: List[str],
                 require_complete: bool = True) -> Path:
    """Atomically persist one run record; refuse to mark an incomplete run complete."""
    problems = validate_record(rec, required_fields)
    if require_complete and problems:
        raise IncompleteRecordError("; ".join(problems))
    if not rec.get("run_id"):
        rec = dict(rec)
        rec["run_id"] = _make_run_id(rec)
    base_dir = Path(base_dir)
    base_dir.mkdir(parents=True, exist_ok=True)
    target = base_dir / f"{rec['run_id']}.json"
    tmp = target.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(rec, indent=2, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, target)
    return target


def _make_run_id(rec: Dict[str, Any]) -> str:
    stamp = _dt.datetime.utcnow().strftime("%Y%m%dT%H%M%S")
    tail = "_".join(str(rec.get(k, "NA")) for k in ("dataset", "config_hash", "seed"))
    return f"{tail}__{stamp}"


class RunLedger:
    """Append-only JSONL ledger with duplicate-execution detection."""

    def __init__(self, path: Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if not self.path.exists():
            self.path.write_text("", encoding="utf-8")

    def keys(self) -> List[tuple]:
        keys = []
        for line in self.path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue
            keys.append(self._key(rec))
        return keys

    @staticmethod
    def _key(rec: Dict[str, Any]) -> tuple:
        return (rec.get("protocol_hash"), rec.get("dataset"), rec.get("config_hash"),
                rec.get("seed"))

    def is_duplicate(self, rec: Dict[str, Any]) -> bool:
        return self._key(rec) in set(self.keys())

    def append(self, rec: Dict[str, Any], allow_duplicate: bool = False) -> bool:
        """Append a record; returns True if appended, False if it was a detected duplicate."""
        if self.is_duplicate(rec) and not allow_duplicate:
            return False
        with open(self.path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, sort_keys=True, ensure_ascii=False) + "\n")
        return True


def environment_snapshot() -> Dict[str, Any]:
    info = {
        "python": platform.python_version(),
        "platform": platform.platform(),
        "git_commit": git_commit(),
        "executable": sys.executable,
    }
    try:
        import torch

        info["torch_version"] = torch.__version__
        info["cuda_version"] = torch.version.cuda
        info["cuda_available"] = bool(torch.cuda.is_available())
        info["device"] = "cuda" if torch.cuda.is_available() else "cpu"
    except Exception:  # pragma: no cover
        info["torch_version"] = None
        info["cuda_version"] = None
        info["cuda_available"] = None
        info["device"] = "cpu"
    return info
