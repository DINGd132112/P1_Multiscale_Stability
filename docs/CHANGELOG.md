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

## 2026-12-09 — W1.7-R Independent Review & Supplemental Verification

Independent review of W1.7 and of the full-baseline project. **Diagnosis only**: no model was
trained, no experiment re-run, no frozen file edited, no W2/H work started. Review workspace:
`reports/w1_7_review/` (scripts, results, logs); published documents `docs/W1_7_REVIEW_SUPPLEMENT.md`
and `docs/W1_7_REVIEW_ACCEPTANCE.md`.

### R1 — file-level review of the W1.7 core reports
* `reports/w1_7_review/scripts/review_w17_files.py` → `docs/W1_7_R1_FILE_REVIEW.md`,
  `results/r1_file_review/*`.
* 41/41 expected artefacts present; all 430 thresholds, FPRs and AUROCs independently recomputed
  by the review (own loader + scikit-learn): **430/430 exact**; 34/34 registered document claims
  match their JSON source.
* Constant audit: the seven attribution constants are **post-hoc engineering thresholds** (not
  pre-registered); a 145-point sensitivity grid shows 2 verdict flips (SMAP at a 1.5× rule, WADI
  at a 5× rule) and 3 secondary-cause changes.
* 11 findings. The material ones: the TRANSFERS datasets carry `systematic_shift = true` while
  their text says "no material shift" (verdict unaffected); WADI's Mahalanobis ratio of 3592 is
  numerically degenerate and must not be used as drift evidence; the dose–response correlation is
  mechanically induced; the "grade A" label has no rubric in the W1.7 documents.

### R2 — statistical dependence / sensitivity of the 430-run correlation
* `reports/w1_7_review/scripts/analyze_run_dependence.py` →
  `docs/W1_7_R2_CLUSTER_DEPENDENCE_AUDIT.md`, `results/r2_cluster_analysis/*`.
* Rebuilt the run hierarchy from the run records (config hash, detector_info, seeds, status).
* ρ = 0.9070395631212634 reproduced by two independent rank implementations (in-house and scipy).
* Within-dataset rank-transformed ρ = 0.694; dataset-cluster CI [0.767, 0.924]; detector-cluster
  CI [0.877, 0.927]; two-way pigeonhole CI [0.732, 0.935]; leave-one-dataset-out ρ ∈ [0.878,
  0.917]; leave-one-detector-out ρ ∈ [0.899, 0.913]; within-dataset sign test 5/5 (p = 0.0625);
  within-detector sign test 26/26 (p = 3e-8).
* **Mechanical floor:** a pure location-shift simulation already yields ρ = **0.861** — the
  correlation is a consistency check, not independent evidence of a dose-response mechanism.
* **ICC of the realised FPR across datasets = 0.595** (effective n ≈ 8.3), while the q99 ratio is
  detector-level (ICC ≈ 0.000): the two variables do not share a variance structure, and the
  W1.7 p-value (≈7e-163) is not a valid inference.

### R3 — numerical audit of the 13 prefix-consistency failures
* `reports/w1_7_review/scripts/audit_prefix_numerics.py` →
  `docs/W1_7_R3_PREFIX_NUMERICAL_AUDIT.md`, `results/r3_prefix_analysis/*`.
* No model weights exist anywhere in the audited project → exact re-scoring is
  **NOT_REPRODUCIBLE** (recorded as such; no substitute model was used).
* Pass/fail is **not monotone** in the recorded deviation: a 2.86e-6 difference passed while a
  3.6e-8 difference failed — the signature of `np.allclose(atol + rtol·|b|)` at the then-current
  `atol=1e-8`. Git history: tolerance relaxed to `1e-5/1e-4` in `10f4077`, i.e. **after** the 430
  runs were launched at `43926e1`; the aggregation layer already overrides such failures.
* Source audit: both detectors score a window with Fit-only constants under `eval()`/`no_grad()`;
  no BatchNorm, no state update, no path for future data. Future perturbation is exactly 0.0 on
  all 430 runs.
* Decision impact bound: **0** — no test score lies within the recorded deviation of any
  threshold in any of the 13 runs. All 13 classified **A. NUMERICAL_TOLERANCE**.

### R4 — 572-vs-430 run-index reconciliation
* `reports/w1_7_review/scripts/reconcile_run_index.py` →
  `docs/W1_7_R4_RUN_INDEX_RECONCILIATION.md`, `results/r4_run_reconciliation/*`.
* Matching by the config hash stored inside each run's metrics: **572 = 430 COMPLETED_SCORED +
  142** (71 completed-but-superseded re-runs, 1 exact duplicate registration at index lines
  142/143, 47 scoring-stage memory failures, 23 training-stage memory failures).
* Every failed record's key was later completed successfully; no silently dropped failure.
* The index `headline.ap` equals the AP stored in the run's own metrics JSON for **all 430** —
  a genuine provenance test. No run is counted twice.
* Gaps recorded: no data fingerprint and no git commit in the run records.

### R5 — protocol-version reconciliation
* `reports/w1_7_review/scripts/reconcile_protocol_version.py` →
  `docs/W1_7_R5_PROTOCOL_VERSION_RECONCILIATION.md`, `results/r5_protocol_reconciliation/*`.
* Classification **A. METADATA_ONLY_MISMATCH**: all 430 runs executed the v1.1 90/10 split
  (calibration fraction 0.099998–0.100005), the driving constants are
  `loader.SPLITS fit_ratio=0.9`, `thresholds.TARGET_FPRS`, `runner.PRIMARY_FPR=0.01`, and the
  v1.1 alert-budget protocol is present in all 430 runs.
* **Material documentation defect:** `configs/protocol/eval.yaml` is never read by any code, its
  `version:` string still says "1.0", and its header claim that its hash is recorded in every run
  is **false** — no run record carries a protocol hash or version.

### Verification and protection
* `reports/w1_7_review/scripts/verify_review_results.py` → `results/W1_7_REVIEW_VERIFY.json`:
  28/28 required artefacts, **26/26 numeric cross-checks**, 0 protection violations.
* Protection is proven by timestamps: the only uncommitted change in the audited project
  (`manifests/final_freeze.json`) was last written at 07:35:41, five hours before this review
  started (12:54:54); nothing inside the audited project was modified by this review.
* One-command reproduction: `reports/w1_7_review/scripts/run_all_reviews.py` (log in
  `reports/w1_7_review/logs/review_execution.log`).
* New tests: `tests/test_w17_review.py` (16 tests) for the review statistics and classifiers.

### Outcome
* Five reviews: R1 PASS_WITH_LIMITATIONS · R2 PASS_WITH_LIMITATIONS · R3 PASS · R4 PASS ·
  R5 PASS_WITH_LIMITATIONS.
* **Overall status B — PASS_WITH_LIMITATIONS**: the core W1.7 conclusion (real distribution shift,
  not an implementation defect) is confirmed; three evidentiary statements must be restated
  (invalid p-value and largely mechanical correlation; evidence-grade rubric; MSL/SMAP narrative
  vs indicator), and three provenance/documentation defects are carried forward.
* The original W1.7 reports were **not edited**; the restatements are recorded in
  `docs/W1_7_REVIEW_SUPPLEMENT.md` §9.3.

---

## 2026-12-09 — P1-NRS-PREREG-01：研究整合与实验预注册

从"基础实验审计"过渡到"科学问题预注册"的正式转换。**未训练任何模型、未重跑 Baseline、未启动
W2/H1–H4、未修改 W1.7/W1.7-R 原始证据。** 最终状态 `PAPER1_PREREGISTRATION_READY`（等待 ChatGPT
与项目负责人审核；正式实验仍被代码层拒绝）。

### G0 — W1.7-R 收尾
* `docs/W1_7_ERRATA.md`（D1）：相关性证据改为描述性关联（删除 p≈7e-163、禁止 dose-response、
  0.861 仅为本数据集模拟参考值）；七个归因常量逐项标注为**事后工程阈值**（非预注册），并修正
  MSL/SMAP 指标-文本矛盾与 WADI 退化 Mahalanobis；证据等级统一为 E0–E3。
* `docs/W1_7_R2_R4_MATCHING_CLARIFICATION.md`（D2）：R2 的 429/1 与 R4 的 430/0 是 **RAW 与
  CLASSIFIED 两种口径**，非矛盾；`M_USAD/msl/seed42` 在索引 142/143 行被登记两次（仅 `seconds`
  不同）。独立复算：`results/preregistration/matching_scope.json`。
* `docs/FINAL_FREEZE_STATUS.md`（D3）：`manifests/final_freeze.json` 的未提交修改早于本次审查
  5 小时（mtime 07:35:41 vs 审查开始 12:54:54），仅元数据语义变化；状态 `OPEN_EXTERNAL`，不阻塞。

### W3 — 协议真源与溯源
* `configs/protocol/paper1_prereg_v1.yaml`（D8）＋封印 `...sealed.sha256`：唯一被代码读取的协议，
  hash `c088ae42…58bf`；`scripts/validate_protocol.py --seal` 封印，16/16 校验通过。
* `docs/PROVENANCE_SPEC.md`（D9）＋`src/protocol.py`、`src/provenance.py`：运行记录必需字段、
  数据指纹、config hash、append-only ledger 判重、缺字段拒绝标记完成、`assert_experiment_authorised`
  守卫（`NOT_GRANTED` 时抛异常）。
* `scripts/build_data_fingerprints.py`、`scripts/validate_data.py`：五数据集 canonical 数组
  SHA-256、切分边界（Fit/Calib/Test）、标签完整性，58/58 检查通过；`scripts/audit_environment_prereg.py`
  非破坏性环境审计 PASS。

### G1/G2 — 研究问题与文献
* `docs/PAPER1_RESEARCH_OBJECTIVES.md`（D4）：边际 / 条件响应 / 关系三层定义；RQ1–RQ5；
  H1–H4 可证伪表（支持/不支持/无法判定/负对照/容量混淆）；创新性审查收缩为"科学问题 + 评估框架"。
* `docs/LITERATURE_REVIEW_PAPER1.md`（D5）：24 篇，题名/作者/年份/来源/DOI 经 Crossref 与 OpenAlex
  逐条核验，24/24 摘要可得；`results/preregistration/literature_verified.json` 为核验记录。

### G3/G4 — 评价协议与实验设计
* `docs/EXPERIMENT_DESIGN.md`（D6）：A/A_cap/B1/B2/C + D1–D4 + E 负对照；容量匹配规则；
  时间块 bootstrap（5000）、Holm、Cliff's δ；时间分块 FPR/ESS/有效尾部点/可识别性为强制诊断。
* `docs/PAPER1_EXPERIMENT_PREREGISTRATION.md`（D7）：20 节齐全，含失败判定、停止条件、
  偏离记录（append-only）与复现要求。

### G5 — 代码框架与验收
* `src/relationships/`（Pearson/Spearman/偏相关/Ridge-VAR/稳定性 + 循环移位置换零分布）、
  `src/scoring/`（三层评分器 + 秩融合 + 线性阈值）、`src/evaluation/diagnostics.py`（ESS、
  有效尾部点、可识别性、时间分块 FPR、gap/SE、q99 比）。
* 测试：**214 passed, 1 skipped**（新增 56 项）。`scripts/verify_preregistration.py`：14/14 通过，
  含"无正式运行记录""W1.7 blob 未变""被审查项目未被修改"等保护检查。
* `docs/ACCEPTANCE_REPORT.md`（D12）：G0–G5 全部通过（G0 外部治理项不阻塞），
  最终状态 **PAPER1_PREREGISTRATION_READY**。

---

## 2026-12-09 — P1-NRS-PREREG-02：科学预注册定向修订与协议一致性审计

ChatGPT 复审指出 P0 级科学设计问题：研究目标中的关系异常定义与实验实现不一致（B1 是条件响应，
不是关系结构）。本轮定向修订解决该问题及其相关协议一致性，**未训练模型、未启动 H1–H4、未重跑
Baseline、未生成正式结果**。最终状态 **REVISION_COMPLETE_PENDING_CHATGPT_REVIEW**，协议封印暂缓。

### R1 — 三层定义与 B1/B2 评分逻辑
* `docs/PAPER1_RESEARCH_OBJECTIVES.md`（D1）与 `docs/EXPERIMENT_DESIGN.md`（D2）重写：
  marginal / conditional-response / relational 三层数学式冻结；B1 固定为 conditional，
  B2 固定为 relational；给出"平移型 vs 斜率型"异常的三层判别示例；明确"B1 增益不得支持 H2"。
* 实验组改为 A1 / A2（唯一主要单变量对照）/ A_cap（容量匹配）/ B1 / B2 / C1 / C2 / D / E；
  RQ2 核心比较为 **B2 vs A2 + A_cap + D + E**，四项不得互相替代。
* B2 新增五项边际污染诊断（标准化前后 / 稳健估计器 / 控制边际评分 / 固定边际破坏关系 /
  条件关系分析），新增 `WinsorizedPearson`（R-WINS）稳健估计器。

### R2 — H1–H4 与统计
* H2 拆为 **H2-A / H2-D / H2-E / H2-CAP** 四个必要条件与四个检验族。
* H1 冻结：整数边界 10 块覆盖全部 Fit 行（余数归末块；平均块长 [500,80000]，否则
  NOT_IDENTIFIABLE）；循环移位 [block_len, n_fit−block_len]、5000 次、种子 2027；
  唯一主指标 $S_{H1}$ = 块间关系矩阵 Spearman。
* H3 只研究长短互补（32 vs 512），H4 只研究中间跨度额外价值（128 vs 端点）；
  直接对配对 AP 差值做 bootstrap，**禁止以 CI 重叠判断差异**。
* 统计：配对时间块 bootstrap 5000；块长按数据集冻结（msl/smap/psm 10、swat 32、wadi 28）；
  Holm 族内校正；未调整 CI 明确标注；Cliff's δ + win/tie/loss；门禁与停止条件写入 D3/YAML。

### R3 — 事件、Baseline、分位数与协议
* 事件级评价在正式实验前完成：`src/evaluation/event_eval.py`（提取/合并/一对一匹配/延迟/
  recall/precision/事件级 bootstrap；`point_adjust=false`；事件<5 仅描述性）＋
  `tests/test_event_eval.py` 覆盖全部要求场景。
* 分位数审计：430/430 历史阈值与 `method="linear"` 精确一致、higher 仅 20/430；
  Paper 1 只用 linear，旧 P1 `higher` 模块不混用。
* 历史运行构成更正：430 = 55 个确定性组合×1 seed + 75 个神经/深度组合×5 seed（130 组合），
  **不是** 26×5×5。
* B2 窗口：RQ2 固定 128；RQ3/RQ4 使用 32/128/512 网格并在 YAML 中区分。
* Bootstrap 依赖：校准分数 ACF 中位去相关长度 msl/smap/psm 1、swat 32、wadi 28；
  测试期 ACF 显著更长（披露为限制）。
* 低 FPR 可识别性：`α×ESS ≥ 10` 为报告门槛而非达标保证。

### 协议与验收
* `configs/protocol/paper1_prereg_v1.yaml` 升级为 `p1-nrs-prereg-v1.1.0`：三层定义、组体系、
  四个比较族、统计参数、事件配置、关系配置、溯源字段；revision hash
  `574df167…a9fe`；封印状态 `DEFERRED_PENDING_REVIEW`。
* 新增脚本：`build_revision_baseline.py`（基线、运行构成、分位数审计、ACF）、
  `audit_preregistration_consistency.py`（29 项一致性审计）。
* 验证：协议 51/51；一致性审计 29/29；单元测试 **251 passed / 1 skipped**；
  G0–G14 验收 **15/15 PASS**；无正式运行记录；W1.7/W1.7-R blob 未变。
* `docs/PREREGISTRATION_REVISION_AUDIT.md`（D6）逐项记录 11 项一致性审查与遗留问题；
  `docs/ACCEPTANCE_REPORT.md`（D5）给出 15 门证据矩阵与未解决事项。

---

## 2026-12-09 — P1-NRS-PREREG-03：统计定义修订、事件匹配与 FPR/容量审计（协议 v1.2.0）

定向修订五项 P0 与两项 P1 执行定义问题。**未训练模型、未启动 H1–H4、未重跑 Baseline、未生成正式结果。**
最终状态 **REVISION_COMPLETE_PENDING_OWNER_DECISION_AND_CHATGPT_REVIEW**；协议封印暂缓。

### R1 — H1 块划分数学定义
* v1.1 的 `edges_i = floor(i*n_fit/10)` 与"余数归最后一块"互相矛盾。v1.2 冻结为纯 floor 边界：
  `block_i = [edges_i, edges_{i+1})`，10 块、全覆盖、不重叠；余数按公式分布在多个块中
  （n=103 → [10,10,10,11,10,10,11,10,10,11]）。平均块长 [500,80000] 且每块 ≥3 行，否则
  `NOT_IDENTIFIABLE`。新增 `h1_partition`/`h1_identifiability`，测试覆盖 100/101/103/107/999/1000，
  并增加防止重新引入旧矛盾表述的守卫测试。

### R2 — Seed 与统计单位
* 逐组审计：A1/A2/A_cap/B1/B2/C1/C2 均为确定性闭式方法（单 seed 42，不复制、不伪重复）；
  D/E 对照生成含随机性（seed 42–46，仅报告跨 seed 稳定性）。
* 冻结四类单位：时间块（配对 non-overlapping block bootstrap 的不确定性单位）、Seed（随机性来源，
  非独立样本）、数据集（跨场景单位、Holm 层级）、比较组（四个检验族）。
* 新增 `docs/SEED_AND_STATISTICAL_UNIT_AUDIT.md`；YAML `research.seed_and_statistical_unit`。

### R3 — 事件匹配语义
* 命中窗口改为 `event_start <= alarm_start <= event_start + delay_tolerance_steps`（含端点）；
  事件开始前报警不计；事件结束后的迟到报警单独报告、**不计**为成功检出。
* 匹配改为最大基数二分匹配 + 最小总延迟（min-cost max-flow），一对一可追溯；保留贪心版本仅用于对照。
* Event Bootstrap 明确仅覆盖 Recall。

### R4 — FPR 非劣性与联合决策
* 新增 FPR 非劣性框架（绝对 ΔFPR / 相对比值 / 每万步额外误报 / 时间块最大 FPR）与 A–E 决策矩阵；
  明确"AP 排序显著 ≠ FPR 可接受 ≠ 可部署"，禁止用"差异不显著"证明非劣性。
* 非劣界必须由项目负责人依据应用容忍度预先冻结；当前 `BLOCKED_PENDING_OWNER_DECISION`（`margin=null`）。
* 新增 `docs/FPR_NONINFERIORITY_DESIGN.md`、`src/evaluation/noninferiority.py`、测试。

### R5 — A_cap 容量匹配
* 容量拆为四维：可训练参数量（闭式估计器=0）、有效自由度、计算预算、输入信息；闭式关系估计器
  只能做自由度/计算/输入匹配，无法参数匹配时 `H2-CAP = NOT_IDENTIFIABLE`；禁止虚构参数。
* 新增 `docs/CAPACITY_MATCHING_AUDIT.md`、`src/relationships/capacity.py`、测试。

### N1/N2 — Bootstrap 类型与事件报告
* Bootstrap 明确为 **paired non-overlapping block bootstrap**：末块可短、有放回抽块、标签与两组分数
  同一时间索引、单类标签样本作废、5000 为目标次数且有效次数单独报告；新增 `bootstrap_contract`。
* 事件报告必须给出原始/合并/匹配/未匹配报警段计数、匹配事件/漏检事件、Recall/Precision/Mean/Median
  Delay 与逐条匹配明细。

### 协议与验收
* `configs/protocol/paper1_prereg_v1.yaml` 升级为 `p1-nrs-prereg-v1.2.0`
  （hash `6ac5c0fe…ffdf`；v1.1.0 hash `574df167…a9fe` 保留为 `.v1.1.0.revision.sha256.retired`）。
* 验证：协议 **78/78**；四层一致性 **33/33**；单元测试 **284 passed / 1 skipped**；
  G15–G27 **12 PASS + 1 BLOCKED（G18 FPR 界值待负责人）+ 0 FAIL**；无正式运行；W1.7 blob 未变。
* 新增 `docs/PREREGISTRATION_REVISION_03_AUDIT.md`、`docs/PREREGISTRATION_REVISION_03_CHANGELOG.md`；
  重写 `docs/ACCEPTANCE_REPORT.md`。

---

## 2026-12-09 — P1-NRS-PREREG-04：执行定义整改（协议 v1.3.0）

五项已知问题定向修复。**未训练模型、未启动 H1–H4、未重跑 Baseline、未生成正式结果。**
最终状态 **REVISION_COMPLETE_PENDING_OWNER_DECISION_AND_CHATGPT_REVIEW**；协议封印暂缓；G18 保持 BLOCKED。

### P0-1 — H1 循环移位置换与协议一致
* `src/relationships/stability.py`：删除 500 次默认与 `[1, n-1]` 范围；固定 5000 次、seed 2027；
  `u_j ~ UniformInteger[block_len, n_fit-block_len]`（两端包含）；`n_fit<=2*block_len` 抛
  `NOT_IDENTIFIABLE`；运行记录含请求/有效/失败次数、seed、block_len、shift_min、shift_max。
* 新增 `tests/test_h1_circular_shift_protocol.py`（11 项）；YAML `rq1_circular_shift` 增强。

### P0-2 — FPR 非劣性改为真正的统计检验
* `src/evaluation/noninferiority.py` 重写：配对 non-overlapping block bootstrap（5000 目标次数，
  10 块），单侧 95% 置信上界（alpha=0.05）；四种指标；block-max 每次重采样重算；状态优先级
  BLOCKED → NOT_IDENTIFIABLE → FAIL → PASS；`margin=null` 保持 `BLOCKED_PENDING_OWNER_DECISION`。
* `tests/test_noninferiority_bootstrap.py`（15 项）；`FPR_NONINFERIORITY_DESIGN.md` §10。

### P1-1 — D/E 五 Seed 聚合顺序冻结
* 先逐 seed 计算 AP 差值再平均；Bootstrap 同一索引作用于标签、参照与全部五个 seed；
  `n_statistical_units=1`；`src/evaluation/statistics.py` 新增 `aggregate_seed_ap_deltas`、
  `paired_block_bootstrap_seed_aggregated_delta`；`tests/test_seed_aggregation.py`（7 项）。

### P1-2 — Cliff's δ 统计单位
* 数据集层只有一个确定性配对差，Cliff's δ 只能取 ±1；bootstrap/seed 非独立样本 →
  判 `NOT_ESTIMABLE`；改用配对 ΔAP + CI + 跨数据集 W/T/L + 方向一致性。
* `src/evaluation/statistics.py::paired_effect_summary`；`docs/EFFECT_SIZE_AND_PAIRED_UNIT_AUDIT.md`；
  `tests/test_effect_size_statistics.py`（7 项）。

### P0-3 — 文档正文同步
* `docs/EXPERIMENT_DESIGN.md` §18、`docs/PAPER1_EXPERIMENT_PREREGISTRATION.md` RV-17…23 记录
  v1.3 定义；`PAPER1_RESEARCH_OBJECTIVES.md` §12.7；SEED/FPR 审计文档补充 v1.3 更新。

### 协议与验收
* YAML 升级为 `p1-nrs-prereg-v1.3.0`，hash `62bdf4c2…df01d`；v1.1.0/v1.2.0 历史 hash 以
  `.retired` 保留；`seal_status` 仍 `DEFERRED_PENDING_REVIEW`。
* 协议验证 **95/95**；语义一致性 **17/17**；完整测试 **321 passed / 1 skipped**；
  G28–G35 **9 PASS + 1 BLOCKED（G18）+ 0 FAIL**。
* 新增：`docs/PREREG_04_BASELINE_AUDIT.md`、`docs/EFFECT_SIZE_AND_PAIRED_UNIT_AUDIT.md`、
  `docs/PREREG_04_SEMANTIC_CONSISTENCY_AUDIT.md`、`docs/PREREG_04_CHANGELOG.md`、
  `docs/PREREG_04_FINAL_REPORT.md`、`results/preregistration/preregistration_verification_v1_3.json`。

---

## 2026-12-09 — P1-NRS-PREREG-05：Acceptance Patch（v1.3.0，未升级版本）

对 ChatGPT 独立复审发现的技术缺陷做有限修补；**未训练、未启动 H1–H4/W2、未重跑 Baseline**。
最终状态 **REVISION_COMPLETE_PENDING_OWNER_DECISION_AND_CHATGPT_REVIEW**；未封印；G18 保持 BLOCKED。

### 修复
* **H1 p 值分母**：要求 5000 次置换全部有效；任一失败 → `NOT_IDENTIFIABLE`、`empirical_p=null`；
  分母固定为 5001；记录 requested/effective/failed/seed/block_len/shift_min/shift_max。
* **FPR 非劣性**：四项指标（abs/rel/burden/block_max）全部必需；空/缺项/未知/NaN/Inf/负值/
  abs-burden 单位不一致 → `INVALID_CONFIGURATION`；`all([])` 路径已消除；仅 U95 全部 ≤ margin
  才 PASS；`margin=null` 仍 `BLOCKED_PENDING_OWNER_DECISION`。
* **H1 正式入口**：`evaluate_stability` 签名不再接受 `n_permutations`/`seed`，从 YAML 读取 5000/2027
  并校验；测试用 `evaluate_stability_testonly`。
* **D/E 五 Seed**：`REQUIRED_SEEDS=(42..46)`；`validate_seed_set` 拒绝缺失/重复/额外 →
  `INCOMPLETE_SEED_SET`；正式入口为 `*_by_seed` 映射接口。
* **版本元数据**：YAML/D1/D2/D3/FPR/SEED/CAPACITY/protocol.py/validate_protocol.py 头部统一
  v1.3.0 / PREREG-05；新增 `--record-hash`（只记录 revision hash，不封印）。
* **语义审计**：S01–S30（30/30），含 H1 分母、失败置换、FPR 空/缺项/单位、D/E 精确 Seed、
  版本元数据与治理状态的实际断言。

### 协议与验收
* 新 revision hash `1a877df9…e55e6`；旧 v1.3.0 hash `62bdf4c2…` 保留为 `.retired`。
* 协议验证 103/103；pytest 355 passed / 1 skipped；G36–G47 = 12 PASS + G18 BLOCKED + 0 FAIL。
* 新增 `docs/PREREG_05_ACCEPTANCE_PATCH_REPORT.md`、
  `results/preregistration/preregistration_acceptance_patch_v1_3.json`。
* 分支 `p1-nrs-acceptance-patch-05` 已推送；**未合并 master**，等待最终复审。

---

## 2026-12-09 — P1-NRS-PREREG-06：模型实现与 GPU 训练（stage 1）

从预注册准备阶段进入实质训练阶段；**未访问 Test、未运行 H1–H4 正式检验、未修改协议治理状态**。

### 训练作用域
* 新增 `configs/training_scope.yaml` 与 `src/training/governance.py`：仅 `MODEL_DEVELOPMENT` /
  `TRAINING_VALIDATION`，仅 `fit/val/calib`，`test_access=false`；训练视图不含 `X_test/y_test`；
  `experiment_authorisation` 仍为 NOT_GRANTED。

### 模型
* A1/A2/A_cap/B1/B2/C1/C2/D1/D2/D3/D4/D4′/E 全部实现并运行；
* A2/A_cap 改为严格自身滞后设计（修复“marginal 变成 conditional”的缺陷）；
* B2 关系评分在 RTX 5080 上用 cuBLAS 批处理（窗口内 float64 标准化，GPU vs CPU max diff ≤ 8.1e-7）；
* 多尺度 32/128/512 + H3/H4 校准集冻结秩融合；
* D/E 五 Seed 42–46 全运行，未复制 seed 42。

### 结果
* SWaT/PSM/MSL 各 1 个 stage-1 run，19 组，完整 run.json / 检查点 / 诊断；
* H1（Fit）：MSL p=2.0e-4（5000 置换、分母 5001、观测 0.4705 vs q95 0.2584）；PSM/SWaT 见
  `results/prereg06/h1/`；
* 独立复算 3/3 PASS；pytest 372 passed / 1 skipped；
* 训练阶段发现 B2 特异性风险：D2/D3/E 与 B2 高相关（0.85–0.995），D4′≈0；需 Test 阶段四族检验。

### 文档
`PREREG_06_TRAINING_READINESS.md`、`PREREG_06_MODEL_IMPLEMENTATION.md`、
`PREREG_06_TRAINING_REPORT.md`、`PREREG_06_EXPERIMENT_RESULTS.md`、
`PREREG_06_FAILURE_ANALYSIS.md`、`PREREG_06_ACCEPTANCE_REPORT.md`、
`PREREG_06_FINAL_FREEZE_DECISION.md`。

### 状态
`TRAINING_STAGE1_COMPLETE_PENDING_CHATGPT_REVIEW`；正式 Test / H2–H4 未授权；
G18 仍 BLOCKED；seal 仍 DEFERRED。

---

## 2026-12-09 — P1-NRS-PREREG-07：五数据集覆盖与 Test 准入准备

**未访问 Test、未运行 H1–H4 正式检验、未修改协议/授权/冻结状态。**

### 数据恢复（W1）
* 新增 P1 数据规格 SMAP（25 通道）与 WADI（127 通道，官方 test CSV 内嵌 label、含 datetime）；
* `src/data/raw_io.py` 支持时间戳/内嵌标签列的删除；预处理与切分完全复用 P1 冻结实现；
* SMAP/WADI 原始 CSV SHA-256 与父工作区 canonical 元数据一致；WADI 标签逐元素比较 0 差异；
* 新增 processed caches 与指纹（`results/prereg07/data_fingerprints.json`）。

### 训练覆盖补齐（W2）
* SMAP 与 WADI 在 RTX 5080 上完成 19 组、多尺度、五 Seed 负对照训练运行；
* WADI 的 B1 设计矩阵约 7.6 GB，改为分块 Gram 累加（数学等价），训练 130 s 完成；
* H1：SWaT/PSM/MSL/SMAP 串行完成；WADI 用同一 shift 表在线程池中并行执行（8 workers，单进程）完成，5000/5000 有效。

### 五数据集诊断与 B2 风险（W3）
* 五数据集统一比较表（`five_dataset_comparison.csv`）与 B2 诊断 JSON；
* 披露 D2/D3/E 与 B2 的相关：SWaT/PSM/WADI 0.84–0.996，SMAP 为负相关；D4′ 五数据集均近 0；
* 明确 H2-D/H2-E 可能失败，禁止改负对照/比较族规避。

### 溯源与准入（W4/W5）
* 协议六个历史版本 hash 全部“声明=独立复算”；当前 `ea2a57f3…`，全部运行使用当前 hash；
* 数据指纹、final_freeze 指纹（`f90fff26…`）归档；
* 新增 FPR 决策材料与 Test 授权申请；G18 仍 `BLOCKED_PENDING_OWNER_DECISION`。

### 状态
`TRAINING_STAGE_COMPLETE_PENDING_TEST_AUTHORIZATION`（若全部 gate 通过）；Test 仍未授权。

---

## 2026-12-09 — P1-NRS-PREREG-07-FINAL-AUDIT：最终准入核验

**未访问 Test、未重训、未重跑 H1、未修改协议/模型/负对照/比较族/历史记录。**

### W0/W4 — 快照与 Git 溯源
* `results/prereg07/final_audit_baseline.json` + `scripts/prereg07_final_audit_snapshot.py`；
  记录审计起点 HEAD `71b3359`、远程引用、30 个关键文件 SHA-256、治理状态、已有 G71–G88、Test 隔离；
* `docs/PREREG_07_FINAL_AUDIT_BASELINE.md`、`docs/PREREG_07_GIT_PROVENANCE_AUDIT.md`；
* 明确区分 `4823c53`（实验结果）/ `89702c6`（验收证据）/ `71b3359`（最终文档）三类提交。

### W1 — P0 数据切分来源审计（关键发现）
* 发现冻结协议与预注册声明 **FB v1.1 90/10**，而实现（`src/data/splits.py` 默认 0.6/0.2）与
  PREREG-06/07 全部训练/H1 运行实际使用 **60/20/20**；
* `scripts/prereg07_final_split_audit.py` 生成 `results/prereg07/split_provenance_audit.{csv,json}`（34 行矩阵）；
* `docs/PREREG_07_SPLIT_PROVENANCE_AUDIT.md`、`docs/PREREG_07_SPLIT_DECISION_REQUEST.md`
  （`OWNER_DECISION = PENDING`，不替负责人选择切分）。

### W2 — 新增 G89 协议切分一致性门
* `src/audit/split_consistency.py`（纯函数规则库，C1–C10）、`scripts/verify_prereg07_g89.py`；
* `tests/test_protocol_split_consistency.py`（14 项：协议/代码不一致、运行覆盖、缓存键缺切分、
  记录缺字段 BLOCKED、同键不同切分、历史协议混用、正确配置 PASS 等）；
* `results/prereg07/g89_split_consistency.json`：**FAIL**（C2/C4/C8 FAIL；C5/C6 BLOCKED）。

### W3 — WADI H1 执行方式审计
* `docs/PREREG_07_WADI_H1_EXECUTION_AUDIT.md`：确认 `thread_pool`、8 workers、shift 表=串行、
  5000/5000、0 失败、seed 2027、分母 5001；**不重跑**；
* `docs/PREREG_07_TRAINING_REPORT.md` 与本文档 W2 段的“多进程/8 进程”表述更正为“线程池”。

### W5/W6 — 决策材料与授权申请
* `docs/PREREG_07_FPR_OWNER_DECISION.md`（四指标、冻结统计方法、空白决策块；`margin = null`）；
* `docs/PREREG_07_FINAL_TEST_AUTHORIZATION_REQUEST.md`（申请非授权；G89 FAIL 列为首个未就绪项）。

### W7 — 最终验收 G89–G93
* `scripts/verify_prereg07_final_audit.py` + `results/prereg07/final_audit_acceptance.json`；
* G89 **FAIL**、G90 **PASS**、G91 **PASS**、G92 **PASS**（材料完整）、G93 **PASS**（申请完整）；
* 原有 G71–G88（`results/prereg07/acceptance.json`）原样保留，不重写；
* `docs/PREREG_07_FINAL_AUDIT_REPORT.md`。

### 状态
`TRAINING_STAGE_BLOCKED_AUDIT_REQUIRED`（切分冲突未解决，见决策请求）；Test 未授权、H2–H4 未运行；
`experiment_authorisation = NOT_GRANTED`、`seal_status = DEFERRED_PENDING_REVIEW`、
`G18 = BLOCKED_PENDING_OWNER_DECISION`、`margin = null` 均未改变。

---

## 2026-12-10 — P1-NRS-PREREG-08：切分纠正、五数据集正式重训、H1 重算、动态误报预算研究

**未访问 Test、未运行 H2–H4、未修改协议 YAML/hash、未修改模型/负对照/比较族。**
**负责人决定：`APPROVED_OPTION_A`（保留 FB v1.1 90/10）。**

### W0 基线快照
* `results/prereg08/baseline_snapshot.json` + `docs/PREREG_08_BASELINE_SNAPSHOT.md`；
* 记录 Git/远程、协议 hash、五数据集指纹、PREREG-06/07 运行与 H1、G71–G93、G18、Test 隔离；
* 历史结果、旧 NPZ/缓存、旧报告全部保留（append-only）。

### W1 切分审计与实现纠正
* `docs/PREREG_08_SPLIT_DECISION_RECONCILIATION.md`：从 npz 数组头、缓存元数据、运行记录、
  H1 输入四条独立链还原实际 60/20/20；确认协议/预注册/设计/溯源/指纹清单五处 90/10；
* `scripts/prereg08_split_audit.py` → `split_audit.json` / `split_decision.json`
  （负责人 APPROVED_OPTION_A）；
* 协议驱动切分：`src/protocol.py::protocol_split`（冻结登记表 + 文本校验）、
  `src/data/splits.py::build_protocol_splits`、`src/data/dataset.py` 默认协议切分
  （`split_scheme="protocol"`，legacy 路径仅用于历史复现）；缓存键含 split_id + 三个比例；
* `docs/PREREG_08_SPLIT_IMPLEMENTATION.md`；
* 五数据集 90/10 缓存：Fit/Calib = 426060/47340、119233/13248、52485/5832、121665/13518、
  706114/78457，全部与目标/预注册/取整规则一致（`cache_build.json`）。

### W1.5 G89 升级
* `src/audit/split_consistency.py` 重写为正式执行门 C1–C11（协议、实现、入口、数组边界、
  run split_id/行数、指纹、H1 输入、同一 Fit、Test 隔离、历史边界）；
* `scripts/verify_prereg08_g89.py` → `results/prereg08/g89_split_consistency.json`：
  训练/H1 重算后 **PASS**（C1–C11 全通过）。

### W2 五数据集正式训练
* `scripts/run_prereg08_training.py`，五个 `prereg08_*` run（GPU RTX 5080）；
* 19 组、D/E 五真实 Seed 42–46、多尺度 32/128/512、H3/H4 融合；无 Val；
* 运行记录新增 `split_id/fit_rows/calibration_rows/test_rows/data_sha256/torch_version`；
* `docs/PREREG_08_TRAINING_REPORT.md`、`training_summary.json`。

### W3 H1 重算
* 五数据集在 90% Fit 上重算（5000/5000，seed 2027，分母 5001，0 失败，p 均为 2.0e-4）：
  SWaT 0.6117 / PSM 0.8186 / MSL 0.5157 / SMAP 0.6515 / WADI 0.6649；
* 新增 `h1_shift_table` 与 `h1_parallel.py`；记录 input Fit SHA-256 与 shift 表 SHA-256；
* `docs/PREREG_08_H1_REPORT.md`、`h1_summary.json`。

### W4 科学审计
* 独立复算 5/5 PASS（GPU/CPU B2 max abs diff 3.15e-6；融合复算 max diff 0）；
* B2 风险重审：90/10 下 B2 仍与 D2/D3/E 高相关（SMAP 仍反向），D4′ 近 0；
  **未修改 B2/负对照/比较族**；`docs/PREREG_08_B2_SCIENTIFIC_RISK.md`。

### W5 动态误报预算研究（探索性）
* `src/evaluation/multiscale_fpr.py`：告警事件合并、FPR/FAR、ESS、尾部可识别性、
  单侧上界、阈值 CI、drift、14 时间尺度可识别性、选择规则、固定/滚动/工况感知三臂；
* 结果：SMAP 无采样间隔 → 全尺度 NOT_IDENTIFIABLE；SWaT 15 min、PSM/MSL 60 min、WADI 15 min；
  固定阈值与滚动校准事件率不同；工况感知臂 NOT_IDENTIFIABLE（无标签，未虚构）；
* `docs/PREREG_08_MULTISCALE_FPR_DESIGN.md`、`PREREG_08_ADAPTIVE_CALIBRATION_AUDIT.md`、
  `PREREG_08_FPR_DECISION_MATERIAL.md`（G18/margin 未改）。

### W6/W7 准入与验收
* `docs/PREREG_08_TEST_READINESS.md`：9 项准入条件中 7 项满足，G18 与 ChatGPT 复审未完成；
* `scripts/verify_prereg08.py` → `results/prereg08/acceptance.json`：
  **G89 PASS + G94–G106 全 PASS**，`final_status = TRAINING_STAGE_COMPLETE_PENDING_CHATGPT_REVIEW`；
* 新增 7 个 PREREG-08 测试文件；`pytest tests` = **437 passed / 1 skipped**；
* 治理未变：`experiment_authorisation=NOT_GRANTED`、`seal_status=DEFERRED_PENDING_REVIEW`、
  `G18=BLOCKED_PENDING_OWNER_DECISION`、`margin=null`、Test 未访问、H2–H4 未运行。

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
