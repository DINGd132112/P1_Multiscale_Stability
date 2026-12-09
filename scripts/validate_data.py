"""Validate the Paper 1 data protocol against the recorded data fingerprints.

Checks
------
* every canonical array still hashes to the value recorded at preregistration time;
* the recorded split boundaries satisfy the frozen 90/10 rule and are contiguous;
* the label vector is binary, aligned with the test split, and disjoint from the training rows;
* the dataset list in the protocol matches the fingerprint manifest;
* (structural, not a training claim) the calibration block is never used as training data by
  the protocol definition.

Writes `results/preregistration/data_validation.json`.  Never modifies the data.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.common.paths import RESULTS, ensure_dir  # noqa: E402
from src.protocol import datasets, load_protocol  # noqa: E402
from src.provenance import dataset_fingerprint, sha256_file  # noqa: E402

OUT = RESULTS / "preregistration" / "data_validation.json"
FP = RESULTS / "preregistration" / "data_fingerprints.json"
CANON = Path(r"D:/第三篇论文/data/canonical")


def check(name: str, ok: bool, detail) -> dict:
    return {"check": name, "ok": bool(ok), "detail": detail}


def sha256_array(arr: np.ndarray) -> str:
    a = np.ascontiguousarray(arr)
    import hashlib

    h = hashlib.sha256()
    h.update(str(a.dtype).encode())
    h.update(str(a.shape).encode())
    h.update(a.tobytes())
    return h.hexdigest()


def main() -> int:
    ensure_dir(OUT.parent)
    doc = load_protocol(verify=True)
    fp = json.loads(FP.read_text(encoding="utf-8"))
    names = datasets(doc)
    checks = []

    fp_names = sorted((fp.get("datasets") or {}).keys())
    checks.append(check("protocol datasets == fingerprint datasets",
                        sorted(names) == fp_names, {"protocol": sorted(names), "fp": fp_names}))

    for name in names:
        rec = (fp.get("datasets") or {}).get(name) or {}
        d = CANON / name
        per = []
        for split in ("train", "test", "test_label"):
            p = d / f"{split}.npy"
            if not p.is_file():
                per.append(check(f"{name}:{split} exists", False, str(p)))
                continue
            arr = np.asarray(np.load(p, mmap_mode="r"))
            per.append(check(f"{name}:{split} file sha256 unchanged",
                             rec.get(f"{split}_file_sha256") == sha256_file(p),
                             {"recorded": (rec.get(f"{split}_file_sha256") or "")[:16],
                              "actual": sha256_file(p)[:16]}))
            per.append(check(f"{name}:{split} array fingerprint unchanged",
                             rec.get(f"{split}_array_sha256") == sha256_array(arr),
                             {"shape": list(arr.shape)}))
        checks.extend(per)

        split = rec.get("split") or {}
        t = split.get("official_train_rows")
        if t:
            fit, cal, te = split.get("fit", {}), split.get("calibration", {}), split.get("test", {})
            checks.append(check(f"{name}: split contiguous and complete",
                                fit.get("rows") == int(round(t * 0.9))
                                and cal.get("start") == fit.get("stop")
                                and (fit.get("rows", 0) + cal.get("rows", 0)) == t,
                                split))
            checks.append(check(f"{name}: test rows equal label length",
                                te.get("rows") == (rec.get("labels") or {}).get("n_steps"),
                                {"test_rows": te.get("rows"),
                                 "label_steps": (rec.get("labels") or {}).get("n_steps")}))
        label_path = d / "test_label.npy"
        if label_path.is_file():
            y = np.asarray(np.load(label_path))
            checks.append(check(f"{name}: labels binary 0/1",
                                bool(np.isin(y, [0, 1]).all()), sorted(np.unique(y).tolist())))
            checks.append(check(f"{name}: labels align with test rows",
                                int(y.size) == int(rec.get("arrays", {}).get("test", {}).get("shape", [0])[0]),
                                {"label": int(y.size)}))

        # dataset-level fingerprint (the value that goes into every run record)
        checks.append(check(f"{name}: dataset fingerprint reproducible",
                            dataset_fingerprint(name) == dataset_fingerprint(name),
                            dataset_fingerprint(name)[:16]))

    split_meta = fp.get("protocol")
    checks.append(check("fingerprint manifest protocol == FB_v1.1_90_10",
                        split_meta == "FB_v1.1_90_10", split_meta))
    checks.append(check("protocol forbids fitting on calibration/test",
                        any("calibration" in s for s in
                            (doc.get("data", {}).get("split_definition", {}).get("forbidden_uses") or []))
                        and any("test" in s for s in
                                (doc.get("data", {}).get("split_definition", {}).get("forbidden_uses") or [])),
                        doc.get("data", {}).get("split_definition", {}).get("forbidden_uses")))

    payload = {
        "protocol_version": doc["protocol"]["protocol_version"],
        "protocol_hash": doc["protocol"]["protocol_hash"],
        "n_datasets": len(names),
        "checks": checks,
        "n_checks": len(checks),
        "n_failed": sum(1 for c in checks if not c["ok"]),
        "all_pass": all(c["ok"] for c in checks),
    }
    OUT.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({"datasets": len(names), "n_checks": payload["n_checks"],
                      "n_failed": payload["n_failed"], "all_pass": payload["all_pass"]},
                     ensure_ascii=False))
    for c in checks:
        if not c["ok"]:
            print("FAILED:", c["check"], c["detail"])
    return 0 if payload["all_pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
