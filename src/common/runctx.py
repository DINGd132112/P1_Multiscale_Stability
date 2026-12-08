"""Run context: unique run ids, atomic artefacts, crash-resume and append-only logs.

Design rules
------------
* Every unit of work gets a unique ``run_id``; nothing is ever written without one.
* ``status.json`` is the source of truth for resume: ``running`` runs found on restart
  are treated as interrupted and may be resumed from the last completed checkpoint.
* Artefacts are written atomically (temp file + replace) so a crash never leaves a
  half-written JSON that a later run would mistake for complete.
"""
from __future__ import annotations

import datetime as _dt
import json
import os
import platform
import socket
import traceback
from pathlib import Path
from typing import Any, Dict, Optional

from .hashing import sha256_json
from .paths import PROJECT_ROOT, RAW_RESULTS, ensure_dir


def utcnow() -> str:
    return _dt.datetime.utcnow().replace(microsecond=0).isoformat() + "Z"


_SEQ = __import__("itertools").count()


def new_run_id(experiment: str, *parts: str) -> str:
    """Readable, sortable, unique run id.

    The microsecond stamp makes ids unique across processes; the process-local sequence makes
    them unique even when two runs start inside the same microsecond.
    """
    stamp = _dt.datetime.now().strftime("%Y%m%dT%H%M%S_%f")
    tail = "_".join(p.replace(os.sep, "-") for p in (experiment,) + parts)
    return f"{tail}__{stamp}_{next(_SEQ):04d}"


def atomic_write_text(path: Path, text: str) -> None:
    path = Path(path)
    ensure_dir(path.parent)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
    os.replace(tmp, path)


def atomic_write_json(path: Path, obj: Any) -> None:
    atomic_write_text(path, json.dumps(obj, indent=2, ensure_ascii=False, default=str))


def read_json(path: Path, default: Any = None) -> Any:
    path = Path(path)
    if not path.is_file():
        return default
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


class RunContext:
    """A single reproducible unit of work."""

    def __init__(
        self,
        experiment: str,
        *parts: str,
        config: Optional[Dict[str, Any]] = None,
        out_root: Optional[Path] = None,
        run_id: Optional[str] = None,
    ) -> None:
        self.experiment = experiment
        self.run_id = run_id or new_run_id(experiment, *parts)
        self.dir = ensure_dir(Path(out_root or RAW_RESULTS) / self.run_id)
        self.config = config or {}
        self.meta_path = self.dir / "run.json"
        self.status_path = self.dir / "status.json"
        self._meta: Dict[str, Any] = {
            "run_id": self.run_id,
            "experiment": experiment,
            "parts": list(parts),
            "created_utc": utcnow(),
            "project_root": PROJECT_ROOT.as_posix(),
            "host": socket.gethostname(),
            "platform": platform.platform(),
            "python": platform.python_version(),
            "config_hash": sha256_json(self.config) if self.config else None,
            "git_commit": self._git_commit(),
        }
        atomic_write_json(self.meta_path, {"meta": self._meta, "config": self.config})
        self.set_status("running")

    @staticmethod
    def _git_commit() -> Optional[str]:
        try:
            import subprocess

            out = subprocess.run(
                ["git", "-C", str(PROJECT_ROOT), "rev-parse", "HEAD"],
                capture_output=True, text=True, timeout=10,
            )
            return out.stdout.strip() or None
        except Exception:
            return None

    # -- status / resume -----------------------------------------------------
    def set_status(self, state: str, **extra: Any) -> None:
        payload = {
            "run_id": self.run_id,
            "state": state,
            "updated_utc": utcnow(),
            "dir": self.dir.as_posix(),
        }
        payload.update(extra)
        atomic_write_json(self.status_path, payload)

    def get_status(self) -> Dict[str, Any]:
        return read_json(self.status_path, default={}) or {}

    def is_completed(self) -> bool:
        return self.get_status().get("state") == "completed"

    def completed_steps(self) -> list:
        return list(self.get_status().get("completed_steps", []))

    def mark_step(self, step: str, payload: Optional[Dict[str, Any]] = None) -> None:
        atomic_write_json(self.dir / "steps" / f"{step}.json", {"step": step, "utc": utcnow(), **(payload or {})})
        cur = self.get_status()
        steps = cur.get("completed_steps", [])
        if step not in steps:
            steps.append(step)
        self.set_status("running", completed_steps=steps)

    def step_done(self, step: str) -> bool:
        return step in self.completed_steps()

    # -- artefacts -----------------------------------------------------------
    def path(self, *parts: str) -> Path:
        p = self.dir.joinpath(*parts)
        ensure_dir(p.parent) if p.suffix else ensure_dir(p)
        return p

    def write_json(self, name: str, obj: Any) -> Path:
        p = self.dir / name
        atomic_write_json(p, obj)
        return p

    def write_text(self, name: str, text: str) -> Path:
        p = self.dir / name
        atomic_write_text(p, text)
        return p

    def finish(self, **extra: Any) -> None:
        self.set_status("completed", completed_utc=utcnow(), **extra)

    def fail(self, exc: BaseException, **extra: Any) -> None:
        self.set_status(
            "failed",
            error=repr(exc),
            traceback="".join(traceback.format_exception(type(exc), exc, exc.__traceback__)),
            failed_utc=utcnow(),
            **extra,
        )


def find_interrupted_runs(root: Optional[Path] = None) -> list:
    """Runs left in state ``running`` (crash / kill) that can be resumed."""
    root = Path(root or RAW_RESULTS)
    out = []
    if not root.is_dir():
        return out
    for status in root.glob("*/status.json"):
        try:
            data = read_json(status, default={}) or {}
        except Exception:
            continue
        if data.get("state") == "running":
            out.append(data)
    return out


class AppendOnlyLog:
    """Append-only CSV logger (failure logs must never be overwritten)."""

    def __init__(self, path: Path, header: list) -> None:
        self.path = Path(path)
        self.header = list(header)
        ensure_dir(self.path.parent)
        if not self.path.exists():
            atomic_write_text(self.path, ",".join(self.header) + "\n")

    def append(self, row: Dict[str, Any]) -> None:
        import csv

        with open(self.path, "a", encoding="utf-8", newline="") as fh:
            writer = csv.DictWriter(fh, fieldnames=self.header, extrasaction="ignore")
            writer.writerow(row)
