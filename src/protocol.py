"""Protocol source of truth for Paper 1 (v1.3.0, PREREG-05 Acceptance Patch).

The protocol is defined in `configs/protocol/paper1_prereg_v1.yaml` and is the **only** protocol
definition that code in this phase is allowed to read.  This module:

* loads and schema-validates the YAML;
* computes the protocol hash over the canonical JSON of the document with the `protocol_hash`
  field masked to null (self-consistent, independent of its own storage);
* verifies the hash record.  Because the revision is **not finally sealed**, a revision-hash file
  (`paper1_prereg_v1.revision.sha256`) is used while `protocol.status` starts with `REVISION`;
  the final seal file (`paper1_prereg_v1.sealed.sha256`) is used only for a frozen protocol;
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
REVISION_SUFFIX = ".revision.sha256"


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
    "data.window_definition.rq2_relation_window_steps",
    "data.window_definition.span_grid_steps",
    "data.window_definition.rq1_block_partition.n_blocks",
    "data.window_definition.rq1_block_partition.mean_block_len_min",
    "data.window_definition.rq1_block_partition.mean_block_len_max",
    "data.window_definition.rq1_block_partition.remainder_rule",
    "data.window_definition.rq1_block_partition.min_block_rows",
    "data.window_definition.rq1_circular_shift.n_permutations",
    "data.window_definition.rq1_circular_shift.random_seed",
    "data.window_definition.rq1_circular_shift.shift_sampling",
    "data.window_definition.rq1_circular_shift.reject_rule",
    "data.window_definition.rq1_circular_shift.run_record_fields",
    "data.window_definition.rq1_circular_shift.p_value_denominator",
    "data.window_definition.rq1_circular_shift.all_permutations_required",
    "evaluation.primary_protocol",
    "evaluation.calibration_protocol",
    "evaluation.primary_fpr",
    "evaluation.target_fprs",
    "evaluation.primary_metric",
    "evaluation.diagnostics_required",
    "evaluation.time_block_fpr.n_blocks",
    "evaluation.event_evaluation.enabled",
    "evaluation.event_evaluation.point_adjust",
    "evaluation.event_evaluation.minimum_events",
    "evaluation.event_evaluation.hit_definition",
    "evaluation.event_evaluation.matching_algorithm",
    "evaluation.event_evaluation.required_counts",
    "evaluation.fpr_non_inferiority.status",
    "evaluation.fpr_non_inferiority.freeze_policy",
    "evaluation.fpr_non_inferiority.candidate_schemes",
    "evaluation.fpr_non_inferiority.statistical_test",
    "evaluation.fpr_non_inferiority.statistical_test.alpha_one_sided",
    "evaluation.fpr_non_inferiority.statistical_test.required_metrics",
    "evaluation.fpr_non_inferiority.statistical_test.unit_consistency_rule",
    "evaluation.identifiability.rule",
    "research.anomaly_layers.marginal.definition",
    "research.anomaly_layers.conditional_response.definition",
    "research.anomaly_layers.relational.definition",
    "research.groups",
    "research.rqs",
    "research.hypothesis_ids.candidates",
    "research.hypothesis_ids.h2_necessary_conditions",
    "research.primary_comparisons",
    "research.seed_and_statistical_unit.primary_unit",
    "research.seed_and_statistical_unit.deterministic_groups",
    "research.seed_and_statistical_unit.stochastic_groups",
    "research.seed_and_statistical_unit.seed_role",
    "research.seed_and_statistical_unit.seed_aggregation.d_e_ap_aggregation_order",
    "research.seed_and_statistical_unit.seed_aggregation.required_seeds",
    "research.seed_and_statistical_unit.effect_size_policy",
    "research.statistics.bootstrap_reps",
    "research.statistics.bootstrap_type",
    "research.statistics.bootstrap_contract",
    "research.statistics.seed_aggregation",
    "research.statistics.effect_size_fields",
    "research.statistics.block_lengths_steps",
    "research.support_rules.H2_overall",
    "research.groups_capacity.dimensions",
    "research.groups_capacity.matching_rule",
    "research.fpr_decision.rule",
    "relationships.estimators",
    "relationships.marginal_contamination_diagnostics",
    "reproducibility.random_seeds",
    "reporting.time_block_fpr",
    "reporting.calibration_ess",
    "reporting.effective_tail_points",
    "reporting.event_metrics",
    "reporting.fpr_non_inferiority",
    "provenance.required_run_fields",
    "governance.experiment_authorisation",
    "governance.owner_decisions_required",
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
    clone = json.loads(json.dumps(doc, ensure_ascii=False))
    if isinstance(clone.get("protocol"), dict):
        clone["protocol"]["protocol_hash"] = None
    return clone


def compute_protocol_hash(doc: Dict[str, Any]) -> str:
    return hashlib.sha256(canonical_json(masked_doc(doc)).encode("utf-8")).hexdigest()


def seal_path(protocol_path: Path = DEFAULT_PROTOCOL_PATH) -> Path:
    return Path(protocol_path).with_suffix(SEAL_SUFFIX)


def revision_path(protocol_path: Path = DEFAULT_PROTOCOL_PATH) -> Path:
    return Path(protocol_path).with_suffix(REVISION_SUFFIX)


def hash_record_path(doc: Dict[str, Any], protocol_path: Path = DEFAULT_PROTOCOL_PATH) -> Path:
    """Revision hash while the revision is pending review; final seal once frozen."""
    status = str(get(doc, "protocol.status", "") or "")
    if status.upper().startswith("REVISION"):
        return revision_path(protocol_path)
    return seal_path(protocol_path)


def load_protocol(path: Path = DEFAULT_PROTOCOL_PATH, verify: bool = True) -> Dict[str, Any]:
    doc = load_yaml(path)
    missing = missing_fields(doc)
    if missing:
        raise ProtocolError(f"protocol is missing required fields: {missing}")
    computed = compute_protocol_hash(doc)
    declared = get(doc, "protocol.protocol_hash")
    record = hash_record_path(doc, Path(path))
    if declared in (None, "", "SEAL_PENDING", "REVISION_HASH_PENDING"):
        if verify:
            raise ProtocolError(
                "protocol hash is not recorded; run `python scripts/validate_protocol.py --seal`")
    elif verify and declared != computed:
        raise ProtocolError(
            f"protocol hash mismatch: declared={declared} computed={computed}; "
            "the file changed after the hash was recorded")
    if verify and not record.is_file():
        raise ProtocolError(f"hash record missing: {record}")
    if verify and record.is_file():
        recorded = record.read_text(encoding="utf-8").strip()
        if recorded != computed:
            raise ProtocolError(f"hash record does not match the current protocol content: {record}")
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


def span_grid(doc: Dict[str, Any]) -> List[int]:
    return [int(x) for x in get(doc, "data.window_definition.span_grid_steps", [])]


def rq2_window(doc: Dict[str, Any]) -> int:
    return int(get(doc, "data.window_definition.rq2_relation_window_steps"))


def seeds(doc: Dict[str, Any]) -> Dict[str, List[int]]:
    return {k: [int(x) for x in v] for k, v in get(doc, "reproducibility.random_seeds", {}).items()}


def rq_ids(doc: Dict[str, Any]) -> List[str]:
    return [r["id"] for r in get(doc, "research.rqs", [])]


def groups(doc: Dict[str, Any]) -> Dict[str, Any]:
    return dict(get(doc, "research.groups", {}))


def primary_comparisons(doc: Dict[str, Any]) -> List[Dict[str, Any]]:
    return list(get(doc, "research.primary_comparisons", []))


def h2_conditions(doc: Dict[str, Any]) -> List[str]:
    return list(get(doc, "research.hypothesis_ids.h2_necessary_conditions", []))


def block_lengths(doc: Dict[str, Any]) -> Dict[str, int]:
    return {k: int(v) for k, v in get(doc, "research.statistics.block_lengths_steps", {}).items()}


def event_config(doc: Dict[str, Any]) -> Dict[str, Any]:
    return dict(get(doc, "evaluation.event_evaluation", {}))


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


# ---------------------------------------------------------------- frozen data split
#: The protocol's ``data.split_definition.name`` is the only split identifier a formal run
#: may use.  The ratios are frozen against that name so the YAML text (which is prose) stays
#: the single source of truth while the numbers cannot drift silently: if the YAML name
#: changes without a matching registry update, :func:`protocol_split` raises.
PROTOCOL_SPLIT_REGISTRY: Dict[str, Dict[str, float]] = {
    "FB_v1.1_90_10": {
        "fit_fraction": 0.90,
        "calibration_fraction": 0.10,
        "development_fraction": 0.00,
    },
}

#: split ids that are explicitly *not* the Paper 1 protocol (historical data-audit protocol)
NON_PROTOCOL_SPLIT_IDS = ("p1-data-v1.0", "legacy_60_20_20")


def protocol_split(doc: Optional[Dict[str, Any]] = None,
                   verify_text: bool = True) -> Dict[str, Any]:
    """Return the frozen split definition declared by the protocol YAML.

    The YAML prose is validated against the registered ratios: the split name must be
    registered, the Fit definition must state the 0.9 boundary and the Calibration
    definition must describe the remaining rows.  A mismatch raises ``ProtocolError``
    instead of silently falling back to a default.
    """
    doc = doc if doc is not None else load_protocol(verify=True)
    split_def = get(doc, "data.split_definition", {}) or {}
    name = str(split_def.get("name") or "")
    if name not in PROTOCOL_SPLIT_REGISTRY:
        raise ProtocolError(
            f"split definition {name!r} is not registered as a frozen protocol split; "
            f"registered: {sorted(PROTOCOL_SPLIT_REGISTRY)}")
    if name in NON_PROTOCOL_SPLIT_IDS:
        raise ProtocolError(f"{name!r} is a historical non-Paper-1 split id")
    fractions = dict(PROTOCOL_SPLIT_REGISTRY[name])
    if verify_text:
        fit_text = str(split_def.get("fit_definition") or "")
        calib_text = str(split_def.get("calibration_definition") or "")
        if "0.9" not in fit_text:
            raise ProtocolError(
                "protocol fit_definition does not state the frozen 0.9 boundary")
        if not calib_text.strip():
            raise ProtocolError("protocol calibration_definition is empty")
        total = (fractions["fit_fraction"] + fractions["calibration_fraction"]
                 + fractions["development_fraction"])
        if abs(total - 1.0) > 1e-9:
            raise ProtocolError(f"registered split fractions do not sum to 1: {total}")
    return {
        "split_id": name,
        "source": split_def.get("source"),
        "test_definition": split_def.get("test_definition"),
        "mixing_policy": split_def.get("mixing_policy"),
        "protocol_version": get(doc, "protocol.protocol_version"),
        "protocol_hash": get(doc, "protocol.protocol_hash"),
        **fractions,
    }


def protocol_split_id(doc: Optional[Dict[str, Any]] = None) -> str:
    return str(protocol_split(doc)["split_id"])
