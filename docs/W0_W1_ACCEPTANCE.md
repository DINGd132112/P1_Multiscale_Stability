# W0–W1 ACCEPTANCE REPORT

**Project:** `D:/第三篇论文/P1_Multiscale_Stability/`
**Phase:** W0 + W1 (as required by the execution order)
**Date:** 2026-12-09
**Verdict: W0 = PASS, W1 = PASS. H1–H4 NOT STARTED.**

---

## 1. W0 acceptance

| ID | criterion (from the execution order) | status | evidence |
|---|---|---|---|
| W0.1 | project directory complete (`docs/ configs/ data/manifests/ src/data/ src/baselines/ src/evaluation/ experiments/ tests/ scripts/ results/{raw,tables,figures,audit}`) | **PASS** | directory tree; raw data neither copied nor modified |
| W0.2 | real environment check: Windows, Python, PyTorch, CUDA, GPU model, VRAM, CUDA availability, NumPy/Pandas/scikit-learn, PyPOTS, disk, CPU, RAM; **real GPU matrix operation** | **PASS** | `results/audit/environment_report.md`, `results/audit/environment.json` |
| W0.3 | requirements / lock file, reuse of the installed compatible stack, no core upgrade | **PASS** | `requirements.txt`, `requirements.lock.txt`, `data/manifests/environment.lock.json`; 0 installs performed |
| W0.4 | config, logging, seeding, data versioning, SHA-256 manifest, run IDs, crash recovery, independent recomputation entry, git, unit tests | **PASS** | `src/common/`, `scripts/w1_recompute_metrics.py`, `tests/` (105 passed, 1 skipped), `git log` |

### GPU result (actual, not inferred)

| test | result |
|---|---|
| GPU | NVIDIA GeForce RTX 5080, 15.92 GB, compute capability 12.0, 84 SMs |
| driver / CUDA | 576.88 / torch CUDA build 12.8, cuDNN 90701 |
| CUDA available | True (device count 1) |
| CPU↔GPU 256×256 matmul | max abs diff 4.2e-05 → correctness PASS |
| FP32 4096³ matmul | 22.35 TFLOPS |
| FP16 8192³ matmul | 63.93 TFLOPS |
| MLP forward+backward | loss finite, all parameters received gradients |
| peak GPU allocation during audit | 0.633 GB |

**No CPU substitution was used for training at any point.** The smoke test trained and scored on
`cuda` (recorded per row in `results/tables/w1_smoke_results.csv`).

---

## 2. W1 acceptance

| ID | criterion | status | evidence |
|---|---|---|---|
| W1.1 | SWaT, PSM, MSL actually scanned recursively; multiple versions / duplicates / preprocessed copies checked; attribution by content, not file name | **PASS** | `data/manifests/local_data_inventory.csv` (155 files, 4.811 GB, 2 duplicate groups) |
| W1.2 | version and provenance of each dataset confirmed (length, variables, sampling, timestamps, variable names, label coding, events, official split, source) | **PASS** | `data/manifests/dataset_versions.json`, `docs/DATASET_INVENTORY.md` |
| W1.3 | data-quality audit (NaN, Inf, duplicate timestamps, ordering, constants, extremes, units, label alignment, file continuity) with natural-missing vs label distinction | **PASS (timestamps NOT_EVALUABLE)** | `data/manifests/quality_report.json`, `docs/DATA_QUALITY_AUDIT.md` |
| W1.4 | data protocol frozen: 10 required items, time-unidirectional, train-only fitting | **PASS** | `docs/DATA_PROTOCOL.md` (`p1-data-v1.0`) |
| W1.5 | unified baseline interface + configs + data adapter + model init + single-batch forward + GPU smoke + unified output | **PASS** | `src/baselines/`, `results/audit/w1_baseline_interface.json` (6/6 PASS), `results/tables/w1_smoke_results.csv` (3/3 datasets) |
| W1.6 | evaluation framework: AUROC, AUPRC, precision, recall, F1, event recall, first-detection delay, false alarms per 10k normal steps; matching / merging / repeat-alarm rules defined; independent tests | **PASS** | `src/evaluation/`, `tests/test_metrics.py`, `tests/test_events.py`, `tests/test_calibration.py`, `results/audit/w1_recompute.md` |
| — | no test-label leakage | **PASS** | `docs/DATA_LEAKAGE_AUDIT.md`; automatic prefix-invariance / future-perturbation probes in `results/audit/w1_baseline_interface.json` |
| — | documentation consistent with code | **PASS** | docs reference the actual file paths and measured numbers |

### Leakage and online-constraint verification

| baseline | online declared | prefix invariance | future perturbation | conclusion |
|---|---|---|---|---|
| `ae` | yes | PASS | PASS | causal |
| `lstm_pred` | yes | PASS | PASS | causal |
| `var` | yes | PASS | PASS | causal |
| `statistical` | yes | PASS | PASS | causal |
| `graph_residual` | yes | PASS | PASS | causal |
| `pypots` | **no** | FAIL | FAIL | correctly declared non-online, excluded from online claims |

Independent recomputation of every reported metric from the stored raw scores
(`scripts/w1_recompute_metrics.py`, scikit-learn + plain loops): **all fields match**, maximum
absolute difference `1.1e-16` (tolerance 1e-9). See `results/audit/w1_recompute.md`.

### GPU smoke test (light model: AE, window 8, 3 epochs; threshold at target FPR 1 % on Calib)

| dataset | AUROC | AUPRC(AP) | F1 | event recall | FAR / 10k normal | realised test alarm rate |
|---|---|---|---|---|---|---|
| SWaT | 0.8179 | 0.7117 | 0.2762 | 0.743 (26/35) | 6373.0 | 63.7 % |
| PSM | 0.7068 | 0.5437 | 0.3866 | 0.569 (41/72) | 966.0 | 9.7 % |
| MSL | 0.5659 | 0.1455 | 0.0609 | 0.667 (24/36) | 96.9 | 1.0 % |

This is a **pipeline smoke test, not a performance claim** (light model, 3 epochs, no tuning).

---

## 3. Per-dataset status

| dataset | version | data quality | status | blocking reason |
|---|---|---|---|---|
| **SWaT** | CONFIRMED — 51 vars, 495,000 train / 449,919 test, SHA-256 recorded | no missing, no Inf, 11 constant train columns, 35 labelled events | **PASS** | none. Correction: a pre-existing local manifest claimed 516,600 training rows; the real count is 495,000 (verified twice). |
| **PSM** | CONFIRMED — 25 vars, 132,481 train / 87,841 test | 4,195 missing values in train (0.127 %, natural gaps), 0 missing in test, 72 events | **PASS** | none |
| **MSL** | CONFIRMED — 55 vars, 58,317 train / 73,729 test | no missing, 22 constant train columns, 36 near-stuck channels, low row entropy (71 % duplicate rows within train), test transients far outside the train range | **PASS (with documented caveats)** | none for W1; caveats matter for W2 modelling |

No dataset is **BLOCKED**. None was missing, and no version ambiguity was found: exactly one raw
copy of each dataset exists in the scanned roots.

## 4. Data issues found (carried forward, not hidden)

1. **No timestamps** in any of the three distributed CSV sets → duplicate/out-of-order/continuity
   checks are NOT_EVALUABLE and the sampling interval (SWaT 1 s, PSM/MSL 60 s) is documented
   from provenance only. All durations are labelled as inferred.
2. **SWaT training-row count discrepancy** in a pre-existing local manifest (516,600 vs the
   verified 495,000), explaining the previously produced 473,400-row arrays after a 21,600-row
   warm-up trim.
3. **MSL low entropy**: 71 % duplicate rows within train, 22 constant columns, only two
   strongly varying channels. Exact-row train/test overlap is therefore high (53.9 % on all
   columns) but is a property of low entropy, not evidence of split contamination.
4. **PSM natural missing values** are confined to the unlabelled training split; the test split
   has none, so no missing value can be mistaken for an anomaly label.
5. **Calibration transfer fails at the smoke operating point** on SWaT (1 % target → 63.7 %
   realised) and PSM (→ 9.7 %). Recorded as a W2 diagnostic; the frozen protocol was **not**
   changed and no threshold was tuned on test data.
6. **`numba` is broken** in the shared environment (`initialization of _internal failed`). It is
   unused by this project and was not touched.

## 5. Residual risks

| risk | impact | mitigation |
|---|---|---|
| Calib block is assumed normal (no labels) | thresholds may be systematically off | realised test FPR always reported; W2 calibration diagnostics pre-registered |
| no timestamps | online/duration claims are weaker | all duration statements labelled inferred; row-order assumption documented |
| PyPOTS adapter is not strictly online | cannot be used for online claims | `online_capable=False` stored in every result row; probes verify the flag |
| light smoke model is untuned | smoke metrics are not performance claims | explicitly stated in every table |
| shared environment can drift | reproducibility | exact pins + full freeze + environment audit script |

## 6. Gate decision

* **W0: PASS** (all criteria met, GPU actually exercised).
* **W1: PASS** (all criteria met; timestamp-related checks honestly marked NOT_EVALUABLE rather
  than fabricated; all three datasets CONFIRMED; no dataset BLOCKED).
* **H1–H4: NOT STARTED, and must not be started automatically.** Entry requires the W2-entry
  and H-entry gates in `docs/DECISION_GATES.md`, including explicit user authorisation.
* **Follow-up:** the calibration-transfer failure recorded in §4 item 5 was diagnosed under
  W1.7 — see `docs/W1.7_ACCEPTANCE.md` and `docs/W1.7_CALIBRATION_TRANSFER_DIAGNOSIS.md`. The
  diagnosis did not change any frozen protocol; it proposes a reporting change in
  `docs/W1.7_PROTOCOL_RECOMMENDATION.md`.
* Proposed next step (recommendation only, not executed): see §7.

## 7. Recommendations for H1–H4 (not executed)

**Recommendation 1 — before any H experiment, run W2 as specified in
`docs/DECISION_GATES.md`**: full multi-seed runs of the 6 registered baselines on 3 datasets with
the frozen protocol, so the H-phase has a trustworthy reference. Estimated from the smoke timings
this is GPU-light (the AE trained in 1.6 s and scored 450 k steps in 1.8 s) and is dominated by
the number of combinations, not by compute.

**Recommendation 2 — treat calibration transfer as a first-class W2 deliverable.** The SWaT/PSM
gap between target and realised FPR is large enough that a paper claim based on a nominal FPR
would be indefensible. Report target and realised FPR side by side everywhere, and evaluate
threshold-free metrics (AUPRC/AUROC) as the primary evidence.

**Recommendation 3 — start H1 (multiscale) first**, because it needs only one backbone and a
scale ladder, so it is the cheapest hypothesis to falsify; then H3 (relations) using the static
graph residual baseline already implemented as the ablation anchor; then H2 (probabilistic
score), which depends on a stable backbone; H4 (stability) is an analysis layer over the other
three and should be computed from their frozen configurations, never re-tuned.

**Recommendation 4 — keep the leakage probes mandatory for every new method.** The PyPOTS
finding shows that a plausible-looking detector can be non-causal; the probes caught it
automatically.

## 8. Reproduction

```powershell
$env:PYTHONUTF8=1
cd D:\第三篇论文\P1_Multiscale_Stability
python scripts\w0_environment_audit.py
python scripts\w0_freeze_requirements.py
python -m pytest tests -o addopts="" --tb=short
python scripts\w1_scan_data.py
python scripts\w1_audit.py
python scripts\w1_smoke_baselines.py
python scripts\w1_recompute_metrics.py
python scripts\w1_report_tables.py
python scripts\w0_w1_verify_deliverables.py
```

Expected: environment PASS, 105 tests passed (1 skipped: GPU-absent guard), 6/6 baseline
interfaces PASS, 3/3 dataset smoke, recomputation max abs diff ≤ 1e-9, and the final deliverable
check `all_pass = true` (51 required items, 0 missing, 205 documentation references resolved,
15 numeric cross-checks passed).

## 9. Evidence index

| artefact | path |
|---|---|
| environment report / JSON | `results/audit/environment_report.md`, `results/audit/environment.json` |
| dependency lock | `requirements.txt`, `requirements.lock.txt`, `data/manifests/environment.lock.json` |
| file inventory (+SHA-256) | `data/manifests/local_data_inventory.csv`, `local_data_inventory.json` |
| dataset versions | `data/manifests/dataset_versions.json`, `docs/DATASET_INVENTORY.md` |
| quality audit | `data/manifests/quality_report.json`, `docs/DATA_QUALITY_AUDIT.md` |
| frozen protocol | `docs/DATA_PROTOCOL.md` |
| pre-registration | `docs/PREREGISTRATION.md` |
| baseline protocol | `docs/BASELINE_PROTOCOL.md` |
| decision gates | `docs/DECISION_GATES.md` |
| baseline interface evidence | `results/audit/w1_baseline_interface.json`, `.md` |
| smoke results | `results/tables/w1_smoke_results.csv`, `.md`, `w1_smoke_fpr_sweep.csv` |
| independent recomputation | `results/audit/w1_recompute.json`, `.md` |
| run artefacts | `results/raw/w1_gpu_smoke__*/` |
| logs | `results/logs/` |
| final deliverable check | `results/audit/w0_w1_deliverable_check.json` |
| change history | `docs/CHANGELOG.md` |
