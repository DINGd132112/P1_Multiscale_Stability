"""Unified YAML configuration management with deterministic hashing.

Every run records the *fully resolved* configuration and its SHA-256 so that a result
can be traced back to the exact settings that produced it.
"""
from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path
from typing import Any, Dict, Mapping, Optional

import yaml

from .paths import CONFIGS


class ConfigError(RuntimeError):
    pass


def deep_merge(base: Mapping[str, Any], override: Mapping[str, Any]) -> Dict[str, Any]:
    """Recursively merge ``override`` into a copy of ``base`` (override wins)."""
    out: Dict[str, Any] = copy.deepcopy(dict(base))
    for key, value in override.items():
        if (
            key in out
            and isinstance(out[key], Mapping)
            and isinstance(value, Mapping)
        ):
            out[key] = deep_merge(out[key], value)
        else:
            out[key] = copy.deepcopy(value)
    return out


def load_yaml(path: Path) -> Dict[str, Any]:
    path = Path(path)
    if not path.is_file():
        raise ConfigError(f"config file not found: {path}")
    with open(path, "r", encoding="utf-8") as fh:
        data = yaml.safe_load(fh)
    if data is None:
        return {}
    if not isinstance(data, dict):
        raise ConfigError(f"config root must be a mapping: {path}")
    return data


def canonical_json(obj: Any) -> str:
    """Stable, hash-friendly JSON serialisation."""
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def config_hash(cfg: Mapping[str, Any]) -> str:
    return hashlib.sha256(canonical_json(cfg).encode("utf-8")).hexdigest()


def load_config(
    path: Path,
    overrides: Optional[Mapping[str, Any]] = None,
    configs_root: Optional[Path] = None,
) -> Dict[str, Any]:
    """Load a YAML config, resolving an optional ``_base`` chain, then apply overrides.

    ``_base`` may be a string or list of strings naming base configs relative to
    ``configs_root`` (defaults to the project ``configs/`` directory).
    """
    root = Path(configs_root) if configs_root is not None else CONFIGS
    path = Path(path)
    if not path.is_absolute():
        path = root / path

    seen = set()

    def _load(p: Path) -> Dict[str, Any]:
        p = p.resolve()
        if p in seen:
            raise ConfigError(f"circular _base chain at {p}")
        seen.add(p)
        raw = load_yaml(p)
        bases = raw.pop("_base", None)
        if bases is None:
            return raw
        if isinstance(bases, str):
            bases = [bases]
        merged: Dict[str, Any] = {}
        for b in bases:
            merged = deep_merge(merged, _load(root / b))
        return deep_merge(merged, raw)

    cfg = _load(path)
    if overrides:
        cfg = deep_merge(cfg, overrides)
    cfg.setdefault("_meta", {})
    cfg["_meta"]["source_config"] = str(path)
    cfg["_meta"]["config_hash"] = config_hash({k: v for k, v in cfg.items() if k != "_meta"})
    return cfg


def get(cfg: Mapping[str, Any], dotted: str, default: Any = None) -> Any:
    """``get(cfg, 'train.epochs', 10)`` — dotted lookup with a default."""
    node: Any = cfg
    for part in dotted.split("."):
        if not isinstance(node, Mapping) or part not in node:
            return default
        node = node[part]
    return node
