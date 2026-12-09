"""Unit tests for the W1.7-R independent review code.

The review is deliberately separate from the W1.7 audit code, so its statistics are re-tested
here: rank/Spearman against scipy, tie handling, the exact sign test, ESS on a known AR(1)
process, cluster-bootstrap determinism, and the small classifiers used by R3/R4.
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pytest

REVIEW = Path(__file__).resolve().parents[1] / "reports" / "w1_7_review" / "scripts"
sys.path.insert(0, str(REVIEW))

import review_common as rc  # noqa: E402


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, REVIEW / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ------------------------------------------------------------------ statistics
def test_rankdata_matches_scipy_on_ties():
    from scipy.stats import rankdata as sp_rank
    x = np.array([3.0, 1.0, 3.0, 2.0, 3.0, 5.0])
    assert np.allclose(rc.rankdata(x), sp_rank(x))


def test_spearman_matches_scipy():
    rng = np.random.default_rng(0)
    x = rng.normal(size=200)
    y = 0.6 * x + rng.normal(size=200)
    a = rc.spearman(x, y)
    b = rc.spearman_scipy(x, y)
    assert a["rho"] == pytest.approx(b["rho"], abs=1e-10)
    assert a["n"] == b["n"] == 200


def test_spearman_handles_all_ties_in_y():
    x = np.arange(50, dtype=float)
    y = np.ones(50)
    out = rc.spearman(x, y)
    assert np.isnan(out["rho"]) or abs(out["rho"]) < 1e-9


def test_spearman_drops_non_finite_pairs():
    x = np.array([1.0, 2.0, np.nan, 4.0, 5.0])
    y = np.array([1.0, 2.0, 3.0, np.nan, 5.0])
    out = rc.spearman(x, y)
    assert out["n"] == 3


def test_pearson_zero_variance_is_nan():
    assert np.isnan(rc.pearson(np.ones(5), np.arange(5.0)))


def test_ess_ips_ar1_matches_theory():
    rng = np.random.default_rng(1)
    n, rho = 20000, 0.5
    eps = rng.normal(size=n)
    x = np.empty(n)
    x[0] = eps[0]
    for t in range(1, n):
        x[t] = rho * x[t - 1] + eps[t]
    mod = _load("analyze_run_dependence")
    ess = mod.ess_ips(x)
    theory = n * (1 - rho) / (1 + rho)
    assert ess == pytest.approx(theory, rel=0.3)


def test_ess_ips_iid_close_to_n():
    rng = np.random.default_rng(2)
    mod = _load("analyze_run_dependence")
    ess = mod.ess_ips(rng.normal(size=5000))
    assert 0.6 * 5000 < ess < 1.6 * 5000


def test_exact_binom_two_sided_known_values():
    mod = _load("analyze_run_dependence")
    assert mod.exact_binom_two_sided(5, 5) == pytest.approx(2 / 32)
    assert mod.exact_binom_two_sided(0, 5) == pytest.approx(2 / 32)
    assert mod.exact_binom_two_sided(3, 6) == pytest.approx(1.0)


def test_cluster_bootstrap_positive_relationship():
    import pandas as pd

    rng = np.random.default_rng(3)
    rows = []
    for c in range(6):
        base = c * 1.0
        for _ in range(20):
            q = base + rng.normal(scale=0.5)
            f = 0.3 * q + 0.2 * base + rng.normal(scale=0.4)
            rows.append({"q99_ratio": q, "test_fpr": f, "cluster": f"c{c}"})
    df = pd.DataFrame(rows)
    out = rc.cluster_bootstrap_rho(df, "cluster", n_reps=300, seed=7)
    assert out["estimable"] is True
    assert out["n_clusters"] == 6
    # percentile CI of a near-boundary statistic need not strictly bracket the point estimate
    assert out["ci_low"] - 1e-2 <= out["point_rho"] <= out["ci_high"] + 1e-2
    assert out["ci_high"] > out["ci_low"]
    assert out["point_rho"] > 0.3
    # determinism
    again = rc.cluster_bootstrap_rho(df, "cluster", n_reps=300, seed=7)
    assert out["ci_low"] == again["ci_low"]


def test_cluster_bootstrap_refuses_too_few_clusters():
    import pandas as pd

    df = pd.DataFrame([{"q99_ratio": 1.0, "test_fpr": 0.01, "cluster": "a"},
                       {"q99_ratio": 2.0, "test_fpr": 0.02, "cluster": "b"}])
    out = rc.cluster_bootstrap_rho(df, "cluster")
    assert out["estimable"] is False


# ------------------------------------------------------------------ small helpers
def test_json_safe_handles_numpy_and_nan():
    out = rc.json_safe({"a": np.float64(np.nan), "b": np.array([1, 2]), "c": np.int64(3)})
    assert out["a"] is None
    assert out["b"] == [1, 2]
    assert out["c"] == 3
    json.dumps(out)  # must be serialisable


def test_md_table_renders():
    t = rc.md_table(["a", "b"], [[1, 2], [3, 4]])
    assert t.startswith("| a | b |")
    assert "| 3 | 4 |" in t


# ------------------------------------------------------------------ R3/R4 classifiers
def test_r3_float32_ulp_scale_monotone():
    mod = _load("audit_prefix_numerics")
    assert mod.float32_ulp_scale(1.0) > mod.float32_ulp_scale(0.01) > 0


def test_r4_failure_classifier_memory_train_vs_score():
    mod = _load("reconcile_run_index")
    cls, _ = mod.classify_failure(
        "Unable to allocate 143. MiB for an array with shape (15000, 100, 25)", True)
    assert cls == "TRAIN_FAILED"
    cls2, _ = mod.classify_failure(
        "Unable to allocate 81.6 MiB for an array with shape (25, 427617)", True)
    assert cls2 == "SCORE_FAILED"


def test_r4_failure_classifier_other_cases():
    mod = _load("reconcile_run_index")
    assert mod.classify_failure("KeyboardInterrupt", True)[0] == "INTERRUPTED"
    assert mod.classify_failure("", True)[0] == "UNKNOWN"
    assert mod.classify_failure("some unexpected error", True)[0] == "UNKNOWN"


def test_independent_threshold_recompute_matches_one_stored_run():
    """R1's core claim, exercised on one real run: np.quantile of the stored calibration
    scores reproduces the stored threshold exactly."""
    from review_common import FB_SCORES

    p = FB_SCORES / "B01a_global_zscore" / "msl" / "seed42.npz"
    if not p.is_file():
        pytest.skip("stored run not available")
    z = np.load(p)
    calib = np.asarray(z["calibration_scores"], dtype=np.float64)
    keys = [str(k) for k in z["threshold_keys"]]
    thresholds = np.asarray(z["thresholds"], dtype=np.float64)
    idx = keys.index("0.01")
    assert float(np.quantile(calib, 0.99, method="linear")) == pytest.approx(
        float(thresholds[idx]), abs=1e-12)
