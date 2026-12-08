"""Run context: unique ids, status transitions, resume discovery, append-only logs."""
from __future__ import annotations

import json

import pytest

from src.common.runctx import (
    AppendOnlyLog,
    RunContext,
    atomic_write_json,
    atomic_write_text,
    find_interrupted_runs,
    new_run_id,
    read_json,
)


def test_run_ids_unique_and_readable():
    a = new_run_id("exp", "swat", "ae")
    b = new_run_id("exp", "swat", "ae")
    assert a != b
    assert a.startswith("exp_swat_ae__")


def test_run_context_lifecycle(tmp_path):
    ctx = RunContext("unit", config={"x": 1}, out_root=tmp_path)
    assert ctx.dir.is_dir()
    assert ctx.get_status()["state"] == "running"
    assert ctx.meta_path.is_file()
    meta = read_json(ctx.meta_path)
    assert meta["config"] == {"x": 1}
    ctx.mark_step("scan", {"rows": 10})
    assert ctx.step_done("scan")
    ctx.finish(rows=10)
    assert ctx.is_completed()


def test_failed_run_is_recorded(tmp_path):
    ctx = RunContext("unit_fail", out_root=tmp_path)
    try:
        raise ValueError("boom")
    except ValueError as exc:
        ctx.fail(exc)
    st = ctx.get_status()
    assert st["state"] == "failed"
    assert "boom" in st["error"]
    assert "Traceback" in st["traceback"]


def test_interrupted_runs_found(tmp_path):
    ctx = RunContext("crashed", out_root=tmp_path)
    found = find_interrupted_runs(tmp_path)
    assert any(r["run_id"] == ctx.run_id for r in found)
    ctx.finish()
    assert not any(r["run_id"] == ctx.run_id for r in find_interrupted_runs(tmp_path))


def test_atomic_write_and_read(tmp_path):
    p = tmp_path / "a" / "b.json"
    atomic_write_json(p, {"k": [1, 2, 3]})
    assert read_json(p)["k"] == [1, 2, 3]
    atomic_write_text(tmp_path / "t.txt", "hello")
    assert (tmp_path / "t.txt").read_text(encoding="utf-8") == "hello"
    assert not (tmp_path / "a" / "b.json.tmp").exists()


def test_append_only_log_keeps_history(tmp_path):
    path = tmp_path / "failures.csv"
    log = AppendOnlyLog(path, ["run", "reason"])
    log.append({"run": "a", "reason": "x"})
    log.append({"run": "b", "reason": "y"})
    lines = path.read_text(encoding="utf-8").strip().splitlines()
    assert lines[0] == "run,reason"
    assert len(lines) == 3
