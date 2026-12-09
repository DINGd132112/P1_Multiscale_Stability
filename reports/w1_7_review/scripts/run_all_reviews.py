"""Run the whole W1.7-R independent review in order and write a consolidated execution log.

Read-only with respect to the audited project and to all W1.7 artefacts; the only writes are
under `reports/w1_7_review/` (plus the two published documents under `docs/`).
"""
from __future__ import annotations

import datetime
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from review_common import R_LOGS, R_RESULTS, ensure_review_dirs, json_safe  # noqa: E402

MODULES = [
    ("R1", "review_w17_files.py"),
    ("R2", "analyze_run_dependence.py"),
    ("R3", "audit_prefix_numerics.py"),
    ("R4", "reconcile_run_index.py"),
    ("R5", "reconcile_protocol_version.py"),
    ("VERIFY", "verify_review_results.py"),
]


def main() -> int:
    ensure_review_dirs()
    log_path = R_LOGS / "review_execution.log"
    lines = [f"# W1.7-R review execution log  {datetime.datetime.now().isoformat()}", ""]
    results = []
    for tag, script in MODULES:
        path = HERE / script
        print(f"[{tag}] {script} ...", flush=True)
        t0 = datetime.datetime.now()
        proc = subprocess.run([sys.executable, str(path)], cwd=str(HERE.parent.parent.parent),
                              capture_output=True, text=True)
        dt = (datetime.datetime.now() - t0).total_seconds()
        lines.append(f"[{tag}] {script}  exit={proc.returncode}  {dt:.1f}s")
        if proc.stdout.strip():
            lines.append("  stdout: " + proc.stdout.strip().splitlines()[-1][:400])
        if proc.stderr.strip():
            lines.append("  stderr: " + proc.stderr.strip().splitlines()[-1][:400])
        results.append({"module": tag, "script": script, "returncode": proc.returncode,
                        "seconds": round(dt, 2)})
    ok = all(r["returncode"] == 0 for r in results)
    lines += ["", f"all_ok = {ok}", ""]
    log_path.write_text("\n".join(lines), encoding="utf-8")
    (R_RESULTS / "W1_7_REVIEW_RUN_ALL.json").write_text(
        json.dumps(json_safe({"modules": results, "all_ok": ok}), indent=2, ensure_ascii=False),
        encoding="utf-8")
    print(json.dumps({"all_ok": ok, "log": str(log_path)}))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
