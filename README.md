# P1 — Multiscale Probabilistic Relational Modeling

Independent research project for **W0–W1** of Paper 1. It establishes the environment, the
audited data, the frozen data protocol, the baseline framework and the evaluation framework
before any hypothesis experiment is started.

* **Phase:** W0 PASS, W1 PASS
* **Protocol:** `p1-data-v1.0` (`docs/DATA_PROTOCOL.md`), frozen
* **Pre-registration:** `p1-pre-v1.0` (`docs/PREREGISTRATION.md`), registered, not executed
* **No H1–H4 experiment has been run.**

## Project layout

```
docs/                 objective, pre-registration, data protocol, baseline protocol,
                      decision gates, acceptance, changelog, data audit reports
configs/              base.yaml, datasets/*.yaml, baselines/*.yaml, smoke.yaml
data/manifests/       local_data_inventory.csv|json, dataset_versions.json,
                      quality_report.json, environment.lock.json, raw_file_hashes.json
data/processed/       derived cached arrays (gitignored; rebuildable from raw)
src/common/           paths, config, logging, seeding, hashing, run context
src/data/             dataset specs, raw IO, quality audit, splits, causal scaling
src/baselines/        unified interface + AE, LSTM predictor, VAR, statistical,
                      graph residual, PyPOTS adapter, registry
src/evaluation/       point metrics, event metrics, calibration, result bundle
experiments/          experiment definitions for W2+ (empty at W0–W1)
scripts/              W0/W1 audit + smoke + recomputation entry points
tests/                unit tests (metrics, events, splits, scaling, quality, baselines, ...)
results/              audit/, tables/, figures/, raw/, logs/
```

## Quick start

The project reuses the pre-installed GPU environment and installs nothing:

```
interpreter : D:\Anaconda\python.exe   (CPython 3.9.13)
torch       : 2.7.0.dev20250227+cu128  (CUDA 12.8, sm_120 verified)
```

Reproduce the W0–W1 evidence (from the project root):

```powershell
$env:PYTHONUTF8=1

# W0
python scripts/w0_environment_audit.py        # results/audit/environment_report.md
python scripts/w0_freeze_requirements.py      # requirements*.txt + manifests/environment.lock.json
python -m pytest tests -q                     # 107 unit tests

# W1
python scripts/w1_scan_data.py                # data/manifests/local_data_inventory.csv
python scripts/w1_audit.py                    # dataset_versions.json + quality_report.json + docs
python scripts/w1_smoke_baselines.py          # interface check + GPU smoke on 3 datasets
python scripts/w1_recompute_metrics.py        # independent metric recomputation
python scripts/w1_report_tables.py            # markdown views of the result tables
python scripts/w0_w1_verify_deliverables.py   # final deliverable/numeric cross-check

# W1.7 — calibration-transfer diagnosis (read-only on the full-baseline project)
python scripts/w17_run_all.py                 # runs W1.7-A .. W1.7-H in order
python scripts/w17_verify.py                  # 24 artefacts + 23 numeric checks + read-only check

# W1.7-R — independent review (read-only on W1.7 and on the full-baseline project)
python reports/w1_7_review/scripts/run_all_reviews.py     # R1..R5 + verification
python -m pytest tests/test_w17_review.py -o addopts=""   # 16 review tests

# P1-NRS-PREREG-01 — Paper 1 preregistration (no training)
python scripts/audit_environment_prereg.py    # non-destructive environment audit
python scripts/build_data_fingerprints.py     # canonical data fingerprints + split boundaries
python scripts/validate_protocol.py           # sealed protocol: fields / consistency / hash
python scripts/validate_data.py               # data fingerprints / splits / label integrity

# P1-NRS-PREREG-02 — directed revision (three layers, H2 families, events, quantile audit)
python scripts/build_revision_baseline.py           # baseline, 430-run composition, quantile/ACF audit
python scripts/validate_protocol.py                 # revised protocol: 51 checks, revision hash
python scripts/audit_preregistration_consistency.py # five-file cross-consistency (29 checks)
python scripts/verify_preregistration.py            # G0-G14 acceptance (15 gates)

# P1-NRS-PREREG-03 — statistical definitions, event matching, FPR/capacity audits (v1.2.0)
python scripts/build_revision03_baseline.py             # PREREG-03 baseline + old hash record
python scripts/validate_protocol.py                     # protocol v1.2.0: 78 checks, revision hash
python scripts/audit_preregistration_03_consistency.py  # four-layer consistency (33 checks)
python scripts/verify_preregistration_03.py             # G15-G27 acceptance (1 BLOCKED: FPR margin)

# P1-NRS-PREREG-04 — H1 permutation, one-sided FPR test, seed aggregation, effect size (v1.3.0)
python scripts/validate_protocol.py                     # protocol v1.3.0: 95 checks, revision hash
python scripts/audit_preregistration_04_semantics.py    # semantic consistency S01-S17 (17 items)
python scripts/verify_preregistration_04.py             # G28-G35 acceptance (G18 BLOCKED)

# P1-NRS-PREREG-05 — acceptance patch (H1 p-value denominator, FPR guards, exact seeds)
python scripts/validate_protocol.py --record-hash          # revision hash only (NOT a seal)
python scripts/verify_acceptance_patch_05.py               # S01-S30 + G36-G47 acceptance evidence

# P1-NRS-PREREG-06 — model implementation and GPU training stage 1 (RTX 5080)
python scripts/run_prereg06_training.py --datasets msl psm swat   # Fit/Val/Calib only, no Test
python scripts/run_prereg06_h1.py --datasets msl psm swat         # frozen H1 on Fit
python scripts/summarize_prereg06.py
python scripts/build_prereg06_tables.py
python scripts/prereg06_report_tables.py
python scripts/independently_recompute_prereg06.py
python scripts/verify_prereg06.py

# P1-NRS-PREREG-07 — five-dataset coverage and test-authorization preparation
python scripts/prereg07_data_recovery.py        # SMAP/WADI raw identity + P1 caches + fingerprints
python scripts/run_prereg06_training.py --datasets smap wadi
python scripts/run_prereg06_h1.py --datasets smap
python scripts/run_prereg07_h1_parallel.py --dataset wadi --workers 8
python scripts/prereg07_baseline_audit.py
python scripts/prereg07_provenance.py
python scripts/prereg07_summary.py
python scripts/verify_prereg07.py               # G71-G88 acceptance

# P1-NRS-PREREG-07-FINAL-AUDIT — final admission audit (G89-G93)
python scripts/prereg07_final_split_audit.py    # W1 split provenance audit (read-only)
python scripts/verify_prereg07_g89.py           # G89 protocol split consistency (currently FAIL)
python scripts/prereg07_final_audit_snapshot.py # W0 initial-state snapshot
python scripts/verify_prereg07_final_audit.py   # G89-G93 final admission acceptance

# P1-NRS-PREREG-08 — split correction, five-dataset formal retraining, H1, multiscale FPR
python scripts/prereg08_baseline_snapshot.py    # W0 baseline snapshot
python scripts/prereg08_split_audit.py          # W1 read-only split reconciliation
python scripts/prereg08_data_prepare.py         # build the five 90/10 processed caches
python scripts/run_prereg08_training.py         # five-dataset training on the 90/10 split
python scripts/run_prereg08_h1.py --datasets swat psm msl smap   # frozen H1 (serial)
python scripts/run_prereg08_h1_parallel.py --dataset wadi --workers 8  # threaded WADI H1
python scripts/prereg08_independent_recompute.py # GPU/CPU + fusion recomputation
python scripts/prereg08_b2_risk.py              # B2 negative-control risk re-audit
python scripts/prereg08_multiscale_fpr_study.py # FPR/FAR time-scale research
python scripts/prereg08_summary.py              # training/H1 summaries
python scripts/verify_prereg08_g89.py           # G89 C1-C11 formal execution gate
python scripts/verify_prereg08.py               # G94-G106 final acceptance
```

Everything is written under `results/`; raw data is only ever read.

## What is frozen

| artefact | file | version |
|---|---|---|
| data protocol | `docs/DATA_PROTOCOL.md` | `p1-data-v1.0` |
| baseline protocol | `docs/BASELINE_PROTOCOL.md` | `p1-baselines-v1.0` |
| pre-registration | `docs/PREREGISTRATION.md` | `p1-pre-v1.0` |
| decision gates | `docs/DECISION_GATES.md` | — |

Changing any frozen item requires a new version, a `CHANGELOG.md` entry, and re-running the
audits. Changes made after inspecting test results are prohibited.

## Status snapshot

| item | status | evidence |
|---|---|---|
| W0 | **PASS** | `results/audit/environment_report.md`, `git log` |
| W1 | **PASS** | `docs/W0_W1_ACCEPTANCE.md` |
| W1.7 | **PASS** — calibration-transfer diagnosis complete | `docs/W1.7_ACCEPTANCE.md`, `docs/W1.7_CALIBRATION_TRANSFER_DIAGNOSIS.md` |
| W1.7-R | **PASS_WITH_LIMITATIONS** — independent review of W1.7 | `docs/W1_7_REVIEW_ACCEPTANCE.md`, `docs/W1_7_REVIEW_SUPPLEMENT.md` |
| P1-NRS-PREREG-01 | **PAPER1_PREREGISTRATION_READY** — preregistration, no experiments authorised | `docs/ACCEPTANCE_REPORT.md`, `docs/PAPER1_EXPERIMENT_PREREGISTRATION.md` |
| P1-NRS-PREREG-02 | **REVISION_COMPLETE_PENDING_CHATGPT_REVIEW** — directed revision, seal deferred | `docs/PREREGISTRATION_REVISION_AUDIT.md`, `docs/ACCEPTANCE_REPORT.md` |
| P1-NRS-PREREG-03 | **REVISION_COMPLETE_PENDING_OWNER_DECISION_AND_CHATGPT_REVIEW** — H1/seed/event/FPR/capacity revision (v1.2.0); FPR margin blocked | `docs/PREREGISTRATION_REVISION_03_AUDIT.md`, `docs/ACCEPTANCE_REPORT.md` |
| P1-NRS-PREREG-04 | **REVISION_COMPLETE_PENDING_OWNER_DECISION_AND_CHATGPT_REVIEW** — H1 permutation/FPR one-sided test/seed aggregation/effect size (v1.3.0); G18 blocked | `docs/PREREG_04_FINAL_REPORT.md`, `docs/PREREG_04_SEMANTIC_CONSISTENCY_AUDIT.md` |
| P1-NRS-PREREG-05 | **ACCEPTANCE_PATCH_COMPLETE_PENDING_CHATGPT_REVIEW** — H1 input lock + FPR guards | `docs/PREREG_05_ACCEPTANCE_PATCH_REPORT.md` |
| P1-NRS-PREREG-06 | **TRAINING_STAGE1_COMPLETE_PENDING_CHATGPT_REVIEW** — models + GPU training stage 1 (3 datasets) | `docs/PREREG_06_TRAINING_REPORT.md`, `docs/PREREG_06_ACCEPTANCE_REPORT.md` |
| P1-NRS-PREREG-07 | **TRAINING_STAGE_COMPLETE_PENDING_TEST_AUTHORIZATION** (as recorded by G71-G88) — five datasets trained, H1 5/5, Test not accessed | `docs/PREREG_07_ACCEPTANCE_REPORT.md`, `results/prereg07/acceptance.json` |
| P1-NRS-PREREG-07-FINAL-AUDIT | **TRAINING_STAGE_BLOCKED_AUDIT_REQUIRED** — **G89 FAIL**: protocol declares FB v1.1 90/10 but implementation and all training-stage runs used 60/20/20; owner decision pending | `docs/PREREG_07_FINAL_AUDIT_REPORT.md`, `results/prereg07/final_audit_acceptance.json`, `docs/PREREG_07_SPLIT_DECISION_REQUEST.md` |
| P1-NRS-PREREG-08 | **TRAINING_STAGE_COMPLETE_PENDING_CHATGPT_REVIEW** — split corrected to protocol-driven 90/10, five datasets retrained, H1 recomputed (5/5, p=2.0e-4), recompute 5/5 PASS, G89 PASS, G94–G106 PASS; G18 margin still blocked, Test still NOT_GRANTED | `docs/PREREG_08_ACCEPTANCE_REPORT.md`, `results/prereg08/acceptance.json`, `docs/PREREG_08_TEST_READINESS.md` |
| SWaT / PSM / MSL | CONFIRMED / CONFIRMED / CONFIRMED | `data/manifests/dataset_versions.json` |
| GPU | RTX 5080, 15.92 GB, CUDA available, matmul + autograd verified | `results/audit/environment.json` |
| baselines | 6/6 interface PASS, 1 declared non-online (PyPOTS) | `results/audit/w1_baseline_interface.json` |
| GPU smoke | 3/3 datasets | `results/tables/w1_smoke_results.csv` |
| metrics | independently recomputed, max abs diff 1.1e-16 | `results/audit/w1_recompute.md` |
| W2 / H1–H4 | **NOT STARTED** | gate pending in `docs/DECISION_GATES.md` |

## Known limitations (carried forward)

1. The distributed CSVs have **no timestamps**: duplicate/order/continuity checks are
   NOT_EVALUABLE and the sampling interval is documented, not measured.
2. No labelled validation/calibration split is distributed; Val and Calib are carved from the
   official training split and Calib is *assumed* normal.
3. The calibration FPR does not transfer to test on SWaT/PSM at the smoke-test operating point
   (`docs/DATA_PROTOCOL.md` §4) — every future result must report the realised test FPR.
4. PyPOTS `anomaly_detection` wrappers only emit binary decisions in v1.5; the adapter scores
   with the imputation model's reconstruction error and is not strictly online.
5. `numba` is broken in the shared environment (unrelated to this project, unused here).

Do not start W2+ or H1–H4 without passing the gates in `docs/DECISION_GATES.md`.
