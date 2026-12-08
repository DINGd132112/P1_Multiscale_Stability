"""Canonical project paths.

The project root is resolved from this file's location so that every script can be
launched from any working directory.  Raw data lives OUTSIDE the project tree and is
only ever opened read-only.
"""
from __future__ import annotations

import os
from pathlib import Path

PROJECT_ROOT: Path = Path(__file__).resolve().parents[2]

DOCS = PROJECT_ROOT / "docs"
CONFIGS = PROJECT_ROOT / "configs"
DATA = PROJECT_ROOT / "data"
MANIFESTS = DATA / "manifests"
PROCESSED = DATA / "processed"
SRC = PROJECT_ROOT / "src"
EXPERIMENTS = PROJECT_ROOT / "experiments"
TESTS = PROJECT_ROOT / "tests"
SCRIPTS = PROJECT_ROOT / "scripts"
RESULTS = PROJECT_ROOT / "results"
RAW_RESULTS = RESULTS / "raw"
TABLES = RESULTS / "tables"
FIGURES = RESULTS / "figures"
AUDIT = RESULTS / "audit"
LOGS = RESULTS / "logs"

#: Default read-only search roots for local dataset discovery.  The execution order
#: named ``data/data/raw`` and ``data/data/processed``; those paths do not exist on
#: this machine, so the actual roots below are used and the mismatch is recorded in
#: the data inventory.  Override with the ``P1_DATA_ROOTS`` environment variable
#: (``;``-separated absolute paths).
_NAMED_CANDIDATE_ROOTS = [
    Path(r"D:/第三篇论文/data/data/raw"),
    Path(r"D:/第三篇论文/data/data/processed"),
]
_DEFAULT_ROOTS = [
    Path(r"D:/第三篇论文/data"),
]


def data_search_roots() -> list:
    """Read-only roots that the W1 scanner walks recursively."""
    env = os.environ.get("P1_DATA_ROOTS", "").strip()
    if env:
        return [Path(p).expanduser() for p in env.split(";") if p.strip()]
    return list(_DEFAULT_ROOTS)


def named_candidate_roots() -> list:
    """Roots literally named by the execution order (kept to record whether present)."""
    return list(_NAMED_CANDIDATE_ROOTS)


def ensure_dir(path: Path) -> Path:
    path = Path(path)
    path.mkdir(parents=True, exist_ok=True)
    return path


def ensure_project_dirs() -> None:
    for d in (
        DOCS, CONFIGS, MANIFESTS, PROCESSED, EXPERIMENTS, TESTS, SCRIPTS,
        RESULTS, RAW_RESULTS, TABLES, FIGURES, AUDIT, LOGS,
    ):
        ensure_dir(d)


def rel(path: Path) -> str:
    """Project-relative POSIX path when inside the project, else absolute POSIX path."""
    p = Path(path).resolve()
    try:
        return p.relative_to(PROJECT_ROOT).as_posix()
    except ValueError:
        return p.as_posix()
