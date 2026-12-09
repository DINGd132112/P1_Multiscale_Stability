"""Render markdown summary tables for the PREREG-06 documents."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

PREREG = ROOT / "results/prereg06"
DATASETS = ["swat", "psm", "msl"]


def main() -> int:
    tables = json.loads((PREREG / "tables.json").read_text(encoding="utf-8"))
    rows = tables["rows"]
    by = {(r["dataset"], r["group"]): r for r in rows}
    lines = ["# PREREG-06 训练阶段汇总表", ""]

    def fmt(v, nd=4):
        if v is None:
            return "—"
        if isinstance(v, float):
            return f"{v:.{nd}f}"
        return str(v)

    lines += ["## 表 1：Val 无标签诊断（均值 / KS / α=0.01 超限率）", "",
              "| 组 | " + " | ".join(d.upper() for d in DATASETS) + " |",
              "|---|" + "---|" * len(DATASETS)]
    for g in tables["groups"]:
        cells = []
        for d in DATASETS:
            r = by.get((d, g))
            if not r:
                cells.append("—")
                continue
            cells.append(f"{fmt(r['val_mean'])} / {fmt(r['ks_calib_val'], 3)} / "
                         f"{fmt(r['val_exceedance_alpha_0.01'], 4)}")
        lines.append(f"| {g} | " + " | ".join(cells) + " |")

    lines += ["", "## 表 2：组间 Val 秩相关（与 B2）", "",
              "| 数据集 | " + " | ".join(["A2", "A_cap", "B1", "D1", "D2", "D3", "D4", "D4p", "E"]) + " |",
              "|---|" + "---|" * 9]
    crosses = tables.get("cross_group_rank_corr_val") or {}
    for d in DATASETS:
        c = crosses.get(d) or {}
        cells = [fmt(c.get(f"B2_vs_{g}", c.get(f"{g}_vs_B2")), 3) for g in
                 ["A2", "A_cap", "B1", "D1", "D2", "D3", "D4", "D4p", "E"]]
        lines.append(f"| {d.upper()} | " + " | ".join(cells) + " |")

    lines += ["", "## 表 3：多尺度（B2 32/128/512 与秩融合）", "",
              "| 数据集 | B2_w32 mean | B2 128 mean | B2_w512 mean | H3 joint KS | H4 joint KS |",
              "|---|---|---|---|---|---|"]
    for d in DATASETS:
        cells = [fmt((by.get((d, "B2_w32")) or {}).get("val_mean")),
                 fmt((by.get((d, "B2")) or {}).get("val_mean")),
                 fmt((by.get((d, "B2_w512")) or {}).get("val_mean")),
                 fmt((by.get((d, "H3_joint_32_512")) or {}).get("ks_calib_val"), 3),
                 fmt((by.get((d, "H4_joint_32_128_512")) or {}).get("ks_calib_val"), 3)]
        lines.append(f"| {d.upper()} | " + " | ".join(cells) + " |")

    lines += ["", "## 表 4：H1 关系稳定性（Fit，5000 次置换 / seed 2027 / 分母 5001）", "",
              "| 数据集 | status | p | 观测 S_H1 | 零分布均值 | q95 | block_len | 秒 |",
              "|---|---|---|---|---|---|---|---|"]
    for h in tables.get("h1") or []:
        lines.append(f"| {h['dataset'].upper()} | {h['status']} | {fmt(h['empirical_p'], 5)} | "
                     f"{fmt(h['observed_stability'])} | {fmt(h['null_mean'])} | "
                     f"{fmt(h['null_q95'])} | {h['block_len']} | {fmt(h['seconds'], 1)} |")
    if not (tables.get("h1") or []):
        lines.append("| （H1 运行中，完成后由 build_prereg06_tables.py 重建） | — | — | — | — | — | — | — |")

    out = PREREG / "summary_tables.md"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
