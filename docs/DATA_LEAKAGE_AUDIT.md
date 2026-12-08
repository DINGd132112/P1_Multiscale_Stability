# DATA LEAKAGE AUDIT

**Scope:** every vector by which information from the test split could influence a model, a
threshold, a transform or a reported metric.
**Verdict:** no test-label leakage found. Residual risks are stated explicitly (§6).

Evidence paths are relative to the project root `D:/第三篇论文/P1_Multiscale_Stability/`.

---

## 1. Label leakage

| vector | check | result |
|---|---|---|
| labels as model input | `fit(X_fit)` and `score(X)` take features only; no signature accepts labels | SAFE — `src/baselines/base.py` |
| labels as training target | all W1 baselines are unsupervised (no label argument) | SAFE |
| labels for preprocessing | preprocessing receives only `X_fit` | SAFE — `src/data/scaling.py` |
| labels for feature screening | no screening exists at W1 (`DATA_PROTOCOL.md` §7) | SAFE |
| labels for threshold selection | threshold is the `1 − fpr` quantile of **Calib** scores | SAFE — `src/evaluation/calibration.py` |
| labels for model selection | Val block is unlabelled; reference selection uses Fit/Val only (`PREREGISTRATION.md` §0.4) | SAFE |
| test labels read at all during modelling | only `src/evaluation/*` and the recomputation script read `y_test`, after scores are computed | SAFE |

Unit evidence: `tests/test_calibration.py` (threshold depends only on calibration scores),
`tests/test_baselines.py::test_interface_contract`.

## 2. Future-information leakage (online constraint)

| vector | check | result |
|---|---|---|
| imputation using future values | causal forward-fill only; leading gaps use the **Fit median** | SAFE — `tests/test_scaling.py::test_forward_fill_uses_past_only` |
| standardisation using test statistics | `mean`/`scale` fitted on Fit only | SAFE — `tests/test_scaling.py::test_standardiser_train_only_statistics` |
| window models reading future rows | trailing windows / strictly-past history windows | SAFE — `tests/test_baselines.py` |
| empirical leak in practice | prefix invariance + future perturbation probes on every baseline | 5/6 pass; PyPOTS fails and is flagged non-online (see §4) |

## 3. Split-boundary leakage

| vector | check | result |
|---|---|---|
| shuffling before splitting | splits are contiguous ranges, built before any transformation | SAFE — `src/data/splits.py`, `tests/test_splits.py` |
| overlap between Fit/Val/Calib | ranges are half-open and ordered; `assert_disjoint_and_ordered` | SAFE |
| change of the official test boundary | test split is the official one, unmodified | SAFE |
| train/test exact-row overlap | measured: SWaT 1 row, PSM 1 row, MSL 39,716 rows (all columns) | see §5 — MSL is low-entropy, not contaminated |
| cache reuse after a protocol change | cache key binds raw SHA-256 + preprocessing config + fractions | SAFE — `src/data/dataset.py` |

## 4. Model-specific leakage findings

**PyPOTS adapter (material finding).** PyPOTS 1.5 `anomaly_detection.*` wrappers accept a test
set and return binary decisions computed with an internal threshold that is *transductive* (it
depends on the test batch). Two consequences:

1. the wrapper output cannot be used for AUROC/AUPRC, so the adapter scores with the underlying
   imputation model's reconstruction error;
2. window reconstruction is not strictly online — the probes fail exactly as expected.

Resolution: the adapter is registered with `online_capable = False`, the flag is stored in every
result row, and the probe outcomes are recorded in
`results/audit/w1_baseline_interface.json`. It must not be used for online claims, and its
thresholds are never taken from the wrapper's internal decision.

**Graph residual baseline.** The graph and residual variances are estimated on the Fit block
only; the score at step `t` depends only on `x_t`. Safe.

**VAR baseline.** Coefficients are estimated on Fit only with truncated-SVD least squares. The
score is a function of the current and lagged rows only. Safe.

## 5. Train/test overlap interpretation (MSL)

| dataset | test rows identical to a train row (all columns) | (non-constant columns) | duplicate rows *within* train |
|---|---:|---:|---:|
| SWaT | 1 | 1 | 9,649 (1.9 %) |
| PSM | 1 | 1 | 0 |
| MSL | 39,716 (53.9 %) | 39,716 (53.9 %) | 41,318 (70.9 %) |

MSL duplicates are equally dense *inside* the training split, and 22 of its 55 columns are
constant in train. The overlap is therefore a low-entropy property of the telemetry, not a sign
that test rows were copied into train. It is reported so that a reviewer can see it rather than
discover it.

Temporal disjointness of the official boundary cannot be verified because no timestamps are
distributed (`DATA_PROTOCOL.md` §2, §12).

## 6. Residual risks (must be carried forward)

1. **Calib is assumed normal** — it has no labels. If the Calib tail contained anomalies, the
   threshold would be biased. Reported as a risk; not verifiable without labels.
2. **No timestamps** — the temporal order of train vs test rests on the official release.
3. **Transductive thresholds in third-party wrappers** (PyPOTS) — mitigated by not using them.
4. **Test set used for diagnostics** — after the smoke run, the calibration-transfer numbers were
   inspected. No protocol, threshold, hyper-parameter or feature decision was changed as a
   result; the observation was recorded as a W2 diagnostic only. This is the narrowest possible
   exposure and is disclosed here.

## 7. Reproduce the audit

```powershell
python -m pytest tests -o addopts="" --tb=short
python scripts\w1_smoke_baselines.py     # writes results/audit/w1_baseline_interface.json
python scripts\w1_audit.py               # writes data/manifests/quality_report.json
```
