"""Run the whole W1.7 audit in order (A -> H) and record timings.

Deterministic, read-only with respect to the full-baseline project.  Each module can also be
run on its own; this wrapper exists so the whole diagnosis can be reproduced with one command.
"""
from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.common.paths import AUDIT, LOGS, ensure_dir  # noqa: E402
from src.common.runctx import atomic_write_json  # noqa: E402

MODULES = [
    ("A", "w17_a_protocol_audit.py"),
    ("B", "w17_b_score_audit.py"),
    ("C", "w17_c_distribution_drift.py"),
    ("D", "w17_d_tail_stability.py"),
    ("E", "w17_e_msl_entropy.py"),
    ("F", "w17_f_online_audit.py"),
    ("G", "w17_g_synthesis.py"),
    ("H", "w17_h_protocol_option.py"),
]


def main() -> int:
    ensure_dir(AUDIT)
    ensure_dir(LOGS)
    results = []
    t_all = time.perf_counter()
    for tag, script in MODULES:
        path = ROOT / "scripts" / script
        print(f"[W1.7-{tag}] running {script} ...", flush=True)
        t0 = time.perf_counter()
        proc = subprocess.run(
            [sys.executable, str(path)],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
        )
        dt = time.perf_counter() - t0
        log_path = LOGS / f"w17_{tag.lower()}_stdout.log"
        log_path.write_text(proc.stdout + "\n--- stderr ---\n" + proc.stderr, encoding="utf-8")
        results.append({
            "module": f"W1.7-{tag}",
            "script": script,
            "returncode": proc.returncode,
            "seconds": round(dt, 2),
            "stdout_tail": proc.stdout.strip().splitlines()[-1] if proc.stdout.strip() else "",
        })
        print(f"    -> exit {proc.returncode} in {dt:.1f}s", flush=True)
    total = time.perf_counter() - t_all
    payload = {
        "modules": results,
        "n_modules": len(results),
        "all_ok": all(r["returncode"] == 0 for r in results),
        "total_seconds": round(total, 2),
    }
    atomic_write_json(AUDIT / "w17_run_all.json", payload)
    print(json.dumps({"all_ok": payload["all_ok"], "total_seconds": payload["total_seconds"]}))
    return 0 if payload["all_ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
