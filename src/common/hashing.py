"""SHA-256 hashing helpers for files, arrays and JSON records (data versioning)."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Dict, Iterable, Optional

import numpy as np

CHUNK = 1 << 20  # 1 MiB


def sha256_file(path: Path, chunk_size: int = CHUNK) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        while True:
            block = fh.read(chunk_size)
            if not block:
                break
            h.update(block)
    return h.hexdigest()


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sha256_json(obj: Any) -> str:
    return sha256_text(json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":")))


def sha256_array(arr: np.ndarray) -> str:
    """Stable hash of array content + dtype + shape (C order forced)."""
    a = np.ascontiguousarray(arr)
    h = hashlib.sha256()
    h.update(str(a.dtype).encode())
    h.update(str(a.shape).encode())
    h.update(a.tobytes())
    return h.hexdigest()


def file_record(path: Path, base: Optional[Path] = None) -> Dict[str, Any]:
    path = Path(path).resolve()
    stat = path.stat()
    rec: Dict[str, Any] = {
        "path": path.as_posix(),
        "name": path.name,
        "suffix": path.suffix.lower(),
        "size_bytes": int(stat.st_size),
        "size_mb": round(stat.st_size / (1024 * 1024), 4),
        "mtime_utc": __import__("datetime").datetime.utcfromtimestamp(stat.st_mtime).isoformat(),
        "sha256": sha256_file(path),
    }
    if base is not None:
        try:
            rec["relpath"] = path.relative_to(Path(base).resolve()).as_posix()
        except ValueError:
            rec["relpath"] = path.as_posix()
    return rec


def find_duplicate_hashes(records: Iterable[Dict[str, Any]]) -> Dict[str, list]:
    """Group records by sha256 where more than one file shares identical content."""
    groups: Dict[str, list] = {}
    for r in records:
        path = r.get("path") or r.get("path_abs") or r.get("path_rel")
        groups.setdefault(r["sha256"], []).append(path)
    return {h: paths for h, paths in groups.items() if len(paths) > 1}
