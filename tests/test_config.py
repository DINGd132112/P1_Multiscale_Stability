"""Configuration loading, _base inheritance, overrides and deterministic hashing."""
from __future__ import annotations

import textwrap

import pytest

from src.common.config import ConfigError, config_hash, deep_merge, get, load_config


def test_deep_merge_nested():
    base = {"a": {"b": 1, "c": 2}, "d": 3}
    over = {"a": {"c": 5, "e": 6}}
    out = deep_merge(base, over)
    assert out == {"a": {"b": 1, "c": 5, "e": 6}, "d": 3}
    assert base["a"]["c"] == 2  # base untouched


def test_get_dotted():
    cfg = {"a": {"b": {"c": 7}}}
    assert get(cfg, "a.b.c") == 7
    assert get(cfg, "a.x", default="missing") == "missing"


def test_load_config_with_base_and_override(tmp_path):
    (tmp_path / "base.yaml").write_text("x: 1\ny:\n  z: 2\n", encoding="utf-8")
    (tmp_path / "child.yaml").write_text(
        textwrap.dedent(
            """\
            _base: base.yaml
            y:
              z: 9
            """
        ),
        encoding="utf-8",
    )
    cfg = load_config("child.yaml", overrides={"extra": 5}, configs_root=tmp_path)
    assert cfg["x"] == 1
    assert cfg["y"]["z"] == 9
    assert cfg["extra"] == 5
    assert cfg["_meta"]["config_hash"]


def test_config_hash_is_stable_and_order_independent():
    a = {"x": 1, "y": {"p": 2, "q": 3}}
    b = {"y": {"q": 3, "p": 2}, "x": 1}
    assert config_hash(a) == config_hash(b)
    assert config_hash(a) != config_hash({"x": 2, "y": {"p": 2, "q": 3}})


def test_unknown_config_raises(tmp_path):
    with pytest.raises(ConfigError):
        load_config("nope.yaml", configs_root=tmp_path)


def test_circular_base_raises(tmp_path):
    (tmp_path / "a.yaml").write_text("_base: b.yaml\nk: 1\n", encoding="utf-8")
    (tmp_path / "b.yaml").write_text("_base: a.yaml\nk: 2\n", encoding="utf-8")
    with pytest.raises(ConfigError):
        load_config("a.yaml", configs_root=tmp_path)


def test_real_project_configs_load():
    for name in ["base.yaml", "smoke.yaml", "baselines/ae.yaml", "datasets/swat.yaml"]:
        cfg = load_config(name)
        assert isinstance(cfg, dict)
        assert cfg["_meta"]["config_hash"]
