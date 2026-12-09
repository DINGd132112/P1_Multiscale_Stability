"""Time-unidirectional split construction (frozen in docs/DATA_PROTOCOL.md).

The official release only provides ``train`` and ``test``.  The official *test* boundary is
never changed.  Inside the official training split we carve three contiguous, strictly
time-ordered blocks:

    Fit        first ``fit_frac``    of the (warm-up-trimmed) official train
    Val        next  ``val_frac``    — model selection only
    Calib      last  ``1-fit-val``   — normal-score calibration only

Order is preserved; no shuffling and no overlap.  ``test`` is the official test split and is
only ever used for final evaluation.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict


class SplitError(ValueError):
    pass


@dataclass(frozen=True)
class SplitIndices:
    """Half-open ``[start, stop)`` row ranges inside the warm-up-trimmed official train."""

    fit: tuple
    val: tuple
    calib: tuple
    n_train_effective: int
    n_test: int
    warmup_drop: int
    split_id: str = ""
    fit_fraction: float = 0.0
    development_fraction: float = 0.0
    calibration_fraction: float = 0.0

    def as_dict(self) -> Dict[str, object]:
        def _d(t):
            return {"start": int(t[0]), "stop": int(t[1]), "n_rows": int(t[1] - t[0])}

        out = {
            "fit": _d(self.fit),
            "val": _d(self.val),
            "calib": _d(self.calib),
            "test": {"start": 0, "stop": int(self.n_test), "n_rows": int(self.n_test),
                     "official_split": True},
            "n_train_effective": int(self.n_train_effective),
            "warmup_drop": int(self.warmup_drop),
            "ordering": ("fit < val < calib < test (strictly time-ordered, no overlap)"
                         if int(self.val[1] - self.val[0]) > 0
                         else "fit <= val <= calib < test (no development split; "
                              "strictly time-ordered, no overlap)"),
        }
        if self.split_id:
            out["split_id"] = self.split_id
            out["fit_fraction"] = self.fit_fraction
            out["development_fraction"] = self.development_fraction
            out["calibration_fraction"] = self.calibration_fraction
        return out

    def slices(self) -> Dict[str, slice]:
        return {
            "fit": slice(*self.fit),
            "val": slice(*self.val),
            "calib": slice(*self.calib),
        }


def build_splits(
    n_train_raw: int,
    n_test: int,
    warmup_drop: int = 0,
    fit_frac: float = 0.6,
    val_frac: float = 0.2,
    min_rows: int = 200,
) -> SplitIndices:
    """LEGACY 60/20/20 builder (historical data-audit protocol; not a Paper 1 formal split).

    Kept only to reproduce the PREREG-06/07 60/20/20 artifacts.  Formal Paper 1 runs must
    use :func:`build_protocol_splits` fed by :func:`src.protocol.protocol_split`.
    """
    if n_train_raw <= 0 or n_test <= 0:
        raise SplitError("row counts must be positive")
    if not (0 < fit_frac < 1) or not (0 < val_frac < 1) or fit_frac + val_frac >= 1:
        raise SplitError(f"invalid fractions fit={fit_frac} val={val_frac}")
    if warmup_drop < 0 or warmup_drop >= n_train_raw:
        raise SplitError(f"invalid warmup_drop={warmup_drop}")

    n_eff = int(n_train_raw) - int(warmup_drop)
    n_fit = int(round(n_eff * fit_frac))
    n_val = int(round(n_eff * val_frac))
    n_calib = n_eff - n_fit - n_val
    if min(n_fit, n_val, n_calib) < min_rows:
        raise SplitError(
            f"split too small: fit={n_fit} val={n_val} calib={n_calib} (min_rows={min_rows})"
        )
    fit = (0, n_fit)
    val = (n_fit, n_fit + n_val)
    calib = (n_fit + n_val, n_eff)
    return SplitIndices(
        fit=fit, val=val, calib=calib,
        n_train_effective=n_eff, n_test=int(n_test), warmup_drop=int(warmup_drop),
    )


def assert_disjoint_and_ordered(split: SplitIndices) -> None:
    ranges = [split.fit, split.val, split.calib]
    for (a0, a1), (b0, b1) in zip(ranges, ranges[1:]):
        if a1 > b0:
            raise SplitError(f"split ranges overlap or are unordered: {(a0, a1)} -> {(b0, b1)}")
    if split.calib[1] != split.n_train_effective:
        raise SplitError("calibration block must end at the last training row")


# ------------------------------------------------------------------ protocol split
def build_protocol_splits(
    n_train_raw: int,
    n_test: int,
    split_definition: Dict[str, object],
    warmup_drop: int = 0,
    min_rows: int = 200,
) -> SplitIndices:
    """Construct the frozen protocol split (FB v1.1 90/10: Fit + Calibration, no Val).

    ``split_definition`` is the dict returned by :func:`src.protocol.protocol_split`; the
    ratios therefore come from the frozen protocol registry, never from a hard-coded
    default.  The rounding rule is the one the historical FB v1.1 baseline implementation
    used: ``n_fit = int(round(fit_fraction * n_effective))`` and the calibration block is
    the remaining rows.  The protocol has no development split, so ``val`` is an empty
    range at the Fit/Calibration boundary.
    """
    fit_fraction = float(split_definition["fit_fraction"])
    calibration_fraction = float(split_definition["calibration_fraction"])
    development_fraction = float(split_definition.get("development_fraction", 0.0))
    split_id = str(split_definition.get("split_id") or "")
    if not split_id:
        raise SplitError("protocol split definition is missing split_id")
    if abs(fit_fraction + calibration_fraction + development_fraction - 1.0) > 1e-9:
        raise SplitError("protocol split fractions must sum to 1")
    if development_fraction < 0 or fit_fraction <= 0 or calibration_fraction <= 0:
        raise SplitError("protocol split fractions must be positive")
    if n_train_raw <= 0 or n_test <= 0:
        raise SplitError("row counts must be positive")
    if warmup_drop < 0 or warmup_drop >= n_train_raw:
        raise SplitError(f"invalid warmup_drop={warmup_drop}")

    n_eff = int(n_train_raw) - int(warmup_drop)
    n_fit = int(round(n_eff * fit_fraction))
    n_dev = int(round(n_eff * development_fraction))
    n_calib = n_eff - n_fit - n_dev
    if n_fit < min_rows or n_calib < min_rows:
        raise SplitError(
            f"protocol split too small: fit={n_fit} calib={n_calib} (min_rows={min_rows})")
    fit = (0, n_fit)
    val = (n_fit, n_fit + n_dev)
    calib = (n_fit + n_dev, n_eff)
    return SplitIndices(
        fit=fit, val=val, calib=calib,
        n_train_effective=n_eff, n_test=int(n_test), warmup_drop=int(warmup_drop),
        split_id=split_id, fit_fraction=fit_fraction,
        development_fraction=development_fraction, calibration_fraction=calibration_fraction,
    )
