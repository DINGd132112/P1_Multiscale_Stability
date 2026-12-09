"""FPR non-inferiority framework (revision v1.2).

AP ranking gains and FPR burden are different claims.  This module implements the *framework* for
the preregistered non-inferiority decision, but the non-inferiority margin itself is **not set
here**: it requires the project owner's application-tolerance decision and must be frozen before
any test result is inspected (`evaluation.fpr_non_inferiority.status =
BLOCKED_PENDING_OWNER_DECISION`).

Candidate margins (all must be reported, none is selected by DeepSeek):

* absolute:  ``FPR_method - FPR_reference <= margin_abs``
* relative:  ``(FPR_method + eps) / (FPR_reference + eps) <= margin_rel``
* burden:    ``(FPR_method - FPR_reference) * 10_000 <= margin_burden`` per 10k normal steps
* block-max: ``max_block_FPR_method - max_block_FPR_reference <= margin_block``

The decision classifier never uses "difference not significant" as evidence of non-inferiority.
"""
from __future__ import annotations

from typing import Dict, Optional

import numpy as np

EPS = 1e-9


def delta_fpr(fpr_method: float, fpr_reference: float) -> float:
    return float(fpr_method) - float(fpr_reference)


def relative_ratio(fpr_method: float, fpr_reference: float) -> float:
    return float((fpr_method + EPS) / (fpr_reference + EPS))


def burden_per_10k(fpr: float) -> float:
    return float(fpr) * 10_000.0


def extra_burden_per_10k(fpr_method: float, fpr_reference: float) -> float:
    return float((fpr_method - fpr_reference) * 10_000.0)


def _block_stats(per_block_fpr):
    vals = [float(v) for v in per_block_fpr if v is not None and np.isfinite(v)]
    if not vals:
        return {"mean": None, "max": None, "n_blocks": 0}
    return {"mean": float(np.mean(vals)), "max": float(np.max(vals)), "n_blocks": len(vals)}


def evaluate_non_inferiority(method: Dict[str, object], reference: Dict[str, object],
                             margin: Optional[Dict[str, float]],
                             identifiability_ok: bool = True) -> Dict[str, object]:
    """Evaluate the preregistered non-inferiority decision.

    ``method`` / ``reference`` need ``fpr`` and optionally ``per_block_fpr``.
    ``margin`` must contain at least one of ``abs``, ``rel``, ``burden``, ``block_max``.
    """
    fpr_m = float(method["fpr"])
    fpr_r = float(reference["fpr"])
    delta = delta_fpr(fpr_m, fpr_r)
    ratio = relative_ratio(fpr_m, fpr_r)
    extra = extra_burden_per_10k(fpr_m, fpr_r)
    bm = _block_stats(method.get("per_block_fpr") or [])
    br = _block_stats(reference.get("per_block_fpr") or [])
    block_delta = (bm["max"] - br["max"]) if (bm["max"] is not None and br["max"] is not None) else None

    result: Dict[str, object] = {
        "fpr_method": fpr_m, "fpr_reference": fpr_r,
        "delta_fpr": delta, "relative_ratio": ratio,
        "burden_method_per_10k": burden_per_10k(fpr_m),
        "burden_reference_per_10k": burden_per_10k(fpr_r),
        "extra_burden_per_10k": extra,
        "block_max_method": bm["max"], "block_max_reference": br["max"],
        "block_max_delta": block_delta,
        "identifiability_ok": bool(identifiability_ok),
        "margin_configured": bool(margin),
    }

    if not margin:
        result.update({"non_inferior": None,
                       "status": "BLOCKED_PENDING_OWNER_DECISION",
                       "reason": "non-inferiority margin not configured; must be frozen before test inspection"})
        return result
    if not identifiability_ok:
        result.update({"non_inferior": None, "status": "NOT_IDENTIFIABLE",
                       "reason": "low-FPR operating point is not identifiable"})
        return result

    checks = {}
    if "abs" in margin:
        checks["abs"] = bool(delta <= float(margin["abs"]))
    if "rel" in margin:
        checks["rel"] = bool(ratio <= float(margin["rel"]))
    if "burden" in margin:
        checks["burden"] = bool(extra <= float(margin["burden"]))
    if "block_max" in margin and block_delta is not None:
        checks["block_max"] = bool(block_delta <= float(margin["block_max"]))
    result["checks"] = checks
    stricter = all(checks.values())
    result["non_inferior"] = stricter
    result["status"] = "PASS" if stricter else "FAIL"
    return result


def classify_decision(ap_supported: bool, non_inferior: Optional[bool]) -> Dict[str, str]:
    """Preregistered joint decision matrix (A–E)."""
    if not ap_supported and non_inferior is None:
        return {"code": "D", "statement": "no AP improvement; FPR non-inferiority not evaluable"}
    if not ap_supported and non_inferior is False:
        return {"code": "D", "statement": "no AP improvement and FPR not non-inferior"}
    if not ap_supported and non_inferior is True:
        return {"code": "C", "statement": "FPR control improved only; H2 relational increment NOT supported"}
    if ap_supported and non_inferior is True:
        return {"code": "A", "statement": "ranking gain with acceptable FPR burden (within frozen margin)"}
    if ap_supported and non_inferior is False:
        return {"code": "B", "statement": "ranking gain but unacceptable FPR cost; no practical detection claim"}
    return {"code": "E", "statement": "non-inferiority not identifiable; must not be reported as PASS"}
