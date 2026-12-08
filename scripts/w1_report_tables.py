"""Render the W1 result tables as Markdown (the CSVs remain authoritative)."""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.common.paths import AUDIT, TABLES, ensure_dir  # noqa: E402

SMOKE_CSV = TABLES / "w1_smoke_results.csv"
SWEEP_CSV = TABLES / "w1_smoke_fpr_sweep.csv"
SMOKE_MD = TABLES / "w1_smoke_results.md"


def read(path):
    with open(path, encoding="utf-8-sig") as fh:
        return list(csv.DictReader(fh))


def fmt(v, nd=4):
    try:
        return f"{float(v):.{nd}f}"
    except (TypeError, ValueError):
        return str(v)


def main() -> int:
    ensure_dir(TABLES)
    rows = read(SMOKE_CSV)
    sweep = read(SWEEP_CSV) if SWEEP_CSV.is_file() else []
    iface_path = AUDIT / "w1_baseline_interface.json"
    iface = json.loads(iface_path.read_text(encoding="utf-8")) if iface_path.is_file() else {}

    lines = [
        "# W1.5 — GPU smoke test results",
        "",
        "One light model (auto-encoder, 3 epochs, window 8) trained on the frozen Fit block and",
        "evaluated on the official test split. Thresholds are calibrated on the Calib block at a",
        "target FPR of 1 %. This is a pipeline smoke test, **not** a baseline performance claim.",
        "",
        f"- device used: `{rows[0].get('device') if rows else 'n/a'}` (all rows)",
        "",
        "| dataset | AUROC | AUPRC (AP) | precision | recall | F1 | event recall | detected/total | mean delay | FAR / 10k normal | realised calib FPR |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        lines.append(
            f"| {r['dataset'].upper()} | {fmt(r['auroc'])} | {fmt(r['auprc_ap'])} | "
            f"{fmt(r['precision'])} | {fmt(r['recall'])} | {fmt(r['f1'])} | "
            f"{fmt(r['event_recall'], 3)} | {r['n_detected']}/{r['n_events']} | "
            f"{fmt(r['mean_first_detection_delay'], 2)} | {fmt(r['far_per_10k_normal'], 1)} | "
            f"{fmt(r['realized_calibration_fpr'])} |"
        )
    lines += [
        "",
        "## Key observation: calibration transfer",
        "",
        "The target false-positive rate (1 % on Calib) is **not** reproduced on the test split for",
        "SWaT and PSM:",
        "",
        "| dataset | target FPR | realised alarm rate on test-normal steps |",
        "|---|---|---|",
    ]
    for r in rows:
        n_normal = float(r["n_steps"]) - float(r["n_positive"])
        realised = float(r["fp_steps"]) / n_normal if n_normal else float("nan")
        lines.append(f"| {r['dataset'].upper()} | {fmt(r['target_fpr'])} | {fmt(realised)} |")
    lines += [
        "",
        "This is recorded as a W1 finding and a W2 diagnostic. It was **not** used to change the",
        "frozen protocol, and no threshold was tuned on test data.",
        "",
        "## Baseline interface verification",
        "",
        f"- registry entries: {len(iface.get('checks', []))}",
        f"- PASS: {sum(1 for c in iface.get('checks', []) if c.get('status') == 'PASS')}",
        "",
        "| baseline | device | online (declared / measured) | prefix invariance | future perturbation |",
        "|---|---|---|---|---|",
    ]
    for c in iface.get("checks", []):
        lines.append(
            f"| {c['baseline']} | {c.get('device_used', '—')} | "
            f"{c.get('online_capable_declared')} / {c.get('online_capable_measured')} | "
            f"{c.get('prefix_invariance')} | {c.get('future_perturbation_past_unchanged')} |"
        )
    if sweep:
        lines += [
            "",
            "## Operating-point sweep",
            "",
            "| dataset | target FPR | AUROC | AUPRC | F1 | event recall | FAR / 10k normal |",
            "|---|---|---|---|---|---|---|",
        ]
        for r in sweep:
            lines.append(
                f"| {r['dataset'].upper()} | {fmt(r['target_fpr'])} | {fmt(r['auroc'])} | "
                f"{fmt(r['auprc_ap'])} | {fmt(r['f1'])} | {fmt(r['event_recall'], 3)} | "
                f"{fmt(r['far_per_10k_normal'], 1)} |"
            )
    lines.append("")
    SMOKE_MD.write_text("\n".join(lines), encoding="utf-8")
    print(json.dumps({"out": str(SMOKE_MD), "rows": len(rows), "sweep_rows": len(sweep)}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
