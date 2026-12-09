"""Validate the Paper 1 preregistration protocol and (optionally) seal its hash.

Checks
------
* every required field exists and is non-empty;
* cross-field consistency (primary FPR inside the target grid, dataset list, split arithmetic
  against the data fingerprints, span grid, seeds, reporting flags, protocol tiers, governance);
* `protocol_hash` equals the canonical hash of the masked document and the sidecar seal matches.

Usage
-----
    python scripts/validate_protocol.py            # verify only
    python scripts/validate_protocol.py --seal     # compute + write sidecar and YAML hash field

Writes `results/preregistration/protocol_validation.json`. Never touches the audited project.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.common.paths import RESULTS, ensure_dir  # noqa: E402
from src.protocol import (  # noqa: E402
    DEFAULT_PROTOCOL_PATH, ExperimentNotAuthorised, assert_experiment_authorised,
    compute_protocol_hash, get, load_yaml, missing_fields, seal_path,
)

OUT = RESULTS / "preregistration" / "protocol_validation.json"
FINGERPRINTS = RESULTS / "preregistration" / "data_fingerprints.json"
LOADER = Path(r"D:/第三篇论文/src/datasets/loader.py")


def check(name: str, ok: bool, detail) -> dict:
    return {"check": name, "ok": bool(ok), "detail": detail}


def run_checks(doc: dict) -> list:
    checks = []
    missing = missing_fields(doc)
    checks.append(check("required fields present", not missing, missing))

    fprs = [float(x) for x in get(doc, "evaluation.target_fprs", [])]
    primary = float(get(doc, "evaluation.primary_fpr", -1))
    checks.append(check("primary FPR is inside the target grid", primary in fprs,
                        {"primary": primary, "targets": fprs}))
    checks.append(check("target FPRs ascending and in (0,1)",
                        fprs == sorted(fprs) and all(0 < f < 1 for f in fprs), fprs))

    ds = [d["name"] for d in get(doc, "data.datasets", [])]
    checks.append(check("five datasets declared", len(ds) == 5 and len(set(ds)) == 5, ds))
    fp = {}
    if FINGERPRINTS.is_file():
        fp = json.loads(FINGERPRINTS.read_text(encoding="utf-8"))
        fp_ds = sorted((fp.get("datasets") or {}).keys())
        checks.append(check("declared datasets match the fingerprint manifest",
                            sorted(ds) == fp_ds, {"declared": sorted(ds), "fingerprints": fp_ds}))
    else:
        checks.append(check("fingerprint manifest exists", False, str(FINGERPRINTS)))

    # split arithmetic against the recorded boundaries and the loader formula
    split_problems = []
    for name in ds:
        rec = (fp.get("datasets") or {}).get(name) or {}
        split = rec.get("split") or {}
        if not split:
            split_problems.append(f"{name}: no split recorded")
            continue
        t = split.get("official_train_rows")
        fit, cal = split.get("fit", {}), split.get("calibration", {})
        if t is None:
            split_problems.append(f"{name}: missing official_train_rows")
            continue
        if fit.get("rows") != int(round(t * 0.9)):
            split_problems.append(f"{name}: fit rows {fit.get('rows')} != round(0.9*{t})")
        if cal.get("start") != fit.get("stop"):
            split_problems.append(f"{name}: fit/calibration not contiguous")
        if (fit.get("rows") or 0) + (cal.get("rows") or 0) != t:
            split_problems.append(f"{name}: fit+calibration != official train rows")
        frac = split.get("calibration_fraction")
        if frac is None or abs(frac - 0.1) > 5e-4:
            split_problems.append(f"{name}: calibration fraction {frac} not ~0.10")
    checks.append(check("split arithmetic matches the 90/10 rule for all datasets",
                        not split_problems, split_problems))

    # the executing loader must still use 0.9 (otherwise the declared split is not what runs)
    loader_ok = False
    loader_detail = "loader source not found"
    if LOADER.is_file():
        txt = LOADER.read_text(encoding="utf-8")
        ratios = {m.group(1): float(m.group(2))
                  for m in re.finditer(r'"(\w+)": dict\(fit_ratio=([\d.]+)\)', txt)}
        loader_ok = bool(ratios) and all(abs(v - 0.9) < 1e-12 for v in ratios.values())
        loader_detail = ratios
    checks.append(check("executing loader uses fit_ratio=0.9 for all datasets",
                        loader_ok, loader_detail))

    spans = [int(x) for x in get(doc, "data.window_definition.relationship_spans_steps", [])]
    checks.append(check("relationship span grid ascending positive",
                        spans == sorted(spans) and all(s > 0 for s in spans), spans))

    reps = int(get(doc, "research.statistics.bootstrap_reps", 0))
    checks.append(check("bootstrap replications >= 1000", reps >= 1000, reps))

    seeds = get(doc, "reproducibility.random_seeds", {})
    neural = [int(x) for x in seeds.get("neural", [])]
    det = [int(x) for x in seeds.get("deterministic", [])]
    checks.append(check("at least 5 neural seeds and deterministic seed 42",
                        len(neural) >= 5 and 42 in det, seeds))

    reporting = get(doc, "reporting", {}) or {}
    required_reporting = ["time_block_fpr", "calibration_ess", "effective_tail_points",
                          "threshold_bootstrap_ci", "threshold_gap_over_se", "score_q99_ratio",
                          "identifiability_flag", "realised_test_fpr"]
    off = [k for k in required_reporting if reporting.get(k) is not True]
    checks.append(check("all mandatory reporting fields enabled", not off, off))

    tiers = get(doc, "evaluation.protocol_tiers", {}) or {}
    tier_ok = (tiers.get("P-CAL", {}).get("role") == "primary"
               and tiers.get("P-BUDGET", {}).get("primary_allowed") is False)
    checks.append(check("P-CAL primary and P-BUDGET never primary", tier_ok, tiers))

    gov = get(doc, "governance.experiment_authorisation")
    checks.append(check("formal experiments not authorised in this phase",
                        str(gov).upper() == "NOT_GRANTED", gov))
    guard_ok = False
    try:
        assert_experiment_authorised(doc)
    except ExperimentNotAuthorised:
        guard_ok = True
    checks.append(check("governance guard refuses formal experiment calls", guard_ok, ""))
    return checks


def seal(doc: dict, path: Path) -> dict:
    """Write the sidecar seal and update the YAML's protocol_hash field in place."""
    computed = compute_protocol_hash(doc)
    sidecar = seal_path(path)
    sidecar.write_text(computed + "\n", encoding="utf-8")
    text = path.read_text(encoding="utf-8")
    text = re.sub(r'(?m)^(\s*protocol_hash:\s*)"[^"]*"', rf'\1"{computed}"', text)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
    resealed = load_yaml(path)
    stable = compute_protocol_hash(resealed) == computed
    return {"protocol_hash": computed, "sidecar": str(sidecar), "hash_stable_after_write": stable}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--protocol", default=str(DEFAULT_PROTOCOL_PATH))
    ap.add_argument("--seal", action="store_true")
    args = ap.parse_args()
    ensure_dir(OUT.parent)
    path = Path(args.protocol)
    doc = load_yaml(path)
    checks = run_checks(doc)
    computed = compute_protocol_hash(doc)
    declared = get(doc, "protocol.protocol_hash")
    sidecar = seal_path(path)
    sealing = None
    if args.seal:
        sealing = seal(doc, path)
        declared = sealing["protocol_hash"]
        checks.append(check("sealed hash stable after writing the YAML",
                            sealing["hash_stable_after_write"], sealing))
        sidecar_ok = sidecar.is_file() and sidecar.read_text(encoding="utf-8").strip() == computed
    else:
        sidecar_ok = sidecar.is_file() and sidecar.read_text(encoding="utf-8").strip() == computed
    checks.append(check("declared protocol_hash matches computed hash",
                        declared == computed, {"declared": declared, "computed": computed}))
    checks.append(check("sidecar seal matches computed hash", sidecar_ok, str(sidecar)))
    payload = {
        "protocol_file": str(path),
        "protocol_version": get(doc, "protocol.protocol_version"),
        "protocol_hash": computed,
        "sealed": sealing,
        "checks": checks,
        "n_checks": len(checks),
        "n_failed": sum(1 for c in checks if not c["ok"]),
        "all_pass": all(c["ok"] for c in checks),
    }
    OUT.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({"protocol_version": payload["protocol_version"],
                      "protocol_hash": computed,
                      "n_checks": payload["n_checks"],
                      "n_failed": payload["n_failed"],
                      "all_pass": payload["all_pass"]}, ensure_ascii=False))
    for c in checks:
        if not c["ok"]:
            print("FAILED:", c["check"], c["detail"])
    return 0 if payload["all_pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
