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

    def as_dict(self) -> Dict[str, object]:
        def _d(t):
            return {"start": int(t[0]), "stop": int(t[1]), "n_rows": int(t[1] - t[0])}

        return {
            "fit": _d(self.fit),
            "val": _d(self.val),
            "calib": _d(self.calib),
            "test": {"start": 0, "stop": int(self.n_test), "n_rows": int(self.n_test),
                     "official_split": True},
            "n_train_effective": int(self.n_train_effective),
            "warmup_drop": int(self.warmup_drop),
            "ordering": "fit < val < calib < test (strictly time-ordered, no overlap)",
        }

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
    """Construct the frozen Fit/Val/Calib ranges inside the official training split."""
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
