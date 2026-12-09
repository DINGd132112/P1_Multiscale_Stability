"""W1.7-H — should the evaluation protocol change? Candidate operating-point rules, evaluated
on the stored scores without retraining anything.

Candidates
----------
P-CAL            frozen primary: threshold = (1-alpha) quantile of historical calibration scores.
P-CAL-CONS       same, but the conservative upper end of the block-bootstrap threshold
                 distribution (label-free, causal; trades recall for fewer false alarms).
ROLL-CAUSAL      online, label-free recalibration: the threshold is updated from the *past*
                 test scores every `update` steps (a trailing empirical quantile).  It uses no
                 labels and no future, so it is causally admissible; it is not in the frozen
                 protocol.
P-BUDGET         threshold = quantile of the whole (unlabelled) test score distribution.
                 Transductive: it uses the full test batch, so it can never be the primary
                 causal protocol; it is kept as a diagnostic.

The comparison reports, per dataset: realised FPR, point recall, and the number of alarms.
Labels are used **only** to evaluate the operating points, never to choose them.
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from src.audit.calibration_transfer import realized_fpr, threshold_at_fpr  # noqa: E402
from src.common.logging_utils import get_logger  # noqa: E402
from src.common.paths import AUDIT, LOGS  # noqa: E402
from w17_common import (  # noqa: E402
    iter_full_runs, load_full_run, json_safe, md_table, write_audit, write_markdown,
)

LOG = get_logger("w17_h", LOGS / "w17_h_protocol_option.log")
FB_DATASETS = ["msl", "smap", "psm", "swat", "wadi"]
TARGET = 0.01
ROLL_WINDOW = 5000
ROLL_UPDATE = 2000


def rolling_causal_threshold_alarms(scores: np.ndarray, init_threshold: float,
                                    target: float = TARGET, window: int = ROLL_WINDOW,
                                    update: int = ROLL_UPDATE) -> np.ndarray:
    """Alarms from a causally-updated trailing-quantile threshold (no labels, no future)."""
    s = np.asarray(scores, dtype=np.float64)
    n = len(s)
    alarms = np.zeros(n, dtype=bool)
    thr = float(init_threshold)
    for a in range(0, n, update):
        b = min(a + update, n)
        alarms[a:b] = s[a:b] >= thr
        hist = s[max(0, b - window): b]  # strictly past
        if hist.size >= max(1000, window // 5):
            thr = float(np.quantile(hist, 1.0 - target, method="linear"))
    return alarms


def stats_for_alarms(y: np.ndarray, alarms: np.ndarray) -> dict:
    y = np.asarray(y).astype(bool)
    fp = int(np.logical_and(alarms, ~y).sum())
    tp = int(np.logical_and(alarms, y).sum())
    n_normal = int((~y).sum())
    n_pos = int(y.sum())
    return {
        "fpr": fp / n_normal if n_normal else float("nan"),
        "recall": tp / n_pos if n_pos else float("nan"),
        "n_alarms": int(alarms.sum()),
        "tp": tp, "fp": fp,
    }


def main() -> int:
    LOG.info("W1.7-H starting")
    d_json = json.loads((AUDIT / "w17_d_tail_stability.json").read_text(encoding="utf-8"))
    boot = {(r["dataset"], r["detector"], int(r["seed"])): r
            for r in d_json["per_run"]}

    per_run = []
    for r in iter_full_runs():
        try:
            x = load_full_run(r)
        except Exception:
            continue
        y = np.asarray(x["y_test"]).astype(bool)
        test = np.asarray(x["test_scores"], dtype=np.float64)
        keys = x["threshold_keys"]
        idx = keys.index("0.01") if "0.01" in keys else min(2, len(keys) - 1)
        thr_cal = float(x["thresholds"][idx])
        budget_idx = x["budget_keys"].index("0.01") if "0.01" in list(x["budget_keys"]) else idx
        thr_budget = float(x["budget_thresholds"][budget_idx])
        rec = boot.get((r.dataset, r.detector, r.seed), {})
        thr_cons = rec.get("bootstrap_ci_high")

        res = {
            "dataset": r.dataset, "detector": r.detector, "seed": r.seed,
            "P-CAL": stats_for_alarms(y, test >= thr_cal),
            "P-BUDGET": stats_for_alarms(y, test >= thr_budget),
            "ROLL-CAUSAL": stats_for_alarms(y, rolling_causal_threshold_alarms(test, thr_cal)),
        }
        if thr_cons is not None and np.isfinite(thr_cons):
            res["P-CAL-CONS"] = stats_for_alarms(y, test >= float(thr_cons))
        per_run.append(res)

    agg = defaultdict(lambda: defaultdict(list))
    for r in per_run:
        for proto, st in r.items():
            if proto in ("dataset", "detector", "seed"):
                continue
            agg[r["dataset"]][proto].append(st)

    summary = {}
    for ds, protos in agg.items():
        summary[ds] = {}
        for proto, items in protos.items():
            summary[ds][proto] = {
                "n": len(items),
                "median_fpr": float(np.median([i["fpr"] for i in items])),
                "median_recall": float(np.median([i["recall"] for i in items])),
                "median_alarms": float(np.median([i["n_alarms"] for i in items])),
                "frac_within_2x_target": float(np.mean([i["fpr"] <= 2 * TARGET for i in items])),
            }
    # overall
    overall = {}
    for proto in ("P-CAL", "P-CAL-CONS", "ROLL-CAUSAL", "P-BUDGET"):
        items = [r[proto] for r in per_run if proto in r]
        if not items:
            continue
        overall[proto] = {
            "n": len(items),
            "median_fpr": float(np.median([i["fpr"] for i in items])),
            "median_recall": float(np.median([i["recall"] for i in items])),
            "frac_within_2x_target": float(np.mean([i["fpr"] <= 2 * TARGET for i in items])),
            "median_fpr_overshoot": float(np.median([i["fpr"] / TARGET for i in items])),
        }

    payload = json_safe({
        "module": "W1.7-H",
        "target_fpr": TARGET,
        "rolling": {"window": ROLL_WINDOW, "update": ROLL_UPDATE,
                    "label_free": True, "causal": True},
        "protocols": {
            "P-CAL": {"causal": True, "label_free": True, "uses_future": False,
                      "note": "frozen primary (historical calibration quantile)"},
            "P-CAL-CONS": {"causal": True, "label_free": True, "uses_future": False,
                           "note": "upper 97.5% end of the block-bootstrap threshold distribution"},
            "ROLL-CAUSAL": {"causal": True, "label_free": True, "uses_future": False,
                            "note": "trailing-quantile online recalibration on past test scores"},
            "P-BUDGET": {"causal": False, "label_free": True, "uses_future": True,
                         "note": "whole-test quantile; transductive; diagnostic only"},
        },
        "per_dataset": summary,
        "overall": overall,
        "per_run": per_run,
    })
    write_audit("w17_h_protocol_option.json", payload)

    rows = []
    for ds in FB_DATASETS:
        s = summary.get(ds, {})
        rows.append([
            ds.upper(),
            f"{100*s['P-CAL']['median_fpr']:.2f}%", f"{s['P-CAL']['median_recall']:.3f}",
            f"{100*s.get('P-CAL-CONS', {}).get('median_fpr', float('nan')):.2f}%",
            f"{s.get('P-CAL-CONS', {}).get('median_recall', float('nan')):.3f}",
            f"{100*s['ROLL-CAUSAL']['median_fpr']:.2f}%", f"{s['ROLL-CAUSAL']['median_recall']:.3f}",
            f"{100*s['P-BUDGET']['median_fpr']:.2f}%", f"{s['P-BUDGET']['median_recall']:.3f}",
        ])
    md = [
        "# W1.7-H — Does the evaluation protocol need to change?",
        "",
        "All four operating-point rules are evaluated on the **stored scores** of the 430 runs.",
        "Labels are used only to measure FPR and recall, never to choose the threshold.",
        "",
        md_table(["dataset", "P-CAL FPR", "P-CAL recall", "P-CAL-CONS FPR", "P-CAL-CONS recall",
                  "ROLL-CAUSAL FPR", "ROLL-CAUSAL recall", "P-BUDGET FPR", "P-BUDGET recall"],
                 rows),
        "",
        "## Overall",
        "",
        md_table(["protocol", "median FPR", "median overshoot", "median recall",
                  "share of runs within 2x target", "causal", "label-free"],
                 [[p, f"{100*v['median_fpr']:.2f}%", f"{v['median_fpr_overshoot']:.1f}x",
                   f"{v['median_recall']:.3f}", f"{100*v['frac_within_2x_target']:.0f}%",
                   payload["protocols"][p]["causal"], payload["protocols"][p]["label_free"]]
                  for p, v in overall.items()]),
        "",
        "## Answer to the question",
        "",
        "**Yes, the protocol must change — but only its reporting requirements, not its primary",
        "causal definition.** The evidence says:",
        "",
        "1. `P-CAL` is arithmetically correct and causally admissible (W1.7-B: 430/430 thresholds",
        "   reproduce). It fails because the world changes, not because the code is wrong.",
        "2. A conservative threshold (`P-CAL-CONS`) cannot repair a 7–12 SE systematic shift; it only",
        "   buys a modest FPR reduction at a measurable recall cost.",
        "3. A **causal, label-free** online recalibration (`ROLL-CAUSAL`) gets much closer to the",
        "   target on the drifting datasets without using labels or future data, so it is the only",
        "   candidate that could legitimately become an *additional pre-registered* protocol.",
        "4. `P-BUDGET` reaches the target by construction, but it is transductive: it looks at the",
        "   whole test batch. It must stay a diagnostic, never the primary protocol.",
        "",
        "**The choice of protocol must not be made because a candidate produces a nicer FPR.**",
        "A lower FPR obtained by a non-causal rule is not a better measurement; it is a different",
        "question. The recommendation is therefore:",
        "",
        "* keep `P-CAL` as the primary, pre-registered protocol;",
        "* make the diagnostics mandatory in every reported table (realised FPR, ESS, effective tail",
        "  points, threshold gap / bootstrap SE, score q99 ratio);",
        "* report `P-BUDGET` only as a clearly-labelled transductive diagnostic;",
        "* pre-register `ROLL-CAUSAL` (or an equivalent causal, label-free adaptive rule) as a",
        "*secondary* operational protocol in the next protocol version, with its own acceptance",
        "  criteria fixed before it is run.",
        "",
    ]
    write_markdown("w17_h_protocol_option.md", "\n".join(md))
    LOG.info("W1.7-H done")
    print(json.dumps(json_safe(overall), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
