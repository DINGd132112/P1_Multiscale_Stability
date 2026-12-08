"""W0.3 — dependency record for the project environment.

Policy
------
The project **reuses the already-installed, GPU-verified interpreter** (`D:\\Anaconda`,
Python 3.9.13, torch 2.7.0.dev+cu128) and installs nothing. This keeps the shared environment
byte-identical for the other research projects on the machine and avoids any PyTorch/CUDA
upgrade.

This script therefore only *records* what is installed:

* ``requirements.txt``       — curated direct dependencies with exact versions;
* ``requirements.lock.txt``  — complete installed distribution list (pip freeze equivalent);
* ``manifests/environment.lock.json`` — machine-readable record incl. the no-upgrade policy.

Run it again only to re-record the environment; it never installs or upgrades anything.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.common.paths import MANIFESTS, PROJECT_ROOT, ensure_dir  # noqa: E402
from src.common.runctx import atomic_write_json, atomic_write_text  # noqa: E402

REQ_TXT = PROJECT_ROOT / "requirements.txt"
LOCK_TXT = PROJECT_ROOT / "requirements.lock.txt"
LOCK_JSON = MANIFESTS / "environment.lock.json"

#: direct dependencies actually imported by this project / its scripts
DIRECT = [
    "numpy", "pandas", "scipy", "scikit-learn", "torch", "pyyaml", "pytest",
    "pypots", "matplotlib", "statsmodels", "torch-geometric",
]

POLICY_NOTE = """\
# ---------------------------------------------------------------------------
# P1_Multiscale_Stability — dependency record (W0.3)
#
# POLICY: this project REUSES the pre-installed interpreter and installs nothing.
#         The shared environment is also used by other research projects on this
#         machine and must not be modified. No PyTorch / CUDA upgrade is permitted
#         without a written reason and a new environment audit.
#
#   interpreter : D:\\Anaconda\\python.exe  (CPython 3.9.13)
#   torch       : 2.7.0.dev20250227+cu128  (CUDA 12.8, sm_120 verified on RTX 5080)
#
# Reproduce the environment record:  python scripts/w0_freeze_requirements.py
# Verify the environment:            python scripts/w0_environment_audit.py
# ---------------------------------------------------------------------------
"""


def installed_versions() -> dict:
    """All installed distributions, via importlib.metadata (pip-freeze equivalent)."""
    import importlib.metadata as md

    out = {}
    for dist in md.distributions():
        try:
            name = dist.metadata["Name"]
            if name:
                out[name] = dist.version
        except Exception:
            continue
    return {k: out[k] for k in sorted(out)}


def main() -> int:
    ensure_dir(MANIFESTS)
    versions = installed_versions()
    lower = {k.lower(): (k, v) for k, v in versions.items()}

    direct_rec = {}
    missing = []
    for name in DIRECT:
        key = name.lower()
        if key in lower:
            direct_rec[name] = lower[key][1]
        else:
            missing.append(name)

    # ---- requirements.txt (curated, exact pins) ----------------------------
    lines = [POLICY_NOTE, "# Direct dependencies (exact versions as installed)\n"]
    for name in DIRECT:
        if name in direct_rec:
            lines.append(f"{name}=={direct_rec[name]}")
    lines.append("")
    if missing:
        lines.append("# not installed in the reused environment: " + ", ".join(missing))
    atomic_write_text(REQ_TXT, "\n".join(lines))

    # ---- requirements.lock.txt (full freeze) -------------------------------
    lock_lines = [POLICY_NOTE, "# Complete installed distribution set (pip freeze equivalent)\n"]
    for name, ver in versions.items():
        lock_lines.append(f"{name}=={ver}")
    lock_lines.append("")
    atomic_write_text(LOCK_TXT, "\n".join(lock_lines))

    # ---- machine-readable record ------------------------------------------
    import platform

    payload = {
        "python": platform.python_version(),
        "python_executable": sys.executable,
        "platform": platform.platform(),
        "policy": {
            "installs_performed": 0,
            "env_reused": True,
            "core_upgrades_allowed": False,
            "reason": (
                "the pre-installed stack is GPU-verified (sm_120) and shared with other "
                "research projects; installing or upgrading would risk those projects"
            ),
        },
        "direct_dependencies": direct_rec,
        "missing_direct_dependencies": missing,
        "n_installed_distributions": len(versions),
        "installed": versions,
    }
    atomic_write_json(LOCK_JSON, payload)
    print(json.dumps({
        "direct": direct_rec,
        "missing": missing,
        "n_distributions": len(versions),
        "files": [str(REQ_TXT), str(LOCK_TXT), str(LOCK_JSON)],
    }, ensure_ascii=False))
    return 0 if not missing else 1


if __name__ == "__main__":
    sys.exit(main())
