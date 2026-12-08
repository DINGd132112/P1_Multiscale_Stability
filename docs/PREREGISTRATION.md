# PRE-REGISTRATION — H1–H4

**Version:** `p1-pre-v1.0`
**Registered on:** 2026-12-09 (before any H-experiment was run)
**Status:** REGISTERED, NOT EXECUTED. No H1–H4 result exists at W0–W1.
**Bound to:** `docs/DATA_PROTOCOL.md` (`p1-data-v1.0`), `docs/BASELINE_PROTOCOL.md`

This document fixes the minimal experiment design and the statistical plan for the four
hypotheses of Paper 1 **before** the experiments are run, so that the analysis cannot be
re-shaped after seeing results.

---

## 0. Common design (applies to H1–H4)

### 0.1 Data and splits

Frozen by `docs/DATA_PROTOCOL.md`: Fit (60 %) / Val (20 %) / Calib (20 %) inside the official
training split; official test split for final evaluation only. Datasets: SWaT, PSM, MSL
(three-dataset replication is required for every hypothesis).

### 0.2 Primary metric

**AUPRC (average precision)** on the final test split is the primary metric, because anomalies
are a minority class (10.5 %–27.8 %) and event-level behaviour matters more than a
threshold-free ranking alone.

Pre-registered secondary metrics (reported but not used for the primary decision):

* AUROC;
* event-level recall (frozen matching rule);
* false alarms per 10,000 normal steps at a pre-specified realised FPR target;
* mean / median first-detection delay;
* point precision / recall / F1 at the calibration threshold.

Thresholds are always calibrated on Calib at the pre-registered target FPR; the **realised**
test FPR is always reported next to the target (`docs/DATA_PROTOCOL.md` §4).

### 0.3 Seeds and aggregation

* Stochastic models: seeds 42–46 (5 seeds), metric = median over seeds, plus per-seed spread.
* Deterministic models: a single deterministic run; no seed variance is manufactured.
* All comparisons are made between methods evaluated on the **same** rows and the **same**
  calibration rule.

### 0.4 Baselines

Every hypothesis is evaluated against the W1 baseline families implemented in
`src/baselines/`: auto-encoder (AE), LSTM one-step predictor, VAR, EWMA/z-score statistical
control chart, static correlation-graph residual, and a PyPOTS reconstruction adapter
(`docs/BASELINE_PROTOCOL.md` §1). Strongest baseline per dataset = the reference for effect
size statements; the reference selection uses **Fit/Val only** and is frozen before test
evaluation.

### 0.5 Statistical analysis plan (identical for all hypotheses)

1. **Paired block bootstrap over test steps.** Resample contiguous blocks of test steps
   (block length = 1 + lag at which the Calib-block score autocorrelation drops below 0.1,
   clipped to [10, 500]), 5,000 replicates, preserving the temporal dependence of both the
   labels and the score series. For each replicate recompute the metric difference
   `Δ = metric(proposed) − metric(reference)`.
2. **95 % confidence interval** from the bootstrap percentile interval of `Δ`.
3. **Multiplicity control**: Holm–Bonferroni within each hypothesis family (across datasets ×
   metrics actually used in the decision).
4. **Effect size**: Cliff's delta from the bootstrap distribution of `Δ`, reported with a
   magnitude interpretation (`|δ| < 0.147` negligible, `< 0.33` small, `< 0.474` medium,
   otherwise large).
5. **Win / Tie / Loss** counts per dataset × seed, with ties defined as `|Δ| ≤ 1e-6`.
6. **No cherry-picking**: every dataset and every pre-registered metric is reported, including
   negative results. A missing result must be explained (failure log entry).

### 0.6 Global decision vocabulary

Each hypothesis is declared:

* **SUPPORTED** — pre-registered decision rule met;
* **NOT SUPPORTED** — rule not met (this is a result, not a failure);
* **INCONCLUSIVE** — CI too wide / resources insufficient, with the reason recorded;
* **BLOCKED** — data or environment defect; never silently reported as a negative result.

---

## 1. H1 — Multiscale temporal structure

**Statement.** Anomalies in multivariate telemetry are better modelled at multiple temporal
resolutions jointly than at any single fixed resolution.

**Minimal experiment.**

* Build the same backbone (a reconstruction/forecasting model) at three fixed scales
  (e.g. short / medium / long windows) plus the multiscale combination.
* Compare: multiscale vs (i) best single scale chosen on Val, (ii) each individual scale.
* Everything else identical: same Fit data, same seeds, same calibration rule, same evaluation.
* Ablation: scale set reduced to one scale must reproduce the single-scale result (sanity check
  that the combination code is not doing anything else).

**Decision rule.** H1 is SUPPORTED iff the multiscale model improves AUPRC over the best
single-scale baseline with the 95 % bootstrap CI excluding 0 after Holm correction **on at least
2 of the 3 datasets**, and the median improvement on those datasets is at least 0.01 AUPRC
(absolute).

---

## 2. H2 — Probabilistic normal-score formulation

**Statement.** Treating the anomaly score as a distribution over normal behaviour (rather than a
point residual) improves operating-point controllability and detection quality at a fixed
false-alarm budget.

**Minimal experiment.**

* Same backbone and same Fit data; the only change is the score: point residual vs probabilistic
  score (e.g. a density/likelihood-based score with the same capacity).
* Primary: AUPRC. Secondary and equally pre-registered: (a) realised FPR error
  `|realised − target|` on test-normal steps, (b) event recall at a realised 1 % FPR budget.
* Calibration must be done on the **same** Calib block for both arms.

**Decision rule.** H2 is SUPPORTED iff (i) AUPRC is not worse (CI lower bound ≥ −0.005) and
(ii) the absolute realised-FPR error is reduced by at least 50 % relative
(or brought below 0.5 percentage points) on at least 2 of 3 datasets.
This intentionally allows "equally good ranking but better calibration" to count as support.

---

## 3. H3 — Explicit relational structure

**Statement.** Modelling inter-variable relations explicitly improves detection of coordinated /
relational anomalies beyond marginal (per-variable) modelling.

**Minimal experiment.**

* Compare: relation-aware model vs the same model with relations removed (identity / shuffled
  adjacency estimated on Fit only) — never a different capacity.
* Ablation 1: relations estimated on Fit vs relations fixed to identity.
* Ablation 2 (diagnostic only): random Erdős–Rényi graph with matched density, to test whether
  any gain comes from structure or merely from extra parameters.
* Secondary analysis: stratify test anomalies into single-variable vs multi-variable
  (coordinated) events using the label-independent per-step change counts, and report the
  metric difference per stratum.

**Decision rule.** H3 is SUPPORTED iff the relation-aware model improves AUPRC with the 95 % CI
excluding 0 after Holm correction on at least 2 of 3 datasets, **and** it beats the
matched-density random graph on those datasets (so the gain is attributable to structure).

---

## 4. H4 — Stability and transfer of the advantage

**Statement.** Any advantage of the multiscale probabilistic relational model over the strongest
baseline is stable across seeds, across datasets, and under the distribution shift that exists
between the training and test periods — rather than being a single-run artefact.

**Minimal experiment.**

* Re-use the accepted H1/H2/H3 configurations (no re-tuning on test).
* Seed stability: 5 seeds; report the coefficient of variation of the primary metric per
  dataset and the seed-level Win/Tie/Loss against the strongest baseline.
* Dataset stability: rank correlation (Kendall τ) of the method ranking across the three
  datasets.
* Distribution shift: report the primary metric separately on the first and last thirds of the
  test split (a label-independent temporal split), plus the calibration-transfer diagnostics
  from `docs/DATA_PROTOCOL.md` §4.
* Report whether the advantage persists at a fixed realised FPR rather than at a fixed threshold.

**Decision rule.** H4 is SUPPORTED iff (i) the method wins or ties the strongest baseline in at
least 4 of 5 seeds on at least 2 of 3 datasets, (ii) the Kendall τ of the ranking across datasets
is ≥ 0.5, and (iii) the advantage has the same sign in both the first and last thirds of the
test split on at least 2 of 3 datasets.

---

## 5. Multiplicity, stopping rules and deviations

* The four hypotheses form four separate families. Within a family, Holm correction is applied
  across the (datasets × metrics) actually used for its decision; the decision rules above state
  those explicitly.
* **No optional stopping.** A hypothesis is evaluated once, on the pre-registered configuration,
  after the full pre-registered run set for that hypothesis is complete. Intermediate numbers may
  be inspected for crash detection but never for method selection.
* **Deviations** are logged in `docs/CHANGELOG.md` with (i) what changed, (ii) why, (iii) whether
  test results were already visible. A deviation after test inspection invalidates the
  confirmatory status of that hypothesis and must be declared.
* **Resource insufficiency** is declared BLOCKED/INCONCLUSIVE, never converted into a negative
  result.

## 6. What is explicitly not pre-registered here

The exact architecture of the proposed model, its hyper-parameter search space, and the
implementation route of diffusion or complex relational probability components. Those belong to
W2+ design and must be registered in a *new* pre-registration version **before** they are
evaluated. The hypotheses, metrics, splits, baselines and decision rules above are frozen for
that purpose.
