"""Training-stage governance (PREREG-06).

Two authorisation layers are kept strictly separate:

* ``protocol.experiment_authorisation`` (NOT_GRANTED) still guards formal experiments and the
  official Test split.  It is never modified here.
* ``configs/training_scope.yaml`` grants only MODEL_DEVELOPMENT / TRAINING_VALIDATION on the
  Fit/Val/Calib splits for this task.

The Test split is not exposed by :func:`training_view`; every attempt to obtain it raises
``TestAccessForbidden``, and every run record carries ``test_accessed=false`` which
:func:`assert_run_is_training_only` verifies.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Optional

import numpy as np
import yaml

from ..protocol import ProtocolError

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SCOPE_PATH = ROOT / "configs" / "training_scope.yaml"

TRAINING_SCOPES = ("MODEL_DEVELOPMENT", "TRAINING_VALIDATION")
FORMAL_SCOPE = "FORMAL_EXPERIMENT"


class TrainingScopeError(ProtocolError):
    """A run tried to use a scope that the training authorisation does not grant."""


class SplitAccessForbidden(ProtocolError):
    """A training run attempted to read the official Test split."""


@dataclass(frozen=True)
class TrainingDatasetView:
    """Fit / Val / Calib only — the Test arrays are never included in this view."""

    name: str
    display_name: str
    X_fit: np.ndarray
    X_val: np.ndarray
    X_calib: np.ndarray
    n_features: int
    test_accessed: bool = False
    meta: Optional[Dict[str, Any]] = None

    def sizes(self) -> Dict[str, int]:
        return {"fit": int(len(self.X_fit)), "val": int(len(self.X_val)),
                "calib": int(len(self.X_calib))}


def load_training_scope(path: Optional[Path] = None) -> Dict[str, Any]:
    p = Path(path or DEFAULT_SCOPE_PATH)
    if not p.is_file():
        raise TrainingScopeError(f"training scope file missing: {p}")
    doc = yaml.safe_load(p.read_text(encoding="utf-8"))
    scope = doc.get("training_authorisation", doc)
    if scope.get("status") != "GRANTED_FOR_TRAINING_VALIDATION":
        raise TrainingScopeError(f"training scope status is {scope.get('status')!r}")
    if scope.get("test_access") is not False:
        raise TrainingScopeError("training scope must keep test_access=false")
    if "FORMAL_EXPERIMENT" not in (scope.get("forbidden_scopes") or []):
        raise TrainingScopeError("FORMAL_EXPERIMENT must stay forbidden in the training scope")
    return scope


def assert_training_scope(scope_name: str, path: Optional[Path] = None) -> Dict[str, Any]:
    scope = load_training_scope(path)
    if scope_name == FORMAL_SCOPE:
        raise TrainingScopeError(
            "FORMAL_EXPERIMENT is not granted by the training scope; formal experiments and the "
            "official Test split remain NOT_GRANTED (G18 still blocked)")
    if scope_name not in (scope.get("allowed_scopes") or []):
        raise TrainingScopeError(
            f"scope {scope_name!r} not in allowed training scopes {scope.get('allowed_scopes')}")
    return scope


def training_view(bundle, scope_name: str = "TRAINING_VALIDATION") -> TrainingDatasetView:
    """Build a view that deliberately excludes ``X_test``/``y_test``."""
    assert_training_scope(scope_name)
    return TrainingDatasetView(
        name=bundle.name,
        display_name=bundle.display_name,
        X_fit=np.asarray(bundle.X_fit),
        X_val=np.asarray(bundle.X_val),
        X_calib=np.asarray(bundle.X_calib),
        n_features=int(bundle.d_in),
        test_accessed=False,
        meta={"split": bundle.split.as_dict(), "columns": list(bundle.columns)},
    )


def request_test_data(*_args, **_kwargs):
    """Any training-stage request for the Test split fails loudly."""
    raise SplitAccessForbidden(
        "the official Test split is not available to training runs (PREREG-06 scope); "
        "formal Test evaluation requires the separate experiment authorisation")


def assert_run_is_training_only(record: Dict[str, Any]) -> None:
    if record.get("test_accessed") is not False:
        raise TrainingScopeError("training run record must have test_accessed=false")
    if record.get("run_scope") not in TRAINING_SCOPES:
        raise TrainingScopeError(f"invalid run_scope {record.get('run_scope')!r}")
    if record.get("experiment_authorisation") != "NOT_GRANTED":
        raise TrainingScopeError("formal experiment_authorisation must remain NOT_GRANTED")
