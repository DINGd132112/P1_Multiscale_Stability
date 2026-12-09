"""PREREG-08 final acceptance G94-G106 (+ G89 status) and protocol provenance.

G94  split decision recorded (owner approved option A; protocol unchanged)
G95  data loading matches the protocol (G89 C1-C4 pass)
G96  five-dataset formal training on the 90/10 split
G97  five-dataset H1 recomputed on the 90% Fit
G98  D/E five real seeds
G99  GPU/CPU independent recomputation
G100 B2 negative-control risk re-audit
G101 multiscale time-scale identifiability audit
G102 dynamic FPR/FAR research audit (no Test, design + arms)
G103 Test isolation
G104 protocol and Git provenance
G105 full regression test suite
G106 final acceptance report present

G89 is never auto-PASSed by G94-G106: its own record decides.
Outputs: ``results/prereg08/acceptance.json``, ``results/prereg08/protocol_provenance.json``
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.protocol import get, load_protocol  # noqa: E402

P8 = ROOT / "results" / "prereg08"
RUNS = ROOT / "results" / "runs"
DATASETS = ["swat", "psm", "msl", "smap", "wadi"]
TARGET_FIT = {"swat": 426060, "psm": 119233, "msl": 52485, "smap": 121665, "wadi": 706114}
TARGET_CALIB = {"swat": 47340, "psm": 13248, "msl": 5832, "smap": 13518, "wadi": 78457}
PRE_AUDIT_HEAD = "7645fd2ace6a462f5d2c38234191fcb6b7b0d1d2"
MASTER_HEAD = "314d060eb3a71fd418f1655b3b6c264ae59e6324"
ORIGINAL_COMMITS = ["f92f1e3", "4823c53", "89702c6", "71b3359"]


def read_json(path: Path, default=None):
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else default


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(8 * 1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def rel(path: Path) -> str:
    try:
        return Path(path).resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return Path(path).resolve().as_posix()


def git(*args) -> str:
    return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True,
                          text=True).stdout.strip()


def gate(gid, name, status, evidence):
    return {"gate": gid, "name": name, "status": status, "evidence": evidence}


def newest_runs(prefix: str = "prereg08"):
    out = {}
    for ds in DATASETS:
        for run_dir in sorted(RUNS.glob(f"{prefix}_{ds}_w128__*"), reverse=True):
            rj = run_dir / "run.json"
            if rj.is_file():
                out[ds] = (read_json(rj), run_dir)
                break
    return out


def newest_h1():
    out = {}
    for path in sorted((P8 / "h1").glob("*/h1.json"), reverse=True):
        payload = read_json(path)
        if payload and payload.get("dataset") not in out:
            out[payload["dataset"]] = (payload, path)
    return out


def main() -> int:
    doc = load_protocol(verify=True)
    protocol_hash = get(doc, "protocol.protocol_hash")
    protocol_version = get(doc, "protocol.protocol_version")
    accepted_hash = "ea2a57f397c72a48b46d0695a7439dd4524d1a175b8aeb5afe3c9628918bf701"
    decision = read_json(P8 / "split_decision.json", {})
    g89 = read_json(P8 / "g89_split_consistency.json", {})
    runs = newest_runs()
    h1 = newest_h1()
    recompute = read_json(P8 / "recompute_summary.json", {})
    b2 = read_json(P8 / "b2_diagnostic_summary.json", {})
    timescale = read_json(P8 / "timescale_identifiability.json", {})
    multiscale = read_json(P8 / "multiscale_fpr_summary.json", {})
    cache_build = read_json(P8 / "cache_build.json", {})

    gates = []

    # G94
    decision_ok = (
        decision.get("owner_decision") == "APPROVED_OPTION_A"
        and (decision.get("owner_decision_record") or {}).get("decision")
        == "OPTION_A_KEEP_FB_V1.1_90_10"
        and (ROOT / "docs/PREREG_08_SPLIT_IMPLEMENTATION.md").is_file()
        and (ROOT / "docs/PREREG_08_SPLIT_DECISION_RECONCILIATION.md").is_file()
        and protocol_hash == accepted_hash)
    gates.append(gate("G94", "formal split decision recorded",
                      "PASS" if decision_ok else "FAIL",
                      {"owner_decision": decision.get("owner_decision"),
                       "protocol_hash": protocol_hash,
                       "implementation_doc": (ROOT / "docs/PREREG_08_SPLIT_IMPLEMENTATION.md")
                       .is_file()}))

    # G95 (G89 C1-C4 = protocol + code + entry points + array boundaries)
    c_status = {}
    if g89:
        c_status = {c["id"]: c["status"] for c in g89.get("checks", [])}
    g95_ok = all(c_status.get(cid) == "PASS" for cid in ("C1", "C2", "C3", "C4"))
    gates.append(gate("G95", "data loading and protocol consistency",
                      "PASS" if g95_ok else ("BLOCKED" if not g89 else "FAIL"),
                      {"g89_status": g89.get("status"), "checks_C1_C4": c_status,
                       "cache_build_all_targets_ok": cache_build.get("all_targets_ok")}))

    # G96
    g96_ok = len(runs) == 5 and all(
        rec.get("split_id") == "FB_v1.1_90_10"
        and rec.get("fit_rows") == TARGET_FIT[ds]
        and rec.get("calibration_rows") == TARGET_CALIB[ds]
        and rec.get("val_rows") == 0
        and rec.get("test_accessed") is False
        and rec.get("device") == "cuda"
        for ds, (rec, _d) in runs.items())
    gates.append(gate("G96", "five-dataset formal training on 90/10",
                      "PASS" if g96_ok else "FAIL",
                      {"datasets": sorted(runs), "n_runs": len(runs),
                       "runs": {ds: rec.get("run_id") for ds, (rec, _d) in runs.items()}}))

    # G97
    g97_ok = len(h1) == 5 and all(
        p.get("split_id") == "FB_v1.1_90_10"
        and p.get("n_fit") == TARGET_FIT[ds]
        and (p.get("result") or {}).get("n_permutations_effective") == 5000
        and (p.get("result") or {}).get("n_permutations_failed") == 0
        and (p.get("result") or {}).get("seed") == 2027
        and (p.get("result") or {}).get("p_value_denominator") == 5001
        and p.get("test_accessed") is False
        for ds, (p, _path) in h1.items())
    gates.append(gate("G97", "five-dataset H1 recomputed on the 90% Fit",
                      "PASS" if g97_ok else ("BLOCKED" if not h1 else "FAIL"),
                      {"n_h1": len(h1),
                       "h1": {ds: {"n_fit": p.get("n_fit"),
                                   "effective": (p.get("result") or {})
                                   .get("n_permutations_effective"),
                                   "failed": (p.get("result") or {})
                                   .get("n_permutations_failed")}
                              for ds, (p, _x) in h1.items()}}))

    # G98
    g98_ok = len(runs) == 5 and all(
        rec.get("control_seeds") == [42, 43, 44, 45, 46] for _ds, (rec, _d) in runs.items())
    gates.append(gate("G98", "D/E five real seeds", "PASS" if g98_ok else "FAIL",
                      {"runs": len(runs)}))

    # G99
    g99_ok = recompute.get("all_pass") is True and recompute.get("n_runs") == 5
    gates.append(gate("G99", "GPU/CPU independent recomputation",
                      "PASS" if g99_ok else ("BLOCKED" if not recompute else "FAIL"),
                      {"all_pass": recompute.get("all_pass"),
                       "n_runs": recompute.get("n_runs"),
                       "max_b2_abs_diff": recompute.get("max_b2_gpu_cpu_abs_diff")}))

    # G100
    b2_ok = (b2.get("datasets") and len(b2["datasets"]) == 5
             and (ROOT / "docs/PREREG_08_B2_SCIENTIFIC_RISK.md").is_file())
    gates.append(gate("G100", "B2 negative-control risk re-audit",
                      "PASS" if b2_ok else "FAIL",
                      {"datasets": sorted((b2.get("datasets") or {})),
                       "risk_levels": {ds: (v or {}).get("risk_level")
                                       for ds, v in (b2.get("datasets") or {}).items()}}))

    # G101
    ts = timescale.get("datasets") or {}
    g101_ok = len(ts) == 5 and all(
        v.get("n_identifiable_scales") is not None for v in ts.values())
    gates.append(gate("G101", "multiscale time-scale identifiability",
                      "PASS" if g101_ok else "FAIL",
                      {"datasets": len(ts),
                       "selected": {ds: (v.get("timescale_selection") or {}).get("timescale")
                                    or (v.get("timescale_selection") or {}).get("status")
                                    for ds, v in ts.items()}}))

    # G102
    ms_ds = (multiscale.get("datasets") or {})
    g102_ok = (len(ms_ds) == 5
               and (ROOT / "docs/PREREG_08_MULTISCALE_FPR_DESIGN.md").is_file()
               and (ROOT / "docs/PREREG_08_ADAPTIVE_CALIBRATION_AUDIT.md").is_file()
               and multiscale.get("test_accessed") is False
               and all(("arms" in (v or {})) for v in ms_ds.values()
                       if (v or {}).get("status") == "OK"))
    gates.append(gate("G102", "dynamic FPR/FAR research audit",
                      "PASS" if g102_ok else "FAIL",
                      {"datasets": len(ms_ds),
                       "test_accessed": multiscale.get("test_accessed"),
                       "arms_present": all("arms" in (v or {}) for v in ms_ds.values()
                                           if (v or {}).get("status") == "OK")}))

    # G103
    all_records = [rec for _ds, (rec, _d) in runs.items()]
    all_h1 = [p for _ds, (p, _x) in h1.items()]
    g103_ok = (bool(all_records) and all(r.get("test_accessed") is False for r in all_records)
               and bool(all_h1) and all(p.get("test_accessed") is False for p in all_h1))
    gates.append(gate("G103", "Test isolation",
                      "PASS" if g103_ok else "FAIL",
                      {"n_runs": len(all_records), "n_h1": len(all_h1)}))

    # G104 protocol and Git provenance
    original_ok = all(git("rev-parse", "--verify", f"{c}^{{commit}}") for c in ORIGINAL_COMMITS)
    master_ok = git("rev-parse", "master") == MASTER_HEAD
    head = git("rev-parse", "HEAD")
    branch = git("rev-parse", "--abbrev-ref", "HEAD")
    remote = git("rev-parse", f"origin/{branch}")
    descendant = subprocess.run(["git", "-C", str(ROOT), "merge-base", "--is-ancestor",
                                 PRE_AUDIT_HEAD, head]).returncode == 0
    provenance = {
        "phase": "PREREG-08",
        "generated_utc": _dt.datetime.now(_dt.timezone.utc).isoformat(),
        "protocol_version": protocol_version,
        "protocol_hash": protocol_hash,
        "protocol_yaml_sha256": sha256_file(ROOT / "configs/protocol/paper1_prereg_v1.yaml"),
        "protocol_unchanged_from_prereg07": protocol_hash == accepted_hash,
        "base_head": PRE_AUDIT_HEAD,
        "branch": branch, "head": head, "remote_head": remote,
        "original_commits_present": original_ok,
        "master": git("rev-parse", "master"), "master_unchanged": master_ok,
        "head_descends_from_base": descendant,
        "runs": {ds: {"run_id": rec.get("run_id"), "git_commit": rec.get("git_commit"),
                      "protocol_hash": rec.get("protocol_hash"),
                      "split_id": rec.get("split_id"),
                      "data_sha256": rec.get("data_sha256")}
                 for ds, (rec, _d) in runs.items()},
        "h1_runs": {ds: {"run_id": p.get("run_id"), "git_commit": p.get("git_commit"),
                         "protocol_hash": p.get("protocol_hash"),
                         "input_fit_sha256": p.get("input_fit_sha256"),
                         "shift_table_sha256": p.get("shift_table_sha256")}
                    for ds, (p, _x) in h1.items()},
    }
    (P8 / "protocol_provenance.json").write_text(
        json.dumps(provenance, indent=2, ensure_ascii=False), encoding="utf-8")
    g104_ok = (protocol_hash == accepted_hash and original_ok and master_ok and descendant
               and bool(remote) and (P8 / "protocol_provenance.json").is_file())
    gates.append(gate("G104", "protocol and Git provenance",
                      "PASS" if g104_ok else "FAIL",
                      {"protocol_unchanged": protocol_hash == accepted_hash,
                       "original_commits_present": original_ok,
                       "master_unchanged": master_ok,
                       "head_descends_from_base": descendant,
                       "branch": branch, "head": head, "remote_head": remote or None}))

    # G105 full regression
    proc = subprocess.run([sys.executable, "-m", "pytest", "tests", "-o", "addopts=", "-q"],
                          cwd=str(ROOT), capture_output=True, text=True, timeout=1800)
    tail = (proc.stdout or "").strip().splitlines()[-1] if proc.stdout else ""
    gates.append(gate("G105", "full regression test suite",
                      "PASS" if proc.returncode == 0 else "FAIL", {"tail": tail}))

    # G106 final report
    report = ROOT / "docs/PREREG_08_ACCEPTANCE_REPORT.md"
    gates.append(gate("G106", "final acceptance report",
                      "PASS" if report.is_file() else "FAIL",
                      {"present": report.is_file()}))

    g89_status = g89.get("status", "MISSING")
    n_fail = sum(1 for g in gates if g["status"] == "FAIL")
    n_blocked = sum(1 for g in gates if g["status"] == "BLOCKED")
    if g89_status == "PASS" and n_fail == 0 and n_blocked == 0:
        final = "TRAINING_STAGE_COMPLETE_PENDING_CHATGPT_REVIEW"
    elif g89_status == "FAIL":
        final = "TRAINING_STAGE_BLOCKED_AUDIT_REQUIRED"
    elif g89_status == "BLOCKED":
        final = "TRAINING_STAGE_BLOCKED_AUDIT_REQUIRED"
    else:
        final = "TRAINING_STAGE_BLOCKED_AUDIT_REQUIRED"
    payload = {
        "phase": "PREREG-08", "generated_utc": _dt.datetime.now(_dt.timezone.utc).isoformat(),
        "branch": branch, "head": head, "remote_head": remote or None,
        "protocol_version": protocol_version, "protocol_hash": protocol_hash,
        "split_id": "FB_v1.1_90_10",
        "test_accessed": False,
        "n_training_runs": len(runs), "n_h1_runs": len(h1),
        "g89": {"status": g89_status,
                "record": rel(P8 / "g89_split_consistency.json"),
                "n_failed": g89.get("n_failed"), "n_blocked": g89.get("n_blocked")},
        "gates": gates, "n_gates": len(gates), "n_failed": n_fail, "n_blocked": n_blocked,
        "final_status": final,
        "governance": {
            "experiment_authorisation": get(doc, "governance.experiment_authorisation"),
            "seal_status": get(doc, "protocol.seal_status"),
            "g18": get(doc, "evaluation.fpr_non_inferiority.status"),
            "fpr_margin": get(doc, "evaluation.fpr_non_inferiority.margin"),
        },
        "blocked": [
            "formal Test remains NOT_GRANTED; H2-H4 not run",
            "G18 FPR non-inferiority margin BLOCKED_PENDING_OWNER_DECISION (W5 provides "
            "materials only)",
            "ChatGPT review of the PREREG-08 evidence is pending",
        ],
    }
    (P8 / "acceptance.json").write_text(json.dumps(payload, indent=2, ensure_ascii=False),
                                        encoding="utf-8")
    print(json.dumps({"final_status": final, "g89": g89_status,
                      "gates": {g["gate"]: g["status"] for g in gates},
                      "n_failed": n_fail, "n_blocked": n_blocked,
                      "n_training_runs": len(runs), "n_h1": len(h1)},
                     ensure_ascii=False, indent=2))
    return 0 if final == "TRAINING_STAGE_COMPLETE_PENDING_CHATGPT_REVIEW" else 1


if __name__ == "__main__":
    raise SystemExit(main())
