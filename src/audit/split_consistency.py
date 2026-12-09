"""G89 — formal protocol split-consistency gate (PREREG-08 upgrade).

The gate checks the ten necessary conditions fixed by the PREREG-08 task book plus the
historical-protocol boundary:

==========  ============================================================================
C1          the protocol declares the frozen split correctly
C2          the implementation derives that split from the protocol (no local default)
C3          every formal data-loading entry point uses the same protocol split
C4          the five dataset array boundaries equal the protocol row counts
C5          every run record carries ``split_id`` and it equals the protocol split id
C6          every run record carries ``fit_rows`` / ``calibration_rows`` / ``test_rows``
            and the values equal the protocol boundaries
C7          run-record data fingerprints (raw + processed arrays) match the files
C8          every H1 record's input length equals the formal Fit block
C9          all model groups of a run were fitted on the same Fit block
C10         the official Test split was not accessed
C11         the historical 430 full-baseline runs keep their own 90/10 protocol boundary
==========  ============================================================================

All checks are pure functions over explicit evidence so they are unit-testable.  The verdict
is ``PASS`` only when every check passes **and** the owner has confirmed the split; ``FAIL``
when a concrete conflict exists; ``BLOCKED`` when evidence is missing or the owner decision is
still pending.  FAIL always dominates BLOCKED.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple

TOL = 1e-9

REQUIRED_RUN_FIELDS = ("split_id", "fit_rows", "calibration_rows", "test_rows")
FIELD_ALIASES = {
    "split_id": ("split_id", "split_definition", "split_name"),
    "fit_rows": ("fit_rows",),
    "calibration_rows": ("calibration_rows", "calib_rows"),
    "test_rows": ("test_rows",),
}


class SplitConsistencyError(ValueError):
    """Malformed evidence (never used to soften a FAIL)."""


@dataclass(frozen=True)
class SplitDefinition:
    name: str
    fit_fraction: float
    calibration_fraction: float
    development_fraction: float = 0.0
    source: str = ""
    test_definition: str = ""
    notes: Tuple[str, ...] = ()

    def __post_init__(self) -> None:
        total = self.fit_fraction + self.calibration_fraction + self.development_fraction
        if abs(total - 1.0) > 1e-6:
            raise SplitConsistencyError(f"split fractions must sum to 1, got {total}")
        if min(self.fit_fraction, self.calibration_fraction,
               self.development_fraction) < 0:
            raise SplitConsistencyError("split fractions must be non-negative")

    def expected_rows(self, n_train_effective: int) -> Dict[str, int]:
        n = int(n_train_effective)
        fit = int(round(n * self.fit_fraction))
        dev = int(round(n * self.development_fraction))
        calib = n - fit - dev
        return {"fit_rows": fit, "val_rows": dev, "calib_rows": calib}


@dataclass
class Check:
    id: str
    name: str
    status: str
    detail: Any = None

    def as_dict(self) -> Dict[str, Any]:
        return {"id": self.id, "name": self.name, "status": self.status,
                "detail": self.detail}


def _num(value) -> Optional[float]:
    try:
        if value is None or value == "":
            return None
        out = float(value)
    except (TypeError, ValueError):
        return None
    return None if not math.isfinite(out) else out


def _problem(detail: Dict[str, Any], message: str) -> None:
    detail.setdefault("problems", []).append(message)


# --------------------------------------------------------------------- C1
def check_protocol(protocol: SplitDefinition, protocol_hash: str) -> Check:
    d: Dict[str, Any] = {"name": protocol.name, "hash": protocol_hash,
                         "fit_fraction": protocol.fit_fraction,
                         "calibration_fraction": protocol.calibration_fraction,
                         "development_fraction": protocol.development_fraction,
                         "source": protocol.source,
                         "test_definition": protocol.test_definition}
    problems: List[str] = []
    if not protocol.name:
        problems.append("protocol split name is empty")
    if not protocol.source:
        problems.append("protocol split source is empty")
    if len(protocol_hash) != 64:
        problems.append("protocol hash is not a 64-hex digest")
    if abs(protocol.fit_fraction + protocol.calibration_fraction
           + protocol.development_fraction - 1.0) > TOL:
        problems.append("protocol split fractions do not sum to 1")
    if problems:
        d["problems"] = problems
    return Check("C1", "protocol declares the frozen split correctly",
                 "PASS" if not problems else "FAIL", d)


# --------------------------------------------------------------------- C2
def check_code(protocol: SplitDefinition, code: Dict[str, Any],
               cache_key_samples: Optional[Sequence[Dict[str, Any]]] = None) -> Check:
    """Implementation must derive the protocol split; no local ratio may survive."""
    d: Dict[str, Any] = dict(code) if code else {}
    problems: List[str] = []
    default_id = code.get("prepare_dataset_default_split_id")
    if default_id != protocol.name:
        problems.append(f"prepare_dataset default split id is {default_id!r}, protocol is "
                        f"{protocol.name!r}")
    fit_frac = _num(code.get("prepare_dataset_default_fit_fraction"))
    calib_frac = _num(code.get("prepare_dataset_default_calibration_fraction"))
    dev_frac = _num(code.get("prepare_dataset_default_development_fraction"))
    if fit_frac is None or abs(fit_frac - protocol.fit_fraction) > TOL:
        problems.append(f"prepare_dataset fit fraction {fit_frac!r} != "
                        f"{protocol.fit_fraction}")
    if calib_frac is None or abs(calib_frac - protocol.calibration_fraction) > TOL:
        problems.append(f"prepare_dataset calibration fraction {calib_frac!r} != "
                        f"{protocol.calibration_fraction}")
    if dev_frac is None or abs(dev_frac - protocol.development_fraction) > TOL:
        problems.append(f"prepare_dataset development fraction {dev_frac!r} != "
                        f"{protocol.development_fraction}")
    if code.get("legacy_default_on_formal_path") is not False:
        problems.append("a legacy 60/20/20 default is still reachable on a formal path")
    fields = [str(f) for f in (code.get("cache_key_fields") or [])]
    if not fields:
        problems.append("cache-key field list is missing")
    else:
        if not any(f in ("fit_frac", "fit_fraction") for f in fields):
            problems.append("cache key does not include the fit fraction")
        if not any(f in ("calib_frac", "calibration_fraction") for f in fields):
            problems.append("cache key does not include the calibration fraction")
        if not any(f in ("split_id", "split_definition", "split_name") for f in fields):
            problems.append("cache key does not include the split id")
    samples = list(cache_key_samples or [])
    if samples:
        by_key: Dict[str, set] = {}
        for s in samples:
            by_key.setdefault(str(s.get("cache_key")), set()).add(
                str(s.get("split_signature")))
        collisions = {k: sorted(v) for k, v in by_key.items() if len(v) > 1}
        if collisions:
            problems.append(f"different split signatures share a cache key: {collisions}")
    if problems:
        d["problems"] = problems
    return Check("C2", "implementation derives the split from the protocol",
                 "PASS" if not problems else "FAIL", d)


# --------------------------------------------------------------------- C3
def check_entry_points(code: Dict[str, Any]) -> Check:
    """Every formal data-loading entry point must build the protocol split."""
    sites = list(code.get("formal_call_sites") or [])
    d: Dict[str, Any] = {"formal_call_sites": sites}
    if not sites:
        d["reason"] = "no formal prepare_dataset call sites recorded"
        return Check("C3", "all formal data-loading entry points are consistent", "BLOCKED", d)
    problems = []
    for site in sites:
        if site.get("passes_split_config"):
            problems.append(f"{site.get('path')}:{site.get('line')} passes a split "
                            f"configuration instead of the protocol split")
        if site.get("uses_legacy_scheme"):
            problems.append(f"{site.get('path')}:{site.get('line')} uses the legacy scheme")
    if problems:
        d["problems"] = problems
    return Check("C3", "all formal data-loading entry points are consistent",
                 "PASS" if not problems else "FAIL", d)


# --------------------------------------------------------------------- C4
def check_dataset_boundaries(protocol: SplitDefinition, datasets: Dict[str, Any]) -> Check:
    d: Dict[str, Any] = {"datasets": {}}
    if not datasets:
        d["reason"] = "no dataset evidence"
        return Check("C4", "five dataset array boundaries equal the protocol rows",
                     "BLOCKED", d)
    problems = []
    for ds, rec in datasets.items():
        rec = rec or {}
        n_eff = _num(rec.get("n_train_effective"))
        target = rec.get("target") or {}
        cache = rec.get("cache") or {}
        shapes = rec.get("npz_shapes") or {}
        entry = {"n_train_effective": n_eff, "target": target,
                 "cache_rows": cache.get("rows"), "npz_shapes": shapes}
        d["datasets"][ds] = entry
        if n_eff is None:
            problems.append(f"{ds}: n_train_effective missing")
            continue
        expected = protocol.expected_rows(int(n_eff))
        for proto_key, cache_key in (("fit_rows", "fit_rows"),
                                     ("val_rows", "val_rows"),
                                     ("calib_rows", "calib_rows")):
            if target.get(cache_key) is None:
                problems.append(f"{ds}: target {cache_key} missing")
            elif int(target[cache_key]) != expected[proto_key]:
                problems.append(f"{ds}: target {cache_key}={target[cache_key]} but protocol "
                                f"derives {expected[proto_key]}")
            if cache.get(cache_key) is None:
                problems.append(f"{ds}: executed {cache_key} missing")
            elif int(cache[cache_key]) != expected[proto_key]:
                problems.append(f"{ds}: executed {cache_key}={cache[cache_key]} but protocol "
                                f"derives {expected[proto_key]}")
        if shapes:
            if shapes.get("X_fit") and shapes["X_fit"][0] != expected["fit_rows"]:
                problems.append(f"{ds}: X_fit shape {shapes['X_fit']} != protocol Fit "
                                f"{expected['fit_rows']}")
            if shapes.get("X_calib") and shapes["X_calib"][0] != expected["calib_rows"]:
                problems.append(f"{ds}: X_calib shape {shapes['X_calib']} != protocol "
                                f"Calibration {expected['calib_rows']}")
        else:
            problems.append(f"{ds}: npz array shapes missing")
    if problems:
        d["problems"] = problems
    return Check("C4", "five dataset array boundaries equal the protocol rows",
                 "PASS" if not problems else "FAIL", d)


# --------------------------------------------------------------------- C5
def check_run_split_id(protocol: SplitDefinition, datasets: Dict[str, Any]) -> Check:
    d: Dict[str, Any] = {"runs": {}}
    problems = []
    for ds, rec in datasets.items():
        run = (rec or {}).get("run") or {}
        value = run.get("split_id")
        d["runs"][ds] = {"split_id": value, "present": bool(run)}
        if not run:
            problems.append(f"{ds}: run record missing")
        elif value in (None, ""):
            problems.append(f"{ds}: run record has no split_id")
        elif value != protocol.name:
            problems.append(f"{ds}: run split_id {value!r} != protocol {protocol.name!r}")
    status = "PASS" if not problems else (
        "BLOCKED" if all("no split_id" in p or "missing" in p for p in problems)
        else "FAIL")
    if problems:
        d["problems"] = problems
    return Check("C5", "every run record carries the protocol split_id", status, d)


# --------------------------------------------------------------------- C6
def check_run_rows(protocol: SplitDefinition, datasets: Dict[str, Any]) -> Check:
    d: Dict[str, Any] = {"runs": {}}
    problems = []
    for ds, rec in datasets.items():
        rec = rec or {}
        run = rec.get("run") or {}
        n_eff = _num(rec.get("n_train_effective"))
        observed = {}
        missing = []
        for field_name in REQUIRED_RUN_FIELDS:
            aliases = FIELD_ALIASES[field_name]
            found = next((run.get(a) for a in aliases if run.get(a) not in (None, "")), None)
            observed[field_name] = found
            if found is None:
                missing.append(field_name)
        d["runs"][ds] = {"observed": observed, "missing": missing}
        if missing:
            problems.append(f"{ds}: run record missing {missing}")
            continue
        if n_eff is None:
            problems.append(f"{ds}: n_train_effective missing")
            continue
        expected = protocol.expected_rows(int(n_eff))
        if int(observed["fit_rows"]) != expected["fit_rows"]:
            problems.append(f"{ds}: run fit_rows={observed['fit_rows']} != protocol "
                            f"{expected['fit_rows']}")
        if int(observed["calibration_rows"]) != expected["calib_rows"]:
            problems.append(f"{ds}: run calibration_rows={observed['calibration_rows']} != "
                            f"protocol {expected['calib_rows']}")
        if int(observed["test_rows"]) <= 0:
            problems.append(f"{ds}: run test_rows must be a positive metadata count")
    status = "PASS" if not problems else (
        "BLOCKED" if all("missing" in p for p in problems) else "FAIL")
    if problems:
        d["problems"] = problems
    return Check("C6", "run records carry the protocol Fit/Calibration/Test row counts",
                 status, d)


# --------------------------------------------------------------------- C7
def check_data_fingerprints(protocol_hash: str, datasets: Dict[str, Any]) -> Check:
    d: Dict[str, Any] = {"runs": {}}
    problems = []
    for ds, rec in datasets.items():
        run = (rec or {}).get("run") or {}
        entry = {"protocol_hash": run.get("protocol_hash"),
                 "raw_match": run.get("raw_match"),
                 "processed_match": run.get("processed_match"),
                 "data_sha256": run.get("data_sha256")}
        d["runs"][ds] = entry
        if not run:
            problems.append(f"{ds}: run record missing")
            continue
        if run.get("protocol_hash") != protocol_hash:
            problems.append(f"{ds}: run protocol_hash mismatch")
        if run.get("raw_match") is not True:
            problems.append(f"{ds}: run raw data fingerprint does not match the files")
        if run.get("processed_match") is not True:
            problems.append(f"{ds}: run processed-array fingerprint does not match the cache")
        if not run.get("data_sha256"):
            problems.append(f"{ds}: run record has no data_sha256 block")
    status = "PASS" if not problems else (
        "BLOCKED" if all("missing" in p or "no data_sha256" in p for p in problems)
        else "FAIL")
    if problems:
        d["problems"] = problems
    return Check("C7", "run-record data fingerprints match the files", status, d)


# --------------------------------------------------------------------- C8
def check_h1(protocol: SplitDefinition, datasets: Dict[str, Any]) -> Check:
    d: Dict[str, Any] = {"h1": {}}
    problems = []
    checked = 0
    for ds, rec in datasets.items():
        rec = rec or {}
        h1 = rec.get("h1") or {}
        n_eff = _num(rec.get("n_train_effective"))
        if not h1:
            d["h1"][ds] = {"present": False}
            continue
        checked += 1
        expected = protocol.expected_rows(int(n_eff))["fit_rows"] if n_eff else None
        entry = {"present": True, "n_fit": h1.get("n_fit"),
                 "expected_fit": expected, "split_id": h1.get("split_id"),
                 "input_fit_sha256": h1.get("input_fit_sha256"),
                 "shift_table_sha256": h1.get("shift_table_sha256")}
        d["h1"][ds] = entry
        if expected is None:
            problems.append(f"{ds}: n_train_effective missing")
        elif _num(h1.get("n_fit")) != expected:
            problems.append(f"{ds}: H1 n_fit={h1.get('n_fit')} != protocol Fit {expected}")
        if h1.get("split_id") != protocol.name:
            problems.append(f"{ds}: H1 split_id mismatch")
        if not h1.get("input_fit_sha256"):
            problems.append(f"{ds}: H1 input Fit hash missing")
        if not h1.get("shift_table_sha256"):
            problems.append(f"{ds}: H1 shift-table hash missing")
    if checked == 0:
        d["reason"] = "no H1 records"
        return Check("C8", "every H1 input length equals the formal Fit block", "BLOCKED", d)
    status = "PASS" if not problems else "FAIL"
    if problems:
        d["problems"] = problems
    return Check("C8", "every H1 input length equals the formal Fit block", status, d)


# --------------------------------------------------------------------- C9
def check_same_fit(protocol: SplitDefinition, datasets: Dict[str, Any]) -> Check:
    """One run = one bundle = one Fit for every model group."""
    d: Dict[str, Any] = {"runs": {}}
    problems = []
    for ds, rec in datasets.items():
        rec = rec or {}
        run = rec.get("run") or {}
        n_groups = run.get("n_groups")
        fit_groups = run.get("groups_with_fit_rows")
        entry = {"n_groups": n_groups, "groups_with_fit_rows": fit_groups,
                 "fit_rows": run.get("fit_rows"), "calib_rows": run.get("calibration_rows")}
        d["runs"][ds] = entry
        if not run:
            problems.append(f"{ds}: run record missing")
            continue
        if not n_groups:
            problems.append(f"{ds}: run record lists no model groups")
            continue
        if fit_groups is not None and int(fit_groups) != int(n_groups):
            problems.append(f"{ds}: only {fit_groups}/{n_groups} groups recorded the Fit rows")
        if run.get("group_split_overrides"):
            problems.append(f"{ds}: a model group overrides the split")
        if run.get("split_id") != protocol.name:
            problems.append(f"{ds}: run split_id mismatch")
    status = "PASS" if not problems else (
        "BLOCKED" if all("missing" in p for p in problems) else "FAIL")
    if problems:
        d["problems"] = problems
    return Check("C9", "all model groups of a run use the same Fit block", status, d)


# --------------------------------------------------------------------- C10
def check_test_isolation(datasets: Dict[str, Any], extra_records: Sequence[Dict[str, Any]] = ()) -> Check:
    d: Dict[str, Any] = {"runs": {}}
    problems = []
    records = list(extra_records)
    for ds, rec in datasets.items():
        run = (rec or {}).get("run") or {}
        h1 = (rec or {}).get("h1") or {}
        d["runs"][ds] = {"run_test_accessed": run.get("test_accessed"),
                         "h1_test_accessed": h1.get("test_accessed")}
        if run and run.get("test_accessed") is not False:
            problems.append(f"{ds}: training run did not assert test_accessed=false")
        if h1 and h1.get("test_accessed") is not False:
            problems.append(f"{ds}: H1 run did not assert test_accessed=false")
    for rec in records:
        if rec.get("test_accessed") is not False:
            problems.append(f"{rec.get('run_id')}: test_accessed is not false")
    if problems:
        d["problems"] = problems
    return Check("C10", "the official Test split was not accessed",
                 "PASS" if not problems else "FAIL", d)


# --------------------------------------------------------------------- C11
def check_history(protocol: SplitDefinition, history: Optional[Dict[str, Any]]) -> Check:
    history = history or {}
    entries = history.get("entries")
    d: Dict[str, Any] = {"entries": entries, "mixing_policy": history.get("mixing_policy")}
    if not entries:
        d["reason"] = "no historical protocol evidence"
        return Check("C11", "historical baseline protocol boundary stays explicit",
                     "BLOCKED", d)
    problems = []
    for entry in entries:
        name = entry.get("protocol")
        if not name:
            problems.append("history entry without a protocol name")
            continue
        if entry.get("mixed_into_current_results"):
            problems.append(f"historical protocol {name!r} is mixed into the current results")
        if entry.get("datasets") is None:
            problems.append(f"history entry {name!r} does not record its datasets")
    if not history.get("mixing_policy"):
        problems.append("no explicit mixing policy")
    if problems:
        d["problems"] = problems
    return Check("C11", "historical baseline protocol boundary stays explicit",
                 "PASS" if not problems else "FAIL", d)


# --------------------------------------------------------------------- evaluation
def evaluate_split_consistency(
    protocol: SplitDefinition,
    protocol_hash: str,
    code: Dict[str, Any],
    datasets: Dict[str, Any],
    history: Optional[Dict[str, Any]] = None,
    cache_key_samples: Optional[Sequence[Dict[str, Any]]] = None,
    owner_decision: Optional[str] = "PENDING",
) -> Dict[str, Any]:
    checks = [
        check_protocol(protocol, protocol_hash),
        check_code(protocol, code, cache_key_samples),
        check_entry_points(code),
        check_dataset_boundaries(protocol, datasets),
        check_run_split_id(protocol, datasets),
        check_run_rows(protocol, datasets),
        check_data_fingerprints(protocol_hash, datasets),
        check_h1(protocol, datasets),
        check_same_fit(protocol, datasets),
        check_test_isolation(datasets),
        check_history(protocol, history),
    ]
    failures = [c for c in checks if c.status == "FAIL"]
    blocked = [c for c in checks if c.status == "BLOCKED"]
    owner_ok = owner_decision not in (None, "", "PENDING", "PENDING_OWNER_DECISION")
    if failures:
        status = "FAIL"
    elif blocked or not owner_ok:
        status = "BLOCKED"
    else:
        status = "PASS"
    findings: List[str] = []
    for c in checks:
        if c.status == "PASS":
            continue
        detail = c.detail
        if isinstance(detail, dict):
            for p in detail.get("problems") or []:
                findings.append(f"{c.id} {c.name}: {p}")
            if detail.get("reason"):
                findings.append(f"{c.id} {c.name}: {detail['reason']}")
        else:
            findings.append(f"{c.id} {c.name}: {detail}")
    if status == "BLOCKED" and not owner_ok and not blocked:
        findings.append("G89 BLOCKED: the owner has not confirmed the formal Paper 1 split")
    return {
        "gate": "G89",
        "name": "Protocol Split Consistency Gate",
        "status": status,
        "protocol": {"name": protocol.name, "hash": protocol_hash,
                     "fit_fraction": protocol.fit_fraction,
                     "calibration_fraction": protocol.calibration_fraction,
                     "development_fraction": protocol.development_fraction},
        "owner_decision": owner_decision,
        "checks": [c.as_dict() for c in checks],
        "n_checks": len(checks),
        "n_failed": len(failures),
        "n_blocked": len(blocked),
        "findings": findings,
        "pass_condition": (
            "owner-confirmed split == protocol YAML == implementation default == every formal "
            "entry point == five dataset arrays == run records == H1 inputs; fingerprints "
            "match; all groups share one Fit; Test not accessed; historical boundary explicit"),
        "fail_condition": (
            "any concrete conflict between protocol, implementation, arrays, run records or "
            "H1 inputs, or two data protocols mixed in one result set"),
        "blocked_condition": (
            "missing evidence, or the owner has not confirmed the formal split definition"),
    }


def split_signature(definition: SplitDefinition) -> str:
    """Compact fraction signature used to prove cache keys separate splits."""
    return (f"{definition.fit_fraction:g}/{definition.development_fraction:g}/"
            f"{definition.calibration_fraction:g}")


def split_id_from_definition(definition: SplitDefinition) -> str:
    return definition.name
