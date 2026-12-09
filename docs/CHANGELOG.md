# CHANGELOG

All changes to this project, newest last. Every entry names the work package, the artefacts
created or changed and the verification performed. Frozen documents bump their version when
they change.

---

## 2026-12-09 — W0/W1 execution (this phase)

### W0.1 — project skeleton
* Created `D:/第三篇论文/P1_Multiscale_Stability/` with `docs/ configs/ data/manifests/
  src/{common,data,baselines,evaluation} experiments/ tests/ scripts/
  results/{raw,tables,figures,audit,logs}`.
* Raw data is referenced read-only from `D:/第三篇论文/data/raw`; nothing was copied or modified.
* Added `.gitignore` (derived arrays, checkpoints, caches ignored; evidence kept).

### W0.2 — environment audit
* `scripts/w0_environment_audit.py` → `results/audit/environment_report.md` +
  `results/audit/environment.json`.
* Verified: Windows 10.0.26100, CPython 3.9.13 (`D:\Anaconda\python.exe`), torch
  2.7.0.dev20250227+cu128, CUDA 12.8, cuDNN 90701, RTX 5080 15.92 GB, capability 12.0.
* Real GPU computation: CPU↔GPU matmul max diff 4.2e-05; FP32 4096³ 22.35 TFLOPS; FP16 8192³
  63.93 TFLOPS; MLP forward+backward finite loss with gradients. **PASS.**
* Recorded the pre-existing broken `numba` (unused by this project, untouched).

### W0.3 — dependency record
* `scripts/w0_freeze_requirements.py` → `requirements.txt`, `requirements.lock.txt`,
  `data/manifests/environment.lock.json`.
* Policy: **zero installations**; the GPU-verified shared interpreter is reused as-is so other
  research projects on the machine are unaffected. 410 distributions recorded.

### W0.4 — engineering standards
* `src/common/`: `paths.py`, `config.py` (YAML `_base` chain + deterministic config hash),
  `logging_utils.py`, `seeding.py` (incl. `CUBLAS_WORKSPACE_CONFIG` for deterministic GEMM),
  `hashing.py`, `runctx.py` (unique run ids, atomic writes, `status.json`, interrupted-run
  discovery, append-only logs).
* `tests/`: 11 test modules, **105 passed / 1 skipped** (the skip is the "CUDA must be absent"
  guard, which cannot trigger on this machine).
* Git repository initialised; raw data and derived caches excluded.

### W1.1 — data discovery
* `scripts/w1_scan_data.py` → `data/manifests/local_data_inventory.csv` + `.json`.
* 155 files, 4.811 GB hashed. The two roots literally named by the execution order
  (`data/data/raw`, `data/data/processed`) **do not exist**; the actual root
  `D:/第三篇论文/data` is used and the mismatch is recorded.
* Identity is content-based (CSV header structure / array shape), never file-name-based. Label
  vectors are attributed only when their parent directory is a verified target dataset; four
  foreign label files (`smap`, `wadi`, `SMD_processed`) are correctly left unattributed.
* Found 2 duplicate-content groups (a derived SWaT `train.npy` pair and a `.gitkeep` pair); no
  duplicate raw copies.

### W1.2 — version confirmation
* `scripts/w1_audit.py` → `data/manifests/dataset_versions.json`, `docs/DATASET_INVENTORY.md`.
* SWaT 51 vars / PSM 25 / MSL 55; row counts and feature counts asserted against verified
  reference values and SHA-256 recorded.
* **Correction:** a pre-existing local manifest claimed 516,600 SWaT training rows. Two
  independent counting methods show 495,000; `495,000 − 21,600 = 473,400` matches the previously
  produced processed arrays. The old manifest conflated raw and trimmed counts. Recorded in
  `DATA_PROTOCOL.md` §1 and `specs.py`.
* All three datasets: **CONFIRMED**, no version ambiguity (single raw copy each).

### W1.3 — data-quality audit
* `docs/DATA_QUALITY_AUDIT.md`, `data/manifests/quality_report.json`.
* SWaT: no missing/Inf, 11 constant train columns (39 informative), 35 events, 12.14 % anomaly
  rate, warm-up head shift on 35.3 % of columns.
* PSM: 4,195 missing values in train only (0.127 %, natural gaps), 72 events, 27.76 % anomaly
  rate.
* MSL: no missing, 22 constant train columns, 36 near-stuck channels, 70.9 % duplicate rows
  within train (low entropy), test transients far beyond the train range.
* Timestamps: **NOT_EVALUABLE** — no timestamp column exists. Recorded as a limitation instead of
  fabricating continuity/duplication checks.
* Refined the overlap metric after review: report all-column *and* non-constant-column train/test
  overlap, and explicitly interpret MSL's high overlap as low entropy rather than contamination.
* Fixed a misleading "binary-like" heuristic (unique-value count instead of range heuristic).

### W1.4 — frozen data protocol
* `docs/DATA_PROTOCOL.md` version `p1-data-v1.0`, covering all 10 required items plus
  reproducibility and freeze record.
* Split: `Fit 60 % / Val 20 % / Calib 20 %` inside the official training split, contiguous and
  time-ordered; official test boundary untouched.
* Warm-up trim 21,600 rows for SWaT only, justified by measured shift.
* Recorded the calibration-transfer observation (target 1 % → realised 63.7 % SWaT / 9.7 % PSM /
  1.0 % MSL) as a W2 diagnostic **without** changing the protocol.

### W1.5 — baseline framework and GPU smoke test
* `src/baselines/`: `base.py` (unified interface, causal window helpers, no silent CPU fallback),
  `ae.py`, `lstm_pred.py`, `var.py`, `statistical.py`, `graph_residual.py`,
  `pypots_adapter.py`, `registry.py`; configs in `configs/baselines/`, smoke config
  `configs/smoke.yaml`.
* `scripts/w1_smoke_baselines.py`:
  * interface verification 6/6 PASS (`results/audit/w1_baseline_interface.json` + `.md`);
  * causality probes (prefix invariance, future perturbation) pass for the five causal models and
    correctly fail for the PyPOTS adapter, which is declared non-online;
  * light AE smoke on SWaT / PSM / MSL on `cuda` → `results/tables/w1_smoke_results.csv`,
    `w1_smoke_fpr_sweep.csv`, `.md`; per-run artefacts under `results/raw/w1_gpu_smoke__*/`.
* Fixes made during this work package:
  * VAR: replaced normal-equation ridge solve with truncated-SVD least squares and added a
    documented score cap — the collinear lagged design was producing 10²²-scale scores;
  * neural scoring made chunked so 450 k-step series are scored without materialising all
    windows;
  * causality probes made scale-aware (a raw `atol` flagged BLAS-scale noise as non-causality);
  * run ids extended with microseconds + a process-local sequence to guarantee uniqueness.
* Discovered that PyPOTS 1.5 `anomaly_detection.*` `predict` returns **binary** arrays only; the
  adapter therefore scores from the imputation model's reconstruction and the limitation is
  documented and machine-flagged.

### W1.6 — evaluation framework
* `src/evaluation/`: `pointwise.py` (AUROC by Mann–Whitney with tie handling, average precision,
  trapezoidal PR-AUC, precision/recall/F1, FAR per 10k), `events.py` (event definition, alarm
  merging, repeat-alarm rule, event recall, first-detection delay, false-alarm statistics),
  `calibration.py` (Calib-only thresholds), `report.py` (uniform result bundle and column order).
* `tests/test_metrics.py` (cross-checked against scikit-learn), `tests/test_events.py`,
  `tests/test_calibration.py`, plus tests for splits, scaling, quality, config, hashing, seeding,
  run context and the baseline interface.
* Independent recomputation entry `scripts/w1_recompute_metrics.py` → max abs difference
  `1.1e-16` against all stored metrics (`results/audit/w1_recompute.md`).

### Documentation
* Added `docs/OBJECTIVE.md`, `docs/PREREGISTRATION.md` (`p1-pre-v1.0`, H1–H4 registered but not
  executed), `docs/DATA_PROTOCOL.md`, `docs/BASELINE_PROTOCOL.md`, `docs/DECISION_GATES.md`,
  `docs/DATA_LEAKAGE_AUDIT.md`, `docs/W0_W1_ACCEPTANCE.md`, `README.md`,
  `experiments/README.md`, this changelog.

### Final verification
* `scripts/w0_w1_verify_deliverables.py` → `results/audit/w0_w1_deliverable_check.json`:
  51 required deliverables present (0 missing), 205 documentation path references resolved
  (0 dangling), 15 numeric cross-checks between the JSON artefacts and the reports all pass.
* Test suite: **105 passed, 1 skipped** (`pytest tests -o addopts=""`).
* Git repository initialised with a single W0–W1 commit; 108 files tracked (large derived arrays
  and per-run score arrays excluded, run metadata and metrics tracked).

---

## 2026-12-09 — W1.7 Calibration Transfer Diagnosis & Independent Protocol Audit

Diagnosis only: **no model was retrained, no frozen protocol was modified, no W2/H experiment was
started.** All numbers are recomputed from the stored scores of the 430 full-baseline runs and the
P1 smoke runs, plus the canonical data arrays those experiments consumed.

### W1.7-A — file-level audit and protocol consistency
* `scripts/w17_a_protocol_audit.py` → `results/audit/w17_a_protocol_audit.{json,md}`,
  `results/tables/w17_a_file_inventory.csv`.
* Verified 430 runs / 26 detectors / 5 datasets; calibration lengths match the 90/10 split exactly
  (5,832 / 13,518 / 13,248 / 47,340 / 78,457); documented realised-FPR medians and seed-mean best
  AP reproduce exactly.
* The two protocols (FB 90/10, P1 60/20/20) are audited side by side and never merged.
* Findings: FB `eval.yaml` still labelled `version: "1.0"` while encoding v1.1 (documentation
  only); `runs_index.jsonl` holds 572 records vs 430 completed score files.

### W1.7-B — implementation, threshold, direction and model-state audit
* `scripts/w17_b_score_audit.py` → `results/audit/w17_b_score_impl_audit.{json,md}`,
  `results/tables/w17_b_run_level_audit.csv`.
* **430/430 stored thresholds reproduce exactly** from the stored calibration scores; stored FPR
  and AUROC reproduce exactly (max |diff| 0). No label use, no substantive leakage failure, no
  direction bug (69 inverted-AUROC runs, 56 of them on SMAP across 15 detectors — a dataset
  property, not a sign error). Quantile-convention effect < 1e-4. Alert-budget thresholds are
  confirmed to be test quantiles (transductive, documented).
* 13 runs have `leakage.all_passed = false` **only** through the prefix-consistency component
  (1e-6 magnitude, M_GDN/MTADGAT); the substantive leakage components pass on all 430 runs.

### W1.7-C — distribution and regime drift
* `scripts/w17_c_distribution_drift.py` → `results/audit/w17_c_distribution_drift.{json,md}`,
  `results/tables/w17_c_feature_drift.csv`, `results/tables/w17_c_score_drift.csv`.
* Feature-level drift from the canonical arrays: SWaT test 0.152 σ / Mahalanobis ×9.35 / Δcorr
  0.109; PSM 0.27 σ both blocks / Δcorr 0.144; WADI test blocks 0.15–0.35 σ vs 0.04–0.11 σ in
  train; MSL and SMAP essentially stationary.
* Score-level drift is the direct driver: median q99 ratio 3.41 (SWaT), 2.24 (PSM), 1.60 (WADI),
  1.11 (SMAP), 0.66 (MSL).
* Introduced `src/audit/calibration_transfer.py` (pure, unit-tested diagnostics library).

### W1.7-D — serial dependence, effective sample size, tail stability
* `scripts/w17_d_tail_stability.py` → `results/audit/w17_d_tail_stability.{json,md}`,
  `results/tables/w17_d_tail_stability.csv`.
* ESS collapses to 0.4–1.3 % of n on PSM/SWaT/WADI (effective calibration points 94–630;
  effective tail points at 1 % only 0.9–6.3). Threshold gap is 7.4–12.5 bootstrap SE where
  calibration fails, so the error is systematic, not sampling noise.
* Added a second, independent ESS estimator (batch means) and confirmed the collapse
  (PSM 0.0071 vs 0.0101, SWaT 0.0133 vs 0.0274, WADI 0.0042 vs 0.0044).

### W1.7-E — MSL duplicate / window / constant-variable audit
* `scripts/w17_e_msl_entropy.py` → `results/audit/w17_e_msl_entropy.{json,md}`.
* Exact 64-bit rolling-hash entropy: MSL calibration is 97.5 % duplicate rows but windows are
  distinct (unique w=100 fraction 1.0); constant columns 22 (MSL), 14 (SWaT), 30 (WADI), 1 (SMAP),
  0 (PSM). Calibration↔test window overlap at w=100 is 0 % everywhere.
* Identical rows receive identical scores under point-wise detectors; windowed detectors differ
  (context). Low entropy therefore limits identifiability but does not bias the threshold.

### W1.7-F — online / causality / window-boundary audit
* `scripts/w17_f_online_audit.py` → `results/audit/w17_f_online_audit.{json,md}`.
* 0 future-perturbation failures over 430 runs; 13 prefix-consistency failures (all declared
  online) at ≤1e-6 magnitude; 25 OFFLINE runs (P_TimesNet) excluded from the online leaderboard.
* P1 interface probes re-executed (3,000-row fit) and reproduce the stored W1.5 evidence exactly.
* Window-boundary screen: 21 of 380 evaluable runs show a spike ratio > 1.5, mostly WADI; SWaT
  ≈ 1.0, so this is not the driver.

### W1.7-G — synthesis
* `scripts/w17_g_synthesis.py` → `results/audit/w17_g_synthesis.{json,md}`.
* Dose–response across 430 runs: Spearman ρ = **0.907** (p ≈ 7e-163) between the score q99 ratio
  and the realised FPR; 78 % of runs exceed 2 bootstrap SE.
* Per-dataset verdicts (grade A on all five): SWaT/PSM/WADI **FAIL** with systematic shift as the
  primary cause; MSL **TRANSFERS**; SMAP **BORDERLINE** (its weakness is label/signal, not
  calibration). Ten alternative hypotheses are explicitly ruled out or marked unverifiable.

### W1.7-H — protocol recommendation
* `scripts/w17_h_protocol_option.py` → `results/audit/w17_h_protocol_option.{json,md}` and
  `docs/W1.7_PROTOCOL_RECOMMENDATION.md`.
* Four operating-point rules evaluated on stored scores: P-CAL (2.29 % median FPR, recall 0.080),
  P-CAL-CONS (1.62 %, 0.043), ROLL-CAUSAL (1.94 %, 0.089), P-BUDGET (0.87 %, 0.021).
* Answer: **change the reporting requirements, not the primary causal rule.** P-CAL stays primary;
  P-BUDGET stays transductive/diagnostic-only; a causal adaptive rule is a candidate *secondary*
  protocol only after pre-registration. No protocol was changed in W1.7.

### Documentation and verification
* Added `docs/W1.7_CALIBRATION_TRANSFER_DIAGNOSIS.md`, `docs/W1.7_PROTOCOL_RECOMMENDATION.md`,
  `docs/W1.7_ACCEPTANCE.md`.
* Added `scripts/w17_run_all.py` (one-command reproduction of A→H) and `scripts/w17_verify.py`
  → `results/audit/w17_verify.json`: 24 required artefacts present, 23 numeric cross-checks pass,
  0 read-only violations of the audited project.
* Added `tests/test_calibration_transfer.py` (27 tests), `tests/test_w17_entropy.py` (7 tests),
  `tests/test_w17_protocol_option.py` (3 tests). Full suite: **142 passed, 1 skipped**.

### Corrections made during W1.7
* The rolling-window hash for the entropy audit was initially wrong (a constant factor instead of
  a per-position factor); caught by a unit test and replaced with the correct Horner recurrence.
* The W1.7-B leakage summary initially read "0 failed flags". It was wrong: 13 runs have
  `all_passed = false` through the prefix-consistency component. Corrected in the module, the
  verification and the reports.
* The shift/noise decomposition was initially expressed as a share that is ≈1 by construction;
  replaced by the decisive statistic (threshold gap in bootstrap SE), and the percentage-point
  components are reported as absolute sizes.
* The window-boundary statistic initially used an O(n²) correlation and had to be replaced with
  FFT autocorrelation.

---

## Open items (deliberately not done in this phase)

| item | why | owner gate |
|---|---|---|
| full multi-seed baseline runs | excluded from W0–W1 by the execution order | W2-entry gate |
| H1–H4 experiments | require W2 reference + user authorisation | H-entry gate |
| diffusion / complex relational probability model / multiscale training / multi-view fusion | explicitly prohibited in this phase | W2+ design |
| pyPOTS full-run adapter validation | only interface + smoke required at W1 | W3 |
| timestamp reconstruction from external sources | would require new data provenance; not authorised | data-protocol change |

## Protocol versions

| document | version | date |
|---|---|---|
| `docs/DATA_PROTOCOL.md` | `p1-data-v1.0` | 2026-12-09 |
| `docs/BASELINE_PROTOCOL.md` | `p1-baselines-v1.0` | 2026-12-09 |
| `docs/PREREGISTRATION.md` | `p1-pre-v1.0` | 2026-12-09 |
