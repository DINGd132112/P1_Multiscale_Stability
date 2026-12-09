"""Non-destructive environment audit for the Paper 1 pre-registration phase.

Reuses the W0.2 collector but writes to `results/preregistration/` so the frozen W0 audit
artefacts in `results/audit/` are never overwritten.  No migration, no installation.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from src.common.paths import RESULTS, ensure_dir  # noqa: E402

OUT = RESULTS / "preregistration" / "environment_prereg.json"


def main() -> int:
    ensure_dir(OUT.parent)
    import w0_environment_audit as w0

    env = w0.collect()
    env["_note"] = (
        "Re-collected for P1-NRS-PREREG-01 without touching results/audit/*. "
        "Same interpreter and GPU as W0; no installation, upgrade or migration performed.")
    OUT.write_text(json.dumps(env, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({
        "status": env["overall_status"],
        "gpu": env["gpu"].get("status"),
        "cuda": env["gpu"].get("cuda_available"),
        "python": env["python"]["version"],
        "torch": env["package_versions"]["torch"],
        "out": str(OUT),
    }, ensure_ascii=False))
    return 0 if env["overall_status"] == "PASS" else 2


if __name__ == "__main__":
    sys.exit(main())
