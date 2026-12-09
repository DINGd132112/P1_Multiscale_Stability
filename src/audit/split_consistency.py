"""Protocol / implementation / run split-consistency checks (PREREG-07-FINAL-AUDIT, G89).

The Paper 1 preregistration fixes the data split in the protocol YAML
(``data.split_definition``), but the split is *executed* by the data layer and recorded in
run records.  A protocol hash alone cannot prove that the executed split followed the
protocol, so this module compares four independent layers:

1. the protocol declaration (``SplitDefinition``);
2. the implementation defaults and the ``prepare_dataset`` call sites;
3. the processed-cache metadata and run records of every dataset;
4. the H1 records and the historical baseline-protocol boundary.

The module is pure: every function takes explicit inputs and performs no I/O, so the
consistency rules are unit-testable with temporary evidence and cannot silently "pass"
because of a missing file.  :func:`evaluate_split_consistency` returns one of

* ``PASS``    — all layers agree, the owner has confirmed the definition, and no evidence
                is missing;
* ``FAIL``    — a concrete conflict between protocol and execution (or between two
                protocols in the same result set) was found;
* ``BLOCKED`` — no conflict was *proven*, but evidence is missing or the owner has not
                confirmed the split definition.

FAIL always takes precedence over BLOCKED: a detected conflict may never be softened into
"pending evidence".  The caller (``scripts/verify_prereg07_g89.py``) supplies the real
evidence; this module never re-runs an experiment and never reads the Test split.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

TOL = 1e-6

SPLIT_FIELDS_REQUIRED_BY_PROTOCOL = ("split_id", "fit_rows", "calibration_rows", "test_rows")

#: accepted key spellings for the required run fields (record schemas differ)
SPLIT_FIELD_ALIASES = {
    "split_id": ("split_id", "split_definition", "split_name"),
    "fit_rows": ("fit_rows",),
    "calibration_rows": ("calibration_rows", "calib_rows"),
    "test_rows": ("test_rows",),
}


class SplitConsistencyError(ValueError):
    """Raised for malformed evidence (never used to turn a FAIL into a PASS)."""


@dataclass(frozen=True)
class SplitDefinition:
    """The split a protocol actually declares."""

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
            raise SplitConsistencyError(
                f"split fractions must sum to 1, got {total!r} for {self.name!r}")
        if min(self.fit_fraction, self.calibration_fraction,
               self.development_fraction) < 0:
            raise SplitConsistencyError("split fractions must be non-negative")

    @property
    def has_development_split(self) -> bool:
        return self.development_fraction > TOL

    def expected_rows(self, n_train_effective: int) -> Dict[str, int]:
        """Exact row counts the protocol prescribes for one dataset."""
        n = int(n_train_effective)
        fit = int(round(n * self.fit_fraction))
        dev = int(round(n * self.development_fraction))
        calib = n - fit - dev
        return {"fit_rows": fit, "val_rows": dev, "calib_rows": calib}


@dataclass
class Check:
    id: str
    name: str
    status: str  # PASS / FAIL / BLOCKED
    detail: Any = None
    severity: str = "blocking"

    def as_dict(self) -> Dict[str, Any]:
        return {"id": self.id, "name": self.name, "status": self.status,
                "severity": self.severity, "detail": self.detail}


def _num(value) -> Optional[float]:
    try:
        if value is None or value == "":
            return None
        out = float(value)
    except (TypeError, ValueError):
        return None
    return None if not math.isfinite(out) else out


# --------------------------------------------------------------------------- checks
def check_protocol_definition(protocol: SplitDefinition) -> Check:
    problems = []
    if not protocol.name:
        problems.append("protocol split name is empty")
    if not protocol.source:
        problems.append("protocol split source is empty")
    return Check("C1", "protocol declares one explicit split definition",
                 "PASS" if not problems else "FAIL",
                 {"name": protocol.name, "source": protocol.source,
                  "fit_fraction": protocol.fit_fraction,
                  "calibration_fraction": protocol.calibration_fraction,
                  "development_fraction": protocol.development_fraction,
                  "test_definition": protocol.test_definition,
                  "problems": problems})


def check_code_defaults(protocol: SplitDefinition, code: Dict[str, Any]) -> Check:
    fit = _num(code.get("fit_frac"))
    val = _num(code.get("val_frac"))
    if fit is None or val is None:
        return Check("C2", "implementation split defaults match the protocol", "BLOCKED",
                     {"reason": "implementation split defaults not provided"})
    ok = abs(fit - protocol.fit_fraction) <= TOL and abs(val - protocol.development_fraction) <= TOL
    problems = []
    if abs(fit - protocol.fit_fraction) > TOL:
        problems.append(f"implementation fit_frac={fit} but protocol declares "
                        f"{protocol.fit_fraction}")
    if abs(val - protocol.development_fraction) > TOL:
        problems.append(f"implementation val_frac={val} but protocol declares a "
                        f"development fraction of {protocol.development_fraction}")
    if code.get("call_sites_without_split_config"):
        problems.append(f"{code['call_sites_without_split_config']} prepare_dataset call "
                        f"site(s) do not pass any split configuration")
    return Check("C2", "implementation split defaults match the protocol",
                 "PASS" if ok else "FAIL",
                 {"protocol": {"fit_frac": protocol.fit_fraction,
                               "development_frac": protocol.development_fraction},
                  "code": {"fit_frac": fit, "val_frac": val},
                  "call_sites_without_split_config": code.get(
                      "call_sites_without_split_config"),
                  "problems": problems,
                  "source_sha256": code.get("source_sha256")})


def check_canonical_manifest(protocol: SplitDefinition, datasets: Dict[str, Any]) -> Check:
    """The preregistered fingerprint manifest must carry the protocol's exact boundaries."""
    problems = []
    checked = 0
    for ds, rec in datasets.items():
        declared = (rec or {}).get("declared") or {}
        n_eff = _num((rec or {}).get("n_train_effective"))
        if not declared or n_eff is None:
            problems.append(f"{ds}: declared manifest boundaries or n_train_effective missing")
            continue
        checked += 1
        expected = protocol.expected_rows(int(n_eff))
        for proto_key, declared_key in (("fit_rows", "fit_rows"),
                                        ("val_rows", "development_rows"),
                                        ("calib_rows", "calibration_rows")):
            value = declared.get(declared_key)
            if value is None and declared_key == "development_rows":
                # a protocol without a development split legitimately records none
                value = 0
            if value is None:
                problems.append(f"{ds}: manifest {declared_key} missing")
                continue
            if int(value) != expected[proto_key]:
                problems.append(
                    f"{ds}: manifest {declared_key}={value} but protocol "
                    f"{proto_key}={expected[proto_key]}")
    if not datasets:
        return Check("C3", "preregistered fingerprint manifest matches protocol", "BLOCKED",
                     {"reason": "no dataset evidence provided"})
    return Check("C3", "preregistered fingerprint manifest matches protocol",
                 "PASS" if not problems else "FAIL",
                 {"datasets_checked": checked, "problems": problems})


def check_executed_split(protocol: SplitDefinition, datasets: Dict[str, Any]) -> Check:
    """The processed cache and the run record of every dataset must execute the protocol split."""
    problems = []
    checked = 0
    for ds, rec in datasets.items():
        rec = rec or {}
        cache = rec.get("cache") or {}
        run = rec.get("run") or {}
        declared = rec.get("declared") or {}
        n_eff = _num(rec.get("n_train_effective"))
        if not cache or n_eff is None:
            problems.append(f"{ds}: cache split metadata missing")
            continue
        checked += 1
        expected = protocol.expected_rows(int(n_eff))
        for key in ("fit_rows", "val_rows", "calib_rows"):
            if _num(cache.get(key)) is None:
                problems.append(f"{ds}: cache {key} missing")
            elif int(cache[key]) != expected[key]:
                problems.append(f"{ds}: executed cache {key}={cache[key]} but protocol expects "
                                f"{expected[key]} ({protocol.name})")
        if declared:
            for key in ("fit_rows", "calibration_rows"):
                if declared.get(key) is not None and int(declared[key]) != int(expected[
                        "fit_rows" if key == "fit_rows" else "calib_rows"]):
                    problems.append(f"{ds}: manifest {key}={declared[key]} inconsistent with the "
                                    f"protocol-derived {expected}")
        if run and run.get("present", True):
            run_fit = _num(run.get("fit_rows"))
            if run_fit is not None and int(run_fit) != expected["fit_rows"]:
                problems.append(f"{ds}: run record fit_rows={run.get('fit_rows')} but protocol "
                                f"expects {expected['fit_rows']}")
    if not datasets:
        return Check("C4", "executed split (cache + run records) matches protocol", "BLOCKED",
                     {"reason": "no dataset evidence provided"})
    return Check("C4", "executed split (cache + run records) matches protocol",
                 "PASS" if not problems else "FAIL",
                 {"datasets_checked": checked, "problems": problems})


def check_run_record_fields(datasets: Dict[str, Any]) -> Check:
    """Every run record must carry the split provenance fields the protocol requires."""
    if not datasets:
        return Check("C5", "run records carry split_id / fit_rows / calibration_rows / test_rows",
                     "BLOCKED", {"reason": "no dataset evidence provided"})
    problems = []
    for ds, rec in datasets.items():
        run = (rec or {}).get("run") or {}
        if not run or run.get("present") is False:
            problems.append(f"{ds}: run record missing")
            continue
        missing = [f for f in SPLIT_FIELDS_REQUIRED_BY_PROTOCOL
                   if not any(run.get(alias) not in (None, "")
                              for alias in SPLIT_FIELD_ALIASES[f])]
        if missing:
            problems.append(f"{ds}: run record missing {missing}")
    return Check("C5", "run records carry split_id / fit_rows / calibration_rows / test_rows",
                 "PASS" if not problems else "BLOCKED",
                 {"required_fields": list(SPLIT_FIELDS_REQUIRED_BY_PROTOCOL),
                  "problems": problems})


def check_single_split_id(protocol: SplitDefinition, datasets: Dict[str, Any]) -> Check:
    """All formal runs in one result set must name the same protocol split."""
    ids = {}
    for ds, rec in datasets.items():
        run = (rec or {}).get("run") or {}
        if run and run.get("split_id") not in (None, ""):
            ids[ds] = run.get("split_id")
    if not ids:
        return Check("C6", "single protocol split_id across all runs", "BLOCKED",
                     {"reason": "no run carries a split_id"})
    distinct = sorted(set(ids.values()))
    ok = distinct == [protocol.name]
    return Check("C6", "single protocol split_id across all runs", "PASS" if ok else "FAIL",
                 {"protocol_split_id": protocol.name, "observed": ids, "distinct": distinct})


def check_run_protocol_hash(protocol_hash: str, datasets: Dict[str, Any]) -> Check:
    hashes = {}
    for ds, rec in datasets.items():
        run = (rec or {}).get("run") or {}
        if run and run.get("protocol_hash"):
            hashes[ds] = run.get("protocol_hash")
    if not hashes:
        return Check("C7", "run protocol_hash matches the frozen protocol", "BLOCKED",
                     {"reason": "no run carries a protocol_hash"})
    bad = {ds: h for ds, h in hashes.items() if h != protocol_hash}
    return Check("C7", "run protocol_hash matches the frozen protocol",
                 "PASS" if not bad else "FAIL",
                 {"protocol_hash": protocol_hash, "mismatched": bad})


def check_h1_split(datasets: Dict[str, Any]) -> Check:
    """H1 must run on the protocol's Fit block, not on a different fraction."""
    problems = []
    checked = 0
    for ds, rec in datasets.items():
        h1 = (rec or {}).get("h1") or {}
        n_eff = _num((rec or {}).get("n_train_effective"))
        expected = _num((rec or {}).get("expected_fit_rows"))
        if not h1 or n_eff is None:
            continue
        checked += 1
        if expected is None:
            problems.append(f"{ds}: expected_fit_rows missing")
        elif _num(h1.get("n_fit")) != expected:
            problems.append(f"{ds}: H1 n_fit={h1.get('n_fit')} but protocol Fit={expected}")
    if checked == 0:
        return Check("C8", "H1 runs on the protocol Fit block", "BLOCKED",
                     {"reason": "no H1 evidence provided"})
    return Check("C8", "H1 runs on the protocol Fit block",
                 "PASS" if not problems else "FAIL",
                 {"datasets_checked": checked, "problems": problems})


def check_cache_key_provenance(protocol: SplitDefinition, code: Dict[str, Any],
                               cache_key_samples: Optional[Sequence[Dict[str, Any]]] = None) -> Check:
    """A cache key must encode the split, so two splits can never share cached arrays."""
    fields = [str(f) for f in (code.get("cache_key_fields") or [])]
    problems = []
    notes = []
    if not fields:
        problems.append("cache-key field list not provided")
    else:
        has_fit = any(f in ("fit_frac", "fit_fraction") for f in fields)
        has_dev = any(f in ("val_frac", "val_fraction", "development_fraction") for f in fields)
        has_split = any(f in ("split_id", "split_definition", "split_name") for f in fields)
        if not has_fit:
            problems.append("cache key does not include the fit fraction")
        if not has_dev:
            problems.append("cache key does not include the development/Val fraction")
        if not has_split:
            notes.append("cache key does not carry a split identifier; the split is still "
                         "uniquely determined by fit/development fractions + raw hashes + "
                         "warm-up trim, but a split_id would make the provenance explicit")
    samples = list(cache_key_samples or [])
    if samples:
        by_key = {}
        for s in samples:
            sig = s.get("split_signature")
            key = s.get("cache_key")
            by_key.setdefault(key, set()).add(sig)
        collisions = {k: sorted(v) for k, v in by_key.items() if len(v) > 1}
        if collisions:
            problems.append(f"different split signatures share a cache key: {collisions}")
    return Check("C9", "cache key separates different splits and records the split",
                 "PASS" if not problems else "FAIL",
                 {"cache_key_fields": fields, "samples": samples, "problems": problems,
                  "notes": notes})


def check_history_boundary(protocol: SplitDefinition, history: Optional[Dict[str, Any]]) -> Check:
    """Historical baseline results must belong to a clearly separated protocol."""
    history = history or {}
    problems = []
    entries = history.get("entries")
    if not entries:
        return Check("C10", "historical baseline protocol boundary is explicit", "BLOCKED",
                     {"reason": "no historical protocol evidence provided"})
    for entry in entries:
        name = entry.get("protocol")
        if not name:
            problems.append("history entry without a protocol name")
            continue
        mixed = bool(entry.get("mixed_into_current_results"))
        if name != protocol.name and mixed:
            problems.append(f"historical protocol {name!r} is mixed into the current result set")
        if name == protocol.name and entry.get("datasets") is None:
            problems.append(f"history entry {name!r} does not record its datasets")
    mixing_policy = history.get("mixing_policy")
    if entries and not mixing_policy:
        problems.append("no explicit mixing policy for the two data protocols")
    return Check("C10", "historical baseline protocol boundary is explicit",
                 "PASS" if not problems else "FAIL",
                 {"entries": entries, "mixing_policy": mixing_policy, "problems": problems})


# --------------------------------------------------------------------------- evaluation
def evaluate_split_consistency(
    protocol: SplitDefinition,
    protocol_hash: str,
    code: Dict[str, Any],
    datasets: Dict[str, Any],
    history: Optional[Dict[str, Any]] = None,
    cache_key_samples: Optional[Sequence[Dict[str, Any]]] = None,
    owner_decision: Optional[str] = "PENDING",
) -> Dict[str, Any]:
    """Run all G89 checks and return a machine-readable verdict.

    ``datasets`` entries use the shape::

        {
          "n_train_effective": int,
          "expected_fit_rows": int,          # protocol Fit rows (H1 evidence)
          "declared": {"fit_rows": int|null, "development_rows": int|null,
                       "calibration_rows": int|null},
          "cache": {"fit_rows": int, "val_rows": int, "calib_rows": int},
          "run": {"present": bool, "split_id": str, "fit_rows": int, "val_rows": int,
                  "calib_rows": int, "test_rows": int, "protocol_hash": str},
          "h1": {"n_fit": int},
        }
    """
    checks: List[Check] = [
        check_protocol_definition(protocol),
        check_code_defaults(protocol, code),
        check_canonical_manifest(protocol, datasets),
        check_executed_split(protocol, datasets),
        check_run_record_fields(datasets),
        check_single_split_id(protocol, datasets),
        check_run_protocol_hash(protocol_hash, datasets),
        check_h1_split(datasets),
        check_cache_key_provenance(protocol, code, cache_key_samples),
        check_history_boundary(protocol, history),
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
        if c.status != "PASS":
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
            "owner-confirmed split definition == protocol YAML == implementation defaults == "
            "processed caches == run records == H1 Fit rows; cache keys separate splits; the "
            "historical baseline protocol boundary is explicit; run protocol_hash matches"),
        "fail_condition": (
            "any concrete protocol/implementation/run conflict, a split_id mismatch, or two "
            "data protocols mixed into one result set"),
        "blocked_condition": (
            "missing evidence, or the owner has not confirmed the formal split definition"),
    }


def split_id_from_definition(definition: SplitDefinition) -> str:
    """Stable identifier used for run records and cache metadata."""
    parts = [definition.name,
             f"fit{definition.fit_fraction:g}",
             f"dev{definition.development_fraction:g}",
             f"cal{definition.calibration_fraction:g}"]
    return "_".join(parts)


def split_signature(definition: SplitDefinition) -> str:
    return (f"{definition.fit_fraction:g}/"
            f"{definition.development_fraction:g}/"
            f"{definition.calibration_fraction:g}")
