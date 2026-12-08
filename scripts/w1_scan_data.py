"""W1.1 — recursive local-data discovery and inventory.

Walks the read-only data roots, fingerprints every file with SHA-256, and attributes
dataset identity from *content* (CSV header structure / array shape) rather than file name.

Outputs
-------
data/manifests/local_data_inventory.csv   one row per file
data/manifests/local_data_inventory.json  full records + duplicate groups + root status
"""
from __future__ import annotations

import csv
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402

from src.common.hashing import find_duplicate_hashes, sha256_file  # noqa: E402
from src.common.paths import MANIFESTS, data_search_roots, ensure_dir, named_candidate_roots  # noqa: E402
from src.data.specs import SPECS  # noqa: E402

OUT_CSV = MANIFESTS / "local_data_inventory.csv"
OUT_JSON = MANIFESTS / "local_data_inventory.json"

COLUMNS = [
    "path_abs", "path_rel", "filename", "size_bytes", "size_mb", "sha256",
    "format", "dataset", "dataset_display", "identity_source", "identity_confidence",
    "is_raw", "is_processed", "has_labels", "n_header_cols", "header_sample",
    "n_rows_estimate", "duplicate_of", "notes",
]

PATTERNS = {
    "swat": re.compile(r"^(FIT|LIT|AIT|MV|P|DPIT|UV|PIT)\d{3}$"),
    "psm": re.compile(r"^feature_\d+$"),
    "msl": re.compile(r"^col_\d+$"),
}


def _clean(name: str) -> str:
    return str(name).replace("\ufeff", "").strip()


def identify_csv_header(path: Path):
    """Read only the header line; return (columns, dataset_guess, confidence, note)."""
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            line = fh.readline()
    except Exception as exc:
        return [], "unknown", "none", f"header read failed: {exc!r}"
    cols = [_clean(c) for c in line.rstrip("\r\n").split(",")]
    if len(cols) == 1 and cols[0] == "label":
        return cols, "label_file", "high", "single 'label' column (binary label vector)"
    cands = []
    for name, pat in PATTERNS.items():
        if len(cols) == SPECS[name].expected_n_features and all(pat.match(c) for c in cols):
            cands.append(name)
    if len(cands) == 1:
        return cols, cands[0], "high", "column structure matches exactly one dataset spec"
    if "label" in [c.lower() for c in cols]:
        return cols, "labelled_csv", "medium", "header contains a label column"
    return cols, "unrecognised", "low", "column structure matches no target spec"


def count_rows(path: Path) -> int:
    """Physical line count minus header (fast binary scan)."""
    n = 0
    last = b"\n"
    with open(path, "rb") as fh:
        while True:
            block = fh.read(1 << 22)
            if not block:
                break
            n += block.count(b"\n")
            last = block[-1:]
    if last not in (b"\n", b""):
        n += 1
    return max(n - 1, 0)


def classify_npy(path: Path):
    try:
        arr = np.load(path, mmap_mode="r")
        return {
            "shape": list(arr.shape),
            "dtype": str(arr.dtype),
            "note": f"npy array shape={list(arr.shape)} dtype={arr.dtype}",
        }
    except Exception as exc:
        return {"shape": None, "dtype": None, "note": f"npy load failed: {exc!r}"}


def main():
    ensure_dir(MANIFESTS)
    roots = data_search_roots()
    named = named_candidate_roots()

    root_status = []
    for r in named:
        root_status.append({"path": str(r), "exists": r.exists(),
                            "role": "named by execution order"})
    for r in roots:
        root_status.append({"path": str(r), "exists": r.exists(), "role": "actual scan root"})

    files = []
    for root in roots:
        if not root.is_dir():
            continue
        for p in sorted(root.rglob("*")):
            if p.is_file():
                files.append(p)

    records = []
    for i, p in enumerate(files, 1):
        if i % 25 == 0:
            print(f"  ... {i}/{len(files)} files hashed", flush=True)
        stat = p.stat()
        try:
            rel = p.relative_to(Path(r"D:/第三篇论文")).as_posix()
        except ValueError:
            rel = p.as_posix()
        relp = rel.replace("\\", "/")
        suffix = p.suffix.lower()
        path_dataset = None
        for _n, _s in SPECS.items():
            if relp.startswith(f"data/raw/{_s.rel_dir}/"):
                path_dataset = _n
                break
        rec = {
            "path_abs": p.as_posix(),
            "path_rel": rel,
            "filename": p.name,
            "size_bytes": int(stat.st_size),
            "size_mb": round(stat.st_size / 1024 ** 2, 4),
            "sha256": sha256_file(p),
            "format": suffix.lstrip(".") or "none",
            "dataset": "unknown",
            "dataset_display": "UNKNOWN",
            "identity_source": "none",
            "identity_confidence": "low",
            "is_raw": relp.startswith("data/raw/"),
            "is_processed": (relp.startswith("data/processed/")
                             or relp.startswith("data/canonical/")),
            "has_labels": False,
            "n_header_cols": "",
            "header_sample": "",
            "n_rows_estimate": "",
            "duplicate_of": "",
            "notes": "",
        }

        if suffix == ".csv":
            cols, guess, conf, note = identify_csv_header(p)
            rec.update({
                "dataset": guess, "identity_source": "csv_header_structure",
                "identity_confidence": conf, "n_header_cols": len(cols),
                "header_sample": "|".join(cols[:6]), "notes": note,
            })
            if guess == "label_file":
                # Attribution of a *content-verified* label vector: never guessed from the
                # file name. Only the parent directory may disambiguate which dataset it
                # belongs to, and only for the three target datasets.
                if path_dataset is not None:
                    rec["dataset"] = path_dataset
                    rec["dataset_display"] = SPECS[path_dataset].display_name.upper()
                    rec["has_labels"] = True
                    rec["notes"] = (
                        "binary label vector identified by content (single 'label' column); "
                        f"dataset taken from the verified parent directory of {path_dataset}"
                    )
                else:
                    rec["dataset"] = "label_file_unattributed"
                    rec["dataset_display"] = "UNATTRIBUTED LABEL VECTOR"
                    rec["has_labels"] = True
                    rec["notes"] = (
                        "binary label vector identified by content, but it lives outside any "
                        "target dataset directory and is NOT assumed to belong to one"
                    )
            elif guess in SPECS:
                rec["dataset_display"] = SPECS[guess].display_name.upper()
                rec["has_labels"] = "label" in [c.lower() for c in cols]
                if path_dataset is not None and path_dataset != guess:
                    rec["notes"] += (
                        f"; CONFLICT: content matches {guess} but path is under {path_dataset}"
                    )
            elif guess == "labelled_csv":
                rec["dataset_display"] = "UNRECOGNISED (has label column)"
                rec["has_labels"] = True
            # row count only for target datasets (bounded work)
            if rec["dataset"] in SPECS and stat.st_size < 600 * 1024 ** 2:
                rec["n_rows_estimate"] = count_rows(p)
        elif suffix in (".npy", ".npz"):
            info = classify_npy(p)
            rec.update({
                "dataset": "derived_array", "dataset_display": "DERIVED",
                "identity_source": "array_shape+dtype", "identity_confidence": "medium",
                "notes": info["note"],
            })
            parent = p.parent.name.lower()
            if parent in SPECS:
                rec["dataset"] = parent
                rec["dataset_display"] = SPECS[parent].display_name.upper()
                rec["identity_source"] = "path+array_shape"
            rec["has_labels"] = "label" in p.stem.lower()
        elif suffix == ".json":
            rec.update({"format": "json", "identity_source": "metadata_file",
                        "notes": "metadata / manifest file"})
        else:
            rec["notes"] = f"auxiliary file ({suffix or 'no suffix'})"
        records.append(rec)

    # duplicate content groups
    dups = find_duplicate_hashes(records)
    first_seen = {}
    for rec in records:
        h = rec["sha256"]
        if h in first_seen:
            rec["duplicate_of"] = first_seen[h]
        else:
            first_seen[h] = rec["path_rel"]

    # per-dataset candidate sets
    by_dataset = {}
    for name in SPECS:
        rows = [r for r in records if r["dataset"] == name]
        by_dataset[name] = {
            "n_files": len(rows),
            "raw_files": [r["path_rel"] for r in rows if r["is_raw"]],
            "processed_files": [r["path_rel"] for r in rows if r["is_processed"]],
            "other_files": [r["path_rel"] for r in rows if not r["is_raw"] and not r["is_processed"]],
        }

    summary = {
        "scan_roots": [str(r) for r in roots],
        "named_candidate_roots": root_status,
        "n_files": len(records),
        "total_bytes": int(sum(r["size_bytes"] for r in records)),
        "total_gb": round(sum(r["size_bytes"] for r in records) / 1024 ** 3, 3),
        "formats": {},
        "n_duplicate_groups": len(dups),
        "duplicate_groups": dups,
        "per_dataset": by_dataset,
    }
    fmt = {}
    for r in records:
        fmt[r["format"]] = fmt.get(r["format"], 0) + 1
    summary["formats"] = fmt

    with open(OUT_CSV, "w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=COLUMNS, extrasaction="ignore")
        writer.writeheader()
        for rec in records:
            writer.writerow(rec)

    OUT_JSON.write_text(
        json.dumps({"summary": summary, "records": records}, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    print(json.dumps({
        "files": len(records),
        "total_gb": summary["total_gb"],
        "duplicate_groups": len(dups),
        "per_dataset": {k: v["n_files"] for k, v in by_dataset.items()},
        "csv": str(OUT_CSV),
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
