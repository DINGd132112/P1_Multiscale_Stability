# BASELINE PROTOCOL

**Version:** `p1-baselines-v1.0`
**Bound to:** `docs/DATA_PROTOCOL.md` (`p1-data-v1.0`), `docs/PREREGISTRATION.md`

This document fixes how baseline detectors are implemented, configured, trained, calibrated,
scored and logged, so that every comparison in W2+ is apples-to-apples.

---

## 1. Registered baselines (W1 scope)

| name | family | class | training | GPU | online | continuous score |
|---|---|---|---|---|---|---|
| `ae` | deep learning, reconstruction | `AutoEncoderBaseline` | yes | yes | yes | yes |
| `lstm_pred` | deep learning, forecasting | `LSTMPredictorBaseline` | yes | yes | yes | yes |
| `var` | classical statistical | `VARBaseline` | least squares | no | yes | yes |
| `statistical` | classical statistical | `StatisticalBaseline` (robust z / EWMA) | statistics only | no | yes | yes |
| `graph_residual` | graph anomaly detection (static) | `GraphResidualBaseline` | correlation estimate | no | yes | yes |
| `pypots` | PyPOTS imputation reconstruction | `PyPOTSAdapter` | yes | yes | **no** | yes |

Registry: `src/baselines/registry.py`. Configs: `configs/baselines/*.yaml`.

## 2. Unified interface

```python
model = build_baseline(name, config, device="cuda", seed=42)
model.fit(X_fit)           # Fit block only
scores = model.score(X)    # (T,) float, higher = more anomalous, causal for causal models
model.save(path); model.load(path)
model.describe()           # flags: requires_training, supports_gpu, online_capable, ...
```

Guarantees enforced by `tests/test_baselines.py`:

* output shape `(T,)`, all finite, non-degenerate;
* `score` uses no future rows (prefix invariance + future perturbation probes);
* deterministic families produce identical scores regardless of the seed;
* save/load round-trip reproduces scores exactly.

## 3. Fairness rules for W2+

1. **Same data, same rows.** All methods see identical Fit/Val/Calib/Test arrays produced by the
   frozen protocol; preprocessing is identical (it is part of the data bundle, not the model).
2. **Same calibration.** Every method's threshold is calibrated on the same Calib block at the
   same target FPR. No method may use test labels for thresholds.
3. **Same training budget policy.** Neural methods: fixed epoch budget and batch size per
   dataset size, early stopping on Val only. Any method-specific search must be documented and
   its budget reported (wall-clock and epochs), so a strong result cannot come from a larger
   budget.
4. **No per-method preprocessing.** A method that needs special input (e.g. a different scaling)
   must implement it inside the model after receiving the standard bundle, and the deviation is
   logged.
5. **Seeds.** Neural: 42–46, report median and spread. Deterministic: one run, no invented
   variance.
6. **Failure handling.** A crash/failure is logged in `results/logs/failure_log.csv`
   (append-only) with the traceback; it is never silently dropped. A method that fails on a
   dataset is reported as failing, not omitted.
7. **Reference selection uses Val only.** The "strongest baseline" used for effect-size
   statements is chosen on Val (`docs/PREREGISTRATION.md` §0.4).

## 4. Threshold calibration and operating points

* Threshold = `quantile(Calib scores, 1 − target_fpr, method="higher")`.
* Pre-registered target FPRs: `{0.001, 0.005, 0.01, 0.02, 0.05}`; the **primary** operating point
  for reporting is `0.01`.
* Report **both** the target and the realised test-normal alarm rate. At W1 the realised rate
  differs materially from the target on SWaT and PSM (see `docs/DATA_PROTOCOL.md` §4); this is a
  first-class reported number, not a footnote.
* No threshold may be selected using test labels. Selecting the best test F1 is prohibited.

## 5. Output format (uniform for every method)

One row per (dataset, baseline, seed, operating point) written to
`results/tables/*.csv` with the schema in `src/evaluation/report.py::RESULT_COLUMNS`:

`dataset, baseline, seed, split, target_fpr, threshold, auroc, auprc_ap, auprc_trapz,
precision, recall, f1, event_recall, n_events, n_detected, mean_first_detection_delay,
median_first_detection_delay, far_per_10k_normal, fp_steps, n_alarm_events, fp_alarm_events,
realized_calibration_fpr, n_steps, n_positive, anomaly_rate`

Plus per-run artefacts (`RunContext`): `run.json` (config + hashes + git commit),
`status.json`, `scores.npz` (calib + test raw scores), `metrics.json`.

**Raw scores are always stored**, so every metric can be recomputed independently
(`scripts/w1_recompute_metrics.py`).

## 6. Leakage guards (automatic)

* Preprocessing statistics fitted on Fit only (`src/data/scaling.py`).
* Labels never passed to any model (`fit`/`score` signatures take features only).
* Threshold from Calib only (`src/evaluation/calibration.py`).
* Causality probes on every registered baseline (prefix + future perturbation), executed by
  `scripts/w1_smoke_baselines.py` and stored in `results/audit/w1_baseline_interface.json`.
* Cache keys bind prepared arrays to raw SHA-256 + config.

## 7. Known limitations of the W1 baseline set (reported, not hidden)

| baseline | limitation | evidence |
|---|---|---|
| `pypots` | PyPOTS 1.5 `anomaly_detection.*` wrappers return **binary** decisions only; the adapter therefore scores with the underlying imputation model's reconstruction error. Window reconstruction is **not strictly online** (`online_capable=False`). | `results/audit/w1_baseline_interface.json` — prefix and future probes fail exactly as predicted |
| `var` | Heavy-tailed score on out-of-support transients: MSL test values exceed the training range by orders of magnitude, so residual energy is capped at `1e6` (`score_cap`). Truncated-SVD least squares is used to avoid explosive coefficients. | `data/manifests/quality_report.json` (MSL test max 258.1 vs train max 4.16) |
| `graph_residual` | Static correlation graph only (top-k neighbours from Fit). Dynamic/learned graphs belong to H3 and are not implemented at W1. | `configs/baselines/graph_residual.yaml` |
| `statistical` | Univariate marginal control chart; deliberately simple as a lower-bound reference. | `src/baselines/statistical.py` |
| `ae`, `lstm_pred` | Deliberately small capacity at W1 (interface verification), not tuned for performance. | `configs/smoke.yaml` |

## 8. Adding a new baseline (W2+)

1. Subclass `BaseBaseline`, implement `fit`/`score` (and `_save_payload`/`_load_payload`).
2. Declare `supports_gpu`, `online_capable`, `requires_training` truthfully.
3. Register the class in `src/baselines/registry.py`.
4. Add `configs/baselines/<name>.yaml`.
5. The interface/causality tests in `tests/test_baselines.py` must pass (extend the parametrised
   list).
6. Run the interface verification and record the result before starting any full experiment.
