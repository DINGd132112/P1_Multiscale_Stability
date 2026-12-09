"""Dataset identity specifications for SWaT / PSM / MSL / SMAP / WADI.

Identity is verified from *content* (column-name structure, row counts, label length),
never from the file name alone.

Sampling interval: none of the three local CSV copies contains a timestamp column, so the
sampling interval CANNOT be confirmed from the data.  The documented intervals below come
from the dataset provenance and are recorded as `documented_not_verifiable` in the version
report; the protocol never uses the sampling interval for any computation at W1.
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional

#: Read-only root holding the raw dataset directories.
RAW_ROOT = Path(os.environ.get("P1_RAW_ROOT", r"D:/第三篇论文/data/raw"))


@dataclass(frozen=True)
class DatasetSpec:
    name: str
    display_name: str
    rel_dir: str
    train_file: str
    test_file: str
    label_file: str
    expected_n_features: int
    #: regex every feature column name must match (content-based identity check)
    column_pattern: str
    #: documented sampling interval in seconds (NOT verifiable from the local files)
    documented_sampling_seconds: Optional[int]
    #: documented provenance / release
    provenance: str
    #: rows dropped from the head of the official training split (0 = none)
    warmup_drop_rows: int
    warmup_rationale: str
    #: expected official test row count (used as an identity assertion, not a filter)
    expected_rows: Dict[str, int] = field(default_factory=dict)
    notes: str = ""
    #: column to drop from the feature frame because it is a timestamp (WADI only)
    timestamp_column: Optional[str] = None
    #: when the label is embedded in the official test CSV, its column name (WADI only)
    label_in_test_column: Optional[str] = None
    #: additional non-feature columns to drop after cleaning (empty for the original three)
    drop_columns: tuple = ()

    @property
    def raw_dir(self) -> Path:
        return RAW_ROOT / self.rel_dir

    @property
    def train_path(self) -> Path:
        return self.raw_dir / self.train_file

    @property
    def test_path(self) -> Path:
        return self.raw_dir / self.test_file

    @property
    def label_path(self) -> Path:
        return self.raw_dir / self.label_file

    def matches_columns(self, columns: List[str]) -> bool:
        if len(columns) != self.expected_n_features:
            return False
        pat = re.compile(self.column_pattern)
        return all(bool(pat.match(c)) for c in columns)


SPECS: Dict[str, DatasetSpec] = {
    "swat": DatasetSpec(
        name="swat",
        display_name="SWaT",
        rel_dir="swat",
        train_file="train.csv",
        test_file="test.csv",
        label_file="test_label.csv",
        expected_n_features=51,
        column_pattern=r"^(FIT|LIT|AIT|MV|P|DPIT|UV|PIT)\d{3}$",
        documented_sampling_seconds=1,
        provenance=(
            "iTrust Secure Water Treatment testbed (SUTD, Singapore); 51 physical "
            "sensor/actuator tags; distributed as train/test CSV without timestamps"
        ),
        warmup_drop_rows=21600,
        warmup_rationale=(
            "First 21,600 rows (6 h at the documented 1 s sampling) are plant start-up: a "
            "measured distribution shift versus the rest of the training split is reported in "
            "docs/DATA_QUALITY_AUDIT.md. Dropping them is a documented training-head trim only; "
            "the official test boundary is untouched."
        ),
        expected_rows={"train": 495000, "test": 449919},
        notes=(
            "Some test.csv headers contain leading spaces; normalised by stripping. "
            "ROW-COUNT CORRECTION: a pre-existing local manifest in this workspace recorded "
            "516,600 training rows for SWaT. The distributed file actually contains 495,000 "
            "data rows (verified twice, by block newline count and by chunked pandas read), and "
            "495,000 - 21,600 (the documented warm-up trim) = 473,400, which matches the "
            "previously produced processed arrays. The old manifest therefore conflated the raw "
            "and warm-up-trimmed counts; the corrected value is used here."
        ),
    ),
    "psm": DatasetSpec(
        name="psm",
        display_name="PSM",
        rel_dir="psm",
        train_file="train.csv",
        test_file="test.csv",
        label_file="test_label.csv",
        expected_n_features=25,
        column_pattern=r"^feature_\d+$",
        documented_sampling_seconds=60,
        provenance=(
            "eBay pooled server metrics (PSM, as used in TSAD literature); 25 anonymised "
            "feature_0..feature_24 columns; distributed as train/test CSV without timestamps"
        ),
        warmup_drop_rows=0,
        warmup_rationale="No start-up shift was measured for PSM; no rows are dropped.",
        expected_rows={"train": 132481, "test": 87841},
        notes="Training split contains genuine missing values (natural sensor gaps).",
    ),
    "msl": DatasetSpec(
        name="msl",
        display_name="MSL",
        rel_dir="msl",
        train_file="train.csv",
        test_file="test.csv",
        label_file="test_label.csv",
        expected_n_features=55,
        column_pattern=r"^col_\d+$",
        documented_sampling_seconds=60,
        provenance=(
            "NASA Mars Science Laboratory telemetry distributed via the Telemanom release; "
            "55 anonymised col_0..col_54 columns; distributed as train/test CSV without timestamps"
        ),
        warmup_drop_rows=0,
        warmup_rationale="No start-up shift is claimed for MSL; no rows are dropped.",
        expected_rows={"train": 58317, "test": 73729},
        notes="Test split contains large transients (documented in the quality audit).",
    ),
    "smap": DatasetSpec(
        name="smap",
        display_name="SMAP",
        rel_dir="smap",
        train_file="train.csv",
        test_file="test.csv",
        label_file="test_label.csv",
        expected_n_features=25,
        column_pattern=r"^col_\d+$",
        documented_sampling_seconds=None,
        provenance=(
            "NASA Soil Moisture Active Passive telemetry distributed via the Telemanom "
            "release; 25 anonymised col_0..col_24 channels; train/test CSV without timestamps"
        ),
        warmup_drop_rows=0,
        warmup_rationale="No start-up trim is applied to SMAP in the frozen data protocol.",
        expected_rows={"train": 135183, "test": 427617},
        notes=(
            "The official train split has one constant column (col_16 in the local canonical "
            "metadata); the causal imputer/standardiser keep it constant and the relationship "
            "estimators treat a constant column as zero relationship."
        ),
    ),
    "wadi": DatasetSpec(
        name="wadi",
        display_name="WADI",
        rel_dir="wadi_official/WADI",
        train_file="WADI_train.csv",
        test_file="WADI_test.csv",
        label_file="WADI_test.csv",
        expected_n_features=127,
        column_pattern=r"^[0-9A-Za-z_]+$",
        documented_sampling_seconds=1,
        provenance=(
            "iTrust Water Distribution testbed official 14-day release; 127 sensor/actuator "
            "channels; the official test CSV contains an embedded binary label column and both "
            "files contain a datetime column"
        ),
        warmup_drop_rows=0,
        warmup_rationale="No start-up trim is applied to WADI in the frozen data protocol.",
        expected_rows={"train": 784571, "test": 172803},
        notes=(
            "Missing sensor cells are preserved as NaN and imputed causally (forward fill, then "
            "train median) by the frozen P1 preprocessing; the embedded label column and the "
            "datetime column are dropped from the feature matrix."
        ),
        timestamp_column="datetime",
        label_in_test_column="label",
    ),
}

DATASET_NAMES = ["swat", "psm", "msl", "smap", "wadi"]


def get_spec(name: str) -> DatasetSpec:
    key = name.lower()
    if key not in SPECS:
        raise KeyError(f"unknown dataset {name!r}; known: {sorted(SPECS)}")
    return SPECS[key]
