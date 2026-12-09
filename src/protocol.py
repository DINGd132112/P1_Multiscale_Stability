"""Protocol source of truth for Paper 1 (P1-NRS-PREREG-01).

The protocol is defined in `configs/protocol/paper1_prereg_v1.yaml` and is the **only** protocol
definition that code in this phase is allowed to read.  This module:

* loads and schema-validates the YAML;
* computes the protocol hash over the canonical JSON of the document with the `protocol_hash`
  field masked to null (so the hash is self-consistent and independent of its own storage);
* verifies a sealed hash when one is present;
* exposes typed accessors and the governance guard (`assert_experiment_authorised`).

No model training happens here.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PROTOCOL_PATH = PROJECT_ROOT / "configs" / "protocol" / "paper1_prereg_v1.yaml"
SEAL_SUFFIX = ".sealed.sha256"


class ProtocolError(RuntimeError):
    pass


class ExperimentNotAuthorised(ProtocolError):
    pass


#: required dotted paths; every one must exist and be non-null
REQUIRED_FIELDS: List[str] = [
    "protocol.protocol_version",
    "protocol.protocol_hash",
    "protocol.status",
    "project.paper",
    "project.research_phase",
    "data.datasets",
    "data.dataset_fingerprint.scheme",
    "data.dataset_fingerprint.manifest",
    "data.split_definition.name",
    "data.split_definition.fit_definition",
    "data.split_definition.calibration_definition",
    "data.split_definition.test_definition",
    "data.window_definition.relationship_spans_steps",
    "data.window_definition.rq1_block_rule",
    "evaluation.primary_protocol",
    "evaluation.calibration_protocol",
    "evaluation.primary_fpr",
    "evaluation.target_fprs",
    "evaluation.primary_metric",
    "evaluation.diagnostics_required",
    "evaluation.time_block_fpr.n_blocks",
    "evaluation.identifiability.rule",
    "research.rqs",
    "research.hypothesis_ids.candidates",
    "research.groups",
    "research.statistics.bootstrap_reps",
    "reproducibility.random_seeds",
    "reporting.time_block_fpr",
    "reporting.calibration_ess",
    "reporting.effective_tail_points",
    "provenance.required_run_fields",
    "governance.experiment_authorisation",
]


def canonical_json(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def load_yaml(path: Path = DEFAULT_PROTOCOL_PATH) -> Dict[str, Any]:
    path = Path(path)
    if not path.is_file():
        raise ProtocolError(f"protocol file not found: {path}")
    with open(path, "r", encoding="utf-8") as fh:
        doc = yaml.safe_load(fh)
    if not isinstance(doc, dict):
        raise ProtocolError("protocol root must be a mapping")
    return doc


def get(doc: Dict[str, Any], dotted: str, default: Any = None) -> Any:
    node: Any = doc
    for part in dotted.split("."):
        if not isinstance(node, dict) or part not in node:
            return default
        node = node[part]
    return node


def missing_fields(doc: Dict[str, Any]) -> List[str]:
    missing = []
    for path in REQUIRED_FIELDS:
        value = get(doc, path, None)
        if value is None or (isinstance(value, (str, list, dict)) and len(value) == 0):
            missing.append(path)
    return missing


def masked_doc(doc: Dict[str, Any]) -> Dict[str, Any]:
    """Deep copy with the protocol_hash field masked to null."""
    clone = json.loads(json.dumps(doc, ensure_ascii=False))
    if isinstance(clone.get("protocol"), dict):
        clone["protocol"]["protocol_hash"] = None
    return clone


def compute_protocol_hash(doc: Dict[str, Any]) -> str:
    """SHA-256 over the canonical JSON of the masked document."""
    return hashlib.sha256(canonical_json(masked_doc(doc)).encode("utf-8")).hexdigest()


def seal_path(protocol_path: Path = DEFAULT_PROTOCOL_PATH) -> Path:
    return Path(protocol_path).with_suffix(SEAL_SUFFIX)


def load_protocol(path: Path = DEFAULT_PROTOCOL_PATH, verify: bool = True) -> Dict[str, Any]:
    """Load, validate and (optionally) verify the sealed protocol hash."""
    doc = load_yaml(path)
    missing = missing_fields(doc)
    if missing:
        raise ProtocolError(f"protocol is missing required fields: {missing}")
    computed = compute_protocol_hash(doc)
    declared = get(doc, "protocol.protocol_hash")
    if declared in (None, "", "SEAL_PENDING"):
        if verify:
            raise ProtocolError(
                "protocol is not sealed; run `python scripts/validate_protocol.py --seal`")
    elif verify and declared != computed:
        raise ProtocolError(
            f"protocol hash mismatch: declared={declared} computed={computed}; "
            "the file changed after sealing (bump protocol_version and reseal)")
    sidecar = seal_path(path)
    if verify and sidecar.is_file():
        sealed = sidecar.read_text(encoding="utf-8").strip()
        if sealed != computed:
            raise ProtocolError("sidecar seal does not match the current protocol content")
    return doc


def protocol_hash(doc: Dict[str, Any]) -> str:
    return compute_protocol_hash(doc)


# ------------------------------------------------------------------ accessors
def datasets(doc: Dict[str, Any]) -> List[str]:
    return [d["name"] for d in get(doc, "data.datasets", [])]


def target_fprs(doc: Dict[str, Any]) -> List[float]:
    return [float(x) for x in get(doc, "evaluation.target_fprs", [])]


def primary_fpr(doc: Dict[str, Any]) -> float:
    return float(get(doc, "evaluation.primary_fpr"))


def primary_metric(doc: Dict[str, Any]) -> str:
    return str(get(doc, "evaluation.primary_metric"))


def relationship_spans(doc: Dict[str, Any]) -> List[int]:
    return [int(x) for x in get(doc, "data.window_definition.relationship_spans_steps", [])]


def seeds(doc: Dict[str, Any]) -> Dict[str, List[int]]:
    return {k: [int(x) for x in v] for k, v in get(doc, "reproducibility.random_seeds", {}).items()}


def rq_ids(doc: Dict[str, Any]) -> List[str]:
    return [r["id"] for r in get(doc, "research.rqs", [])]


def required_run_fields(doc: Dict[str, Any]) -> List[str]:
    return list(get(doc, "provenance.required_run_fields", []))


def authorisation(doc: Dict[str, Any]) -> str:
    return str(get(doc, "governance.experiment_authorisation", "UNKNOWN"))


def assert_experiment_authorised(doc: Dict[str, Any]) -> None:
    """Raise unless the protocol explicitly grants formal-experiment authorisation."""
    state = authorisation(doc).upper()
    if state != "GRANTED":
        raise ExperimentNotAuthorised(
            f"formal experiments are not authorised (governance.experiment_authorisation="
            f"{state!r}); this phase may only build frameworks and run read-only audits")
