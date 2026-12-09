# W1.7-R2 — Cluster-dependence and sensitivity audit of the 430-run correlation

**Question.** W1.7 reports Spearman rho = 0.907 (p ~ 7e-163) between the score q99 ratio and
the realised test FPR over 430 runs. Are those 430 runs independent statistical units, and
does the relationship survive controlling for dataset and detector?

**Answer (short).** No, the p-value is not a valid inference; the correlation does survive
within-dataset and within-detector stratification, but **a large part of its magnitude is
mechanically induced** by the shared construction of the two quantities. It should be read as
a consistency check, not as independent evidence of a dose-response mechanism.

---

## 1. Run hierarchy (rebuilt from authoritative records, not from W1.7 tables)

- runs: **430**; datasets: 5; detectors: 26; families: 9
- runs per dataset: msl: 86, psm: 86, smap: 86, swat: 86, wadi: 86
- seeds present: [42, 43, 44, 45, 46]
- execution status from `runs_index.jsonl` matched by config_hash: ok: 430
- runs whose config_hash matches exactly one index record: 429; more than one: 1; none: 0

The protocol fields are **not** guessed: every run has 10 % of the official train as
calibration (verified from the stored array length) and uses the official test split.
Detector family comes from `detector_info.family` inside each run record.

## 2. Descriptive recomputation

| check | value |
|---|---|
| n runs | 430 |
| missing q99_ratio / test_fpr | 0 / 0 |
| tied q99 values (to 1e-12) | 4 |
| Spearman (in-house rank implementation) | 0.907040 |
| Spearman (scipy) | 0.907040 |
| t-approximation p (both) | 0 / 6.93e-163 |

Agreement with W1.7 (0.90704): **True**.
Ties are negligible; scipy and the in-house implementation agree to machine precision.

**The p-value is not usable as stated:** it assumes 430 independent observations. The
cluster analyses below show that the effective number of independent units is far smaller.

## 3. Stratified correlation (does the relationship survive?)

### 3.1 By dataset

| dataset | n | Spearman rho | Pearson | bootstrap 95% CI | positive pairs |
|---|---|---|---|---|---|
| msl | 86 | 0.511 | 0.5072 | [0.2827, 0.6758] | 66 |
| psm | 86 | 0.8723 | 0.9146 | [0.7713, 0.9363] | 80 |
| smap | 86 | 0.5272 | -0.003217 | [0.3479, 0.6689] | 61 |
| swat | 86 | 0.8473 | 0.1751 | [0.7651, 0.9006] | 70 |
| wadi | 86 | 0.7114 | 0.3527 | [0.5214, 0.8462] | 64 |

All 5/5 within-dataset
correlations are positive; exact sign test p = 0.0625.

### 3.2 By detector family (coarse)

| family | n | Spearman rho | 95% CI |
|---|---|---|---|
| neural_reconstruction | 200 | 0.9253 | [0.8995, 0.9409] |
| neural_forecasting | 100 | 0.9291 | [0.8865, 0.9559] |
| statistical | 55 | 0.7883 | [0.6451, 0.8808] |
| neural_graph | 50 | 0.9163 | [0.807, 0.9625] |
| neural_other | 25 | 0.9346 | [0.8094, 0.9776] |

### 3.3 By exact model family and by seed

| exact family | n | rho |
|---|---|---|
| forecasting_imputation | 100 | 0.9291 |
| imputation_reconstruction | 100 | 0.9219 |
| reconstruction | 75 | 0.9063 |
| classical | 45 | 0.8309 |
| contrastive | 25 | 0.9346 |
| graph_forecasting | 25 | 0.9723 |
| graph_forecasting_reconstruction | 25 | 0.8694 |
| reconstruction+adversarial | 25 | 0.98 |
| ml | 10 | 0.8061 |

| seed | n | rho |
|---|---|---|
| 42 | 130 | 0.8606 |
| 43 | 75 | 0.9481 |
| 44 | 75 | 0.9039 |
| 45 | 75 | 0.9217 |
| 46 | 75 | 0.9185 |

### 3.4 Within-dataset rank transformation (controls dataset composition)

Spearman on within-dataset ranks = **0.6938** (Pearson 0.6939, n = 430).
So the relationship is not merely 'SWaT has high FPR and high q99 ratio'; it holds across runs
inside each dataset.

## 4. Cluster resampling

| resampling unit | clusters | rho | 95% CI | sd | share of draws > 0 |
|---|---|---|---|---|---|
| dataset | 5 | 0.907 | [0.7666, 0.9235] | 0.04414 | 1 |
| detector | 26 | 0.907 | [0.8775, 0.9275] | 0.01285 | 1 |
| seed | 5 | 0.907 | [0.8791, 0.9346] | 0.01463 | 1 |
| dataset_x_detector | 130 | 0.907 | [0.7319, 0.935] | 0.05724 | 1 |

**Dataset clustering (5 clusters).** The CI is wide because five clusters is far too few for
an asymptotic guarantee. It is reported as a sensitivity band, not a confidence statement.

**Detector clustering (26 clusters).** Detectors are also not independent: they share code,
families and, within a dataset, exactly the same calibration block and test period.

**Two-way (dataset x detector) pigeonhole bootstrap.** rho = 0.907, CI [0.7319, 0.935].

**Seed clustering** is reported for completeness but is *not* a valid independence unit: seeds
are nested inside (detector, dataset) and share the same data.

## 5. How much of the 430-run variation is dataset-level?

| quantity | ICC by dataset | clusters | effective n |
|---|---|---|---|
| test FPR | 0.595 | 5 | 8 |
| q99 ratio | -0.000283 | 5 | 4e+02 |
| test FPR (by detector) | 0.146 | 26 | 1e+02 |

A high ICC means the 430 runs carry far less than 430 independent observations. The
effective-n column is the number of independent observations implied by the ICC.

## 6. Leave-one-out

| dropped | n remaining | rho | Δrho | still clearly positive |
|---|---|---|---|---|
| dataset=msl | 344 | 0.8828 | -0.0242 | True |
| dataset=psm | 344 | 0.8972 | -0.0098 | True |
| dataset=smap | 344 | 0.9167 | +0.0097 | True |
| dataset=swat | 344 | 0.8783 | -0.0287 | True |
| dataset=wadi | 344 | 0.9142 | +0.0072 | True |

| dropped | n remaining | rho | Δrho | still clearly positive |
|---|---|---|---|---|
| detector=B01a_global_zscore | 425 | 0.9068 | -0.0003 | True |
| detector=B01b_rolling_zscore | 425 | 0.907 | -0.0001 | True |
| detector=B02a_ewma | 425 | 0.9117 | +0.0047 | True |
| detector=B02b_cusum | 425 | 0.9052 | -0.0018 | True |
| detector=B03a_PCA_SPE | 425 | 0.9096 | +0.0026 | True |
| detector=B03b_PCA_T2 | 425 | 0.9074 | +0.0003 | True |
| detector=B04_IsolationForest | 425 | 0.9081 | +0.0011 | True |
| detector=B05_OneClassSVM | 425 | 0.9127 | +0.0056 | True |
| detector=B06_AR_Ridge | 425 | 0.9066 | -0.0005 | True |
| detector=B07_VAR_Ridge | 425 | 0.9112 | +0.0042 | True |
| detector=B08_VAR_Lasso | 425 | 0.9066 | -0.0004 | True |
| detector=M_AnomalyTransformer | 405 | 0.907 | -0.0000 | True |
| detector=M_DCdetector | 405 | 0.9079 | +0.0009 | True |
| detector=M_GDN | 405 | 0.9063 | -0.0008 | True |
| detector=M_MTADGAT | 405 | 0.9084 | +0.0014 | True |
| detector=M_OmniAnomaly | 405 | 0.9054 | -0.0017 | True |
| detector=M_TranAD | 405 | 0.9063 | -0.0008 | True |
| detector=M_USAD | 405 | 0.9068 | -0.0003 | True |
| detector=P_DLinear | 405 | 0.9041 | -0.0029 | True |
| detector=P_ImputeFormer | 405 | 0.8994 | -0.0076 | True |
| detector=P_PatchTST | 405 | 0.9035 | -0.0035 | True |
| detector=P_SAITS | 405 | 0.908 | +0.0009 | True |
| detector=P_TEFN | 405 | 0.9081 | +0.0011 | True |
| detector=P_TimeMixer | 405 | 0.9056 | -0.0015 | True |
| detector=P_TimesNet | 405 | 0.906 | -0.0010 | True |
| detector=P_iTransformer | 405 | 0.905 | -0.0020 | True |

## 7. Mechanical dependence (the key limitation)

Both quantities are functions of the *same* two score distributions:

* `q99_ratio = q99(test-normal) / q99(calibration)`;
* `FPR = P(test-normal >= q99(calibration))`.

A pure upward location shift of the test-normal distribution therefore increases **both** by
construction. Simulating that pure-shift model on the stored calibration vectors:

| quantity | value |
|---|---|
| simulated pairs (run x shift grid) | 2580 |
| shift grid (in calibration IQR units) | [0.0, 0.25, 0.5, 1.0, 2.0, 4.0] |
| Spearman rho under a PURE shift (no other mechanism) | **0.8609** |

This is the important result: a correlation of this size is *expected* from the shared
construction even if the only thing happening is a location shift. The observed 0.907 is
therefore a **consistency check**, not independent evidence of a separate dose-response
mechanism. The independent evidence for the mechanism is the feature-level drift statistics
(W1.7-C) and the bootstrap-SE analysis (W1.7-D), which use different quantities.

## 8. What is and is not established

| statement | status |
|---|---|
| the correlation reproduces exactly | **established** (two implementations agree; matches W1.7) |
| the correlation holds within every dataset | **established** (5/5 positive; sign-test p = 0.062) |
| the correlation holds across detector families | **supported** (see §3.2; not uniform) |
| the correlation is significant at p ~ 1e-163 | **NOT established** — the p-value assumes 430 independent units and is invalid here |
| the correlation proves a causal dose-response mechanism | **NOT established** — largely mechanical (rho floor 0.861) |
| the FPR failure is due to a real distribution shift | **supported by independent evidence** (feature-level drift + 7-12 bootstrap SE threshold gaps), not by this correlation |

## 9. R2 verdict

**PASS_WITH_LIMITATIONS.** The 0.907 correlation is reproducible and survives stratification,
but W1.7's presentation of it with p ~ 7e-163 overstates the inferential content. The correct
reading is: *the test-normal score tail is higher than the calibration tail, and for these
datasets that is associated with a higher realised FPR*. This is consistent with the
shift explanation but is not independent confirmation of it.
