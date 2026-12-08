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
