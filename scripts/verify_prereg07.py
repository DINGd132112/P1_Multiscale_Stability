"""PREREG-07 acceptance checks G71-G88."""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.common.paths import RESULTS  # noqa: E402
from src.common.runctx import atomic_write_json  # noqa: E402
from src.protocol import get, load_protocol  # noqa: E402

P7 = RESULTS / "prereg07"
RUNS = RESULTS / "runs"
DATASETS = ["swat", "psm", "msl", "smap", "wadi"]


def read_json(p: Path, default=None):
    return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else default


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for chunk in iter(lambda: fh.read(8 * 1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def git(*args) -> str:
    return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True,
                          text=True).stdout.strip()


def main() -> int:
    doc = load_protocol(verify=True)
    recovery = read_json(P7 / "data_recovery.json", {"datasets": {}})["datasets"]
    training = read_json(P7 / "training_summary.json", {})
    b2 = read_json(P7 / "b2_diagnostic_summary.json", {})
    prov = read_json(P7 / "protocol_provenance.json", {})
    freeze = read_json(P7 / "final_freeze_fingerprint.json", {})
    reaudit = read_json(P7 / "prereg06_reaudit.json", {})

    run_records = []
    for run in sorted(RUNS.glob("prereg06_*")):
        rj = run / "run.json"
        if rj.is_file():
            run_records.append(read_json(rj))
    h1_payloads = [read_json(p) for p in sorted((RESULTS / "prereg06/h1").glob("*/h1.json"))]

    gates = []

    def gate(gid, name, status, evidence):
        gates.append({"gate": gid, "name": name, "status": status, "evidence": evidence})

    # G71 history protection: original three run records/diagnostics identical to commit 5aa4624
    base = "5aa462459a2bfdb902fefa30c4f8d2c94c3d49fd"
    protected = ["prereg06_swat_w128__20261209T191214_745523_0002",
                 "prereg06_psm_w128__20261209T191210_801016_0001",
                 "prereg06_msl_w128__20261209T191205_237850_0000"]
    unchanged = []
    for rid in protected:
        run = next((r for r in RUNS.glob(rid)), None)
        if run is None:
            unchanged.append(False)
            continue
        ok = True
        for name in ("run.json", "diagnostics.json"):
            blob = subprocess.run(["git", "-C", str(ROOT), "show",
                                   f"{base}:results/runs/{rid}/{name}"],
                                  capture_output=True, text=True)
            if blob.returncode != 0:
                ok = False
                break
            ok = ok and (hashlib.sha256(blob.stdout.encode()).hexdigest()
                         == sha256_file(run / name))
        unchanged.append(ok)
    gate("G71", "PREREG-06 history preserved", "PASS" if all(unchanged) else "FAIL",
         {"protected_runs": protected, "unchanged": unchanged})

    # G72/G73 data verification
    for gid, ds in (("G72", "smap"), ("G73", "wadi")):
        r = recovery.get(ds, {})
        checks = r.get("identity_checks") or []
        can = r.get("canonical_crosscheck") or {}
        ok = (bool(checks) and all(c["ok"] for c in checks)
              and (r.get("raw_identity") or {}).get("n_features") in (25, 127)
              and can.get("label_values_match") is True
              and all(v for k, v in (can.get("raw_hash_match") or {}).items()
                      if v is not None))
        gate(gid, f"{ds.upper()} data verification", "PASS" if ok else "FAIL",
             {"identity": all(c["ok"] for c in checks) if checks else False,
              "raw_hash_match": can.get("raw_hash_match"),
              "label_values_match": can.get("label_values_match"),
              "rows": r.get("prepared", {})})

    # G74 GPU training
    gpu = [r for r in run_records if r.get("device") == "cuda"
           and "5080" in str(r.get("gpu_model"))]
    gate("G74", "GPU training (five datasets)",
         "PASS" if len(gpu) >= 5 else "FAIL",
         {"n_cuda_runs": len(gpu), "datasets": sorted(r["dataset"] for r in gpu)})

    # G75 model coverage
    expected_groups = {"A1", "A2", "A_cap", "B1", "B2", "C1", "C2", "D1", "D2", "D3", "D4",
                       "D4p", "E", "B2_w32", "B2_w512", "H3_joint_32_512",
                       "H4_joint_32_128_512"}
    missing = {r["dataset"]: sorted(expected_groups - set(r.get("groups") or []))
               for r in run_records}
    gate("G75", "Model coverage consistent",
         "PASS" if run_records and all(not v for v in missing.values()) else "FAIL",
         {"missing": missing})

    # G76 D/E seeds
    seeds_ok = all(r.get("control_seeds") == [42, 43, 44, 45, 46] for r in run_records)
    gate("G76", "D/E seeds 42-46", "PASS" if seeds_ok and len(run_records) >= 5 else "FAIL",
         {"n_runs": len(run_records)})

    # G77 multiscale
    multi_ok = all({"B2_w32", "B2_w512", "H3_joint_32_512", "H4_joint_32_128_512"}
                   <= set(r.get("groups") or []) for r in run_records)
    gate("G77", "Multiscale 32/128/512 + H3/H4", "PASS" if multi_ok else "FAIL", {})

    # G78 H1 five datasets
    h1_by_ds = {p["dataset"]: p for p in h1_payloads}
    h1_ok = {}
    for ds in DATASETS:
        payload = h1_by_ds.get(ds)
        res = (payload or {}).get("result") or {}
        h1_ok[ds] = {
            "present": payload is not None,
            "status": res.get("status"),
            "effective": res.get("n_permutations_effective"),
            "failed": res.get("n_permutations_failed"),
            "denominator": res.get("p_value_denominator"),
            "test_accessed": (payload or {}).get("test_accessed"),
            "ok": bool(res.get("status") == "OK"
                       and res.get("n_permutations_effective") == 5000
                       and res.get("n_permutations_failed") == 0
                       and res.get("p_value_denominator") == 5001
                       and (payload or {}).get("test_accessed") is False),
        }
    gate("G78", "H1 five datasets (5000/5001)",
         "PASS" if all(v["ok"] for v in h1_ok.values()) else
         ("BLOCKED_PENDING_COMPUTE" if not all(v["present"] for v in h1_ok.values()) else "FAIL"),
         h1_ok)

    # G79 independent recomputation
    rc = read_json(RESULTS / "prereg06/recompute_summary.json", {})
    gate("G79", "Independent recomputation",
         "PASS" if rc.get("all_pass") is True and rc.get("n_runs", 0) >= 5 else
         ("BLOCKED" if not rc else "FAIL"),
         {"n_runs": rc.get("n_runs"), "all_pass": rc.get("all_pass")})

    # G80 five-dataset summary
    gate("G80", "Five-dataset summary",
         "PASS" if training.get("n_datasets_trained") == 5
         and set(training.get("datasets") or []) == set(DATASETS) else "FAIL",
         {"datasets": training.get("datasets")})

    # G81 B2 risk disclosure
    risk_doc = (ROOT / "docs/PREREG_07_B2_SCIENTIFIC_RISK.md").is_file()
    b2_ok = risk_doc and set(b2.get("datasets", {})) == set(DATASETS) and b2.get("protocol_unchanged")
    gate("G81", "B2 risk disclosure without method changes",
         "PASS" if b2_ok else "FAIL",
         {"datasets": sorted((b2.get("datasets") or {}).keys()), "risk_doc": risk_doc})

    # G82 protocol provenance
    current_hash = get(doc, "protocol.protocol_hash")
    hist_ok = all(h.get("declared_hash") == h.get("computed_hash")
                  for h in prov.get("protocol_yaml_history", []))
    runs_match = set(r.get("protocol_hash") for r in prov.get("runs", [])) == {current_hash}
    gate("G82", "Protocol provenance",
         "PASS" if prov and prov.get("current_protocol", {}).get("hash") == current_hash
         and hist_ok and runs_match else "FAIL",
         {"hash": current_hash, "history_ok": hist_ok, "runs_match": runs_match,
          "n_runs_in_provenance": len(prov.get("runs", []))})

    # G83 final freeze
    gate("G83", "final_freeze fingerprint recorded",
         "PASS" if freeze.get("sha256") ==
         "f90fff26f9e0058af432e2a9db3b6ceb53b8bb0825b2f3e2ff652cdfb07087ab"
         and (ROOT / "docs/PREREG_07_FINAL_FREEZE_RECORD.md").is_file() else "FAIL",
         {"sha256": freeze.get("sha256"), "p1_modified": freeze.get("p1_modified")})

    # G84 Test isolation
    test_ok = (run_records and all(r.get("test_accessed") is False for r in run_records)
               and all((p or {}).get("test_accessed") is False for p in h1_payloads))
    gate("G84", "Test isolation (all runs test_accessed=false)",
         "PASS" if test_ok else "FAIL",
         {"n_training": len(run_records),
          "training_flags": sorted({str(r.get("test_accessed")) for r in run_records})})

    # G85 governance
    guard_ok = (get(doc, "governance.experiment_authorisation") == "NOT_GRANTED"
                and get(doc, "protocol.seal_status") == "DEFERRED_PENDING_REVIEW"
                and get(doc, "evaluation.fpr_non_inferiority.status")
                == "BLOCKED_PENDING_OWNER_DECISION")
    gate("G85", "Governance protection", "PASS" if guard_ok else "FAIL",
         {"authorisation": get(doc, "governance.experiment_authorisation"),
          "seal": get(doc, "protocol.seal_status"),
          "g18": get(doc, "evaluation.fpr_non_inferiority.status")})

    # G86 tests
    proc = subprocess.run([sys.executable, "-m", "pytest", "tests", "-o", "addopts=", "-q"],
                          cwd=str(ROOT), capture_output=True, text=True, timeout=1800)
    tail = (proc.stdout or "").strip().splitlines()[-1] if proc.stdout else ""
    gate("G86", "Full test suite", "PASS" if proc.returncode == 0 else "FAIL",
         {"tail": tail})

    # G87 Git sync
    branch = git("rev-parse", "--abbrev-ref", "HEAD")
    head = git("rev-parse", "HEAD")
    status = git("status", "--porcelain")
    remote = git("ls-remote", "origin", f"refs/heads/{branch}").split()
    remote_head = remote[0] if remote else ""
    ancestor = False
    if remote_head:
        ancestor = subprocess.run(["git", "-C", str(ROOT), "merge-base", "--is-ancestor",
                                   remote_head, head]).returncode == 0
    gate("G87", "Git sync",
         "PASS" if branch == "p1-nrs-prereg-07" and remote_head and ancestor
         and status == "" else "FAIL",
         {"branch": branch, "head": head, "remote_head": remote_head, "clean": status == ""})

    # G88 final acceptance report
    gate("G88", "Acceptance report complete",
         "PASS" if (ROOT / "docs/PREREG_07_ACCEPTANCE_REPORT.md").is_file() else "FAIL", {})

    n_fail = sum(1 for g in gates if g["status"] == "FAIL")
    n_blocked = sum(1 for g in gates if g["status"].startswith("BLOCKED"))
    if n_fail == 0 and n_blocked == 0:
        final = "TRAINING_STAGE_COMPLETE_PENDING_TEST_AUTHORIZATION"
    elif n_fail == 0:
        final = "TRAINING_STAGE_COMPLETE_WITH_BLOCKED_ITEMS"
    else:
        final = "TRAINING_STAGE_BLOCKED_AUDIT_REQUIRED"
    payload = {
        "phase": "P1-NRS-PREREG-07",
        "protocol_version": get(doc, "protocol.protocol_version"),
        "protocol_hash": current_hash,
        "branch": branch, "head": head,
        "n_training_runs": len(run_records),
        "n_h1_runs": len(h1_payloads),
        "datasets": sorted({r["dataset"] for r in run_records}),
        "gates": gates, "n_gates": len(gates),
        "n_failed": n_fail, "n_blocked": n_blocked,
        "final_status": final,
        "blocked": ["formal Test access NOT_GRANTED",
                    "H1-H4 formal hypothesis tests not authorised",
                    "G18 FPR non-inferiority margin BLOCKED_PENDING_OWNER_DECISION"],
    }
    atomic_write_json(P7 / "acceptance.json", payload)
    print(json.dumps({k: payload[k] for k in ("n_training_runs", "n_h1_runs", "datasets",
                                              "n_failed", "n_blocked", "final_status")},
                     ensure_ascii=False))
    for g in gates:
        if g["status"] != "PASS":
            print(g["gate"], g["status"], g["name"], g["evidence"])
    return 0 if n_fail == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
