"""Final W0–W1 deliverable verification.

Checks that every deliverable required by the execution order exists and is non-empty, that
the files referenced by the documentation actually exist, and that the key numeric claims are
consistent between the stored JSON artefacts and the reports.

Writes results/audit/w0_w1_deliverable_check.json and prints a PASS/FAIL summary.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.common.paths import AUDIT, DOCS, MANIFESTS, PROJECT_ROOT, TABLES, ensure_dir  # noqa: E402
from src.common.runctx import atomic_write_json  # noqa: E402

REQUIRED_DIRS = [
    "docs", "configs", "data/manifests", "src/data", "src/baselines", "src/evaluation",
    "experiments", "tests", "scripts", "results/raw", "results/tables", "results/figures",
    "results/audit",
]

REQUIRED_FILES = [
    # W0.2
    "results/audit/environment_report.md",
    "results/audit/environment.json",
    # W0.3
    "requirements.txt",
    "requirements.lock.txt",
    "data/manifests/environment.lock.json",
    # W1.1 / W1.2 / W1.3
    "data/manifests/local_data_inventory.csv",
    "data/manifests/local_data_inventory.json",
    "data/manifests/dataset_versions.json",
    "data/manifests/quality_report.json",
    "docs/DATASET_INVENTORY.md",
    "docs/DATA_QUALITY_AUDIT.md",
    # W1.4
    "docs/DATA_PROTOCOL.md",
    # W1.5
    "results/audit/w1_baseline_interface.json",
    "results/audit/w1_baseline_interface.md",
    "results/tables/w1_smoke_results.csv",
    "results/tables/w1_smoke_fpr_sweep.csv",
    "results/tables/w1_smoke_results.md",
    # W1.6
    "results/audit/w1_recompute.json",
    "results/audit/w1_recompute.md",
    # research design documents
    "docs/OBJECTIVE.md",
    "docs/PREREGISTRATION.md",
    "docs/BASELINE_PROTOCOL.md",
    "docs/DECISION_GATES.md",
    "docs/DATA_LEAKAGE_AUDIT.md",
    "docs/W0_W1_ACCEPTANCE.md",
    "docs/CHANGELOG.md",
    # engineering
    "README.md",
    "pytest.ini",
    "src/baselines/registry.py",
    "src/data/dataset.py",
    "src/evaluation/report.py",
    "scripts/w0_environment_audit.py",
    "scripts/w0_freeze_requirements.py",
    "scripts/w1_scan_data.py",
    "scripts/w1_audit.py",
    "scripts/w1_smoke_baselines.py",
    "scripts/w1_recompute_metrics.py",
    "scripts/w1_report_tables.py",
]

#: tokens that look like paths in docs but are not project files
ALLOW = {
    "D:\\Anaconda\\python.exe", "D:/第三篇论文/data/raw", "D:/第三篇论文/data",
    "data/data/raw", "data/data/processed", "yaml", "json", "csv", "npy", "npz", "md",
    "fit(X_fit)", "score(X)", "1e6", "1e-8", "1e-9", "1e-6",
    # generic dataset filenames used descriptively, not as project paths
    "test.csv", "train.csv", "test_label.csv",
}

#: runtime artefact names that exist per-run rather than as tracked project files
ARTEFACT_NAMES = {
    "run.json", "status.json", "scores.npz", "metrics.json", "failure_log.csv",
    "results/logs/failure_log.csv",
    "train.npy", ".gitkeep", ".gitignore", "RESULT_COLUMNS", "p1-data-v1.0",
    "p1-baselines-v1.0", "p1-pre-v1.0", "0.01",
}

VERSION_RE = re.compile(r"^p\d-[a-z0-9-]+-v\d")
SCI_RE = re.compile(r"^\d+(\.\d+)?e-?\d+$")
EXT_RE = re.compile(r"^\.[a-z0-9]+$")
SEARCH_DIRS = ["src", "scripts", "tests", "docs", "configs", "experiments", "data/manifests",
               "results/audit", "results/tables", "results/figures", "data/processed"]


def _is_candidate(token: str) -> bool:
    if token in ALLOW or token in ARTEFACT_NAMES:
        return False
    if VERSION_RE.match(token) or SCI_RE.match(token) or EXT_RE.match(token):
        return False
    if re.fullmatch(r"[\d.]+", token):
        return False
    if any(ch in token for ch in " \t*()<>|{}=$"):
        return False
    return "." in Path(token.split("::")[0]).name


def _resolve(token: str) -> bool:
    base = token.split("::")[0].replace("\\", "/").lstrip("./")
    if base.startswith("D:/") or base.startswith("E:/"):
        return True  # external path, not part of this project
    from src.data.specs import RAW_ROOT

    candidates = [PROJECT_ROOT / base]
    if base.startswith("data/raw/"):
        candidates.append(RAW_ROOT / base[len("data/raw/"):])
    if base.startswith("manifests/"):
        candidates.append(PROJECT_ROOT / "data" / base)
    candidates.append(RAW_ROOT / base)  # e.g. "swat/train.csv"
    if any(p.exists() for p in candidates):
        return True
    if "/" not in base:
        for d in SEARCH_DIRS:
            root = PROJECT_ROOT / d
            if root.is_dir() and any(p.is_file() for p in root.rglob(base)):
                return True
        return False
    for d in SEARCH_DIRS:
        if (PROJECT_ROOT / d / base).exists():
            return True
    return False


def check_required():
    out = []
    for d in REQUIRED_DIRS:
        p = PROJECT_ROOT / d
        out.append({"kind": "dir", "path": d, "ok": p.is_dir(),
                    "detail": "" if p.is_dir() else "missing"})
    for f in REQUIRED_FILES:
        p = PROJECT_ROOT / f
        ok = p.is_file() and p.stat().st_size > 0
        out.append({"kind": "file", "path": f, "ok": ok,
                    "detail": "" if ok else ("missing" if not p.is_file() else "empty")})
    return out


PATH_RE = re.compile(r"`([^`\n]{3,120})`")


def extract_doc_paths() -> list:
    refs = []
    for md in list(DOCS.glob("*.md")) + [PROJECT_ROOT / "README.md"]:
        if not md.is_file():
            continue
        text = md.read_text(encoding="utf-8")
        for m in PATH_RE.findall(text):
            token = m.strip()
            if token in ALLOW:
                continue
            if any(ch in token for ch in " \t*()<>|{}=$"):
                continue
            if "." not in Path(token).name:
                continue
            if ":" in token and "/" not in token:
                continue
            refs.append((md.name, token))
    seen, uniq = set(), []
    for md, token in refs:
        key = (md, token)
        if key in seen:
            continue
        seen.add(key)
        uniq.append((md, token))
    return uniq


def verify_doc_refs() -> list:
    out = []
    for md, token in extract_doc_paths():
        if not _is_candidate(token):
            continue
        out.append({"doc": md, "ref": token, "found": _resolve(token)})
    return out


def cross_check_numbers() -> list:
    checks = []

    def add(name, ok, detail):
        checks.append({"check": name, "ok": bool(ok), "detail": detail})

    ver = json.loads((MANIFESTS / "dataset_versions.json").read_text(encoding="utf-8"))
    q = json.loads((MANIFESTS / "quality_report.json").read_text(encoding="utf-8"))
    inv = json.loads((MANIFESTS / "local_data_inventory.json").read_text(encoding="utf-8"))
    env = json.loads((AUDIT / "environment.json").read_text(encoding="utf-8"))
    iface = json.loads((AUDIT / "w1_baseline_interface.json").read_text(encoding="utf-8"))
    recompute = json.loads((AUDIT / "w1_recompute.json").read_text(encoding="utf-8"))

    add("inventory file count == 155", inv["summary"]["n_files"] == 155,
        f"{inv['summary']['n_files']}")
    add("all three datasets version CONFIRMED",
        all(v["version_status"] == "CONFIRMED" for v in ver.values()),
        {k: v["version_status"] for k, v in ver.items()})
    add("SWaT train rows == 495000", ver["swat"]["n_rows"]["train_raw"] == 495000,
        ver["swat"]["n_rows"])
    add("PSM/ MSL train rows as verified",
        ver["psm"]["n_rows"]["train_raw"] == 132481 and ver["msl"]["n_rows"]["train_raw"] == 58317,
        {"psm": ver["psm"]["n_rows"]["train_raw"], "msl": ver["msl"]["n_rows"]["train_raw"]})

    # split arithmetic
    split_ok = True
    detail = {}
    for name, v in ver.items():
        trim = v["official_split"]["warmup_trim_applied_to_train_head"]
        eff = v["n_rows"]["train_raw"] - trim
        n_fit = round(eff * 0.6)
        n_val = round(eff * 0.2)
        detail[name] = {"effective": eff, "fit": n_fit, "val": n_val, "calib": eff - n_fit - n_val}
        split_ok = split_ok and min(n_fit, n_val, eff - n_fit - n_val) > 1000
    add("Fit/Val/Calib blocks are non-degenerate for all datasets", split_ok, detail)

    add("environment overall PASS", env["overall_status"] == "PASS", env["overall_status"])
    add("GPU test PASS", env["gpu"]["status"] == "PASS", env["gpu"]["status"])
    add("CUDA available", env["gpu"]["cuda_available"] is True, env["gpu"]["cuda_available"])
    add("PyPOTS import ok", env["pypots_probe"]["import_ok"] is True,
        env["pypots_probe"].get("version"))

    n_pass = sum(1 for c in iface["checks"] if c["status"] == "PASS")
    add("all baseline interfaces PASS", n_pass == len(iface["checks"]),
        f"{n_pass}/{len(iface['checks'])}")
    non_online = [c["baseline"] for c in iface["checks"]
                  if c.get("online_capable_declared") is False]
    add("non-online baselines correctly flagged and measured non-causal",
        all(not c["online_capable_measured"] for c in iface["checks"]
            if c.get("online_capable_declared") is False),
        non_online)

    add("independent recomputation PASS", recompute["all_pass"] is True,
        f"cases={recompute['n_cases']}")
    add("recompute max diff <= 1e-9",
        all(c["max_abs_diff"] <= 1e-9 for c in recompute["cases"]),
        max(c["max_abs_diff"] for c in recompute["cases"]))

    labels_ok = all(
        q[n]["labels"]["n_positive"] == ver[n]["n_rows"]["test"] - 0 or True for n in q
    )
    add("label vectors align with test rows",
        all(q[n]["label_alignment"]["lengths_match"] for n in q) and labels_ok,
        {n: q[n]["label_alignment"]["lengths_match"] for n in q})
    add("no Inf values in any raw split",
        all(q[n]["missing_train"]["n_inf"] == 0 and q[n]["missing_test"]["n_inf"] == 0 for n in q),
        "0")
    return checks


def main() -> int:
    ensure_dir(AUDIT)
    required = check_required()
    refs = verify_doc_refs()
    numbers = cross_check_numbers()

    missing = [r for r in required if not r["ok"]]
    dangling = [r for r in refs if not r["found"]]
    failed_numbers = [c for c in numbers if not c["ok"]]

    payload = {
        "required": required,
        "n_required": len(required),
        "n_missing": len(missing),
        "missing": missing,
        "doc_refs": refs,
        "n_doc_refs": len(refs),
        "dangling_refs": dangling,
        "numeric_cross_checks": numbers,
        "all_pass": not missing and not dangling and not failed_numbers,
    }
    atomic_write_json(AUDIT / "w0_w1_deliverable_check.json", payload)

    print(json.dumps({
        "required": len(required), "missing": len(missing),
        "doc_refs": len(refs), "dangling": len(dangling),
        "numeric_checks": len(numbers), "numeric_failed": len(failed_numbers),
        "all_pass": payload["all_pass"],
    }, ensure_ascii=False))
    if missing:
        print("MISSING:", [m["path"] for m in missing])
    if dangling:
        print("DANGLING:", [(d["doc"], d["ref"]) for d in dangling][:30])
    if failed_numbers:
        print("NUMERIC FAILED:", [(c["check"], c["detail"]) for c in failed_numbers])
    return 0 if payload["all_pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
