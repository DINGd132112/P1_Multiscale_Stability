# DECISION GATES

Gates are explicit, evidence-based checkpoints. A gate is either **PASS** (proceed),
**PARTIAL** (proceed only with the listed caveats, recorded), or **BLOCKED** (stop; diagnose and
report). A gate is never passed by assuming a result that was not measured.

---

## Gate W0 — project initialisation

| # | criterion | evidence required | status |
|---|---|---|---|
| W0-1 | independent project directory with the required structure | directory listing in `docs/W0_W1_ACCEPTANCE.md` | PASS |
| W0-2 | real GPU test (matmul FP32/FP16, CPU/GPU cross-check, forward+backward step) | `results/audit/environment_report.md` | PASS |
| W0-3 | dependency record that reuses the installed stack without upgrading PyTorch/CUDA | `requirements.txt`, `requirements.lock.txt`, `manifests/environment.lock.json` | PASS |
| W0-4 | config, logging, seeding, data versioning, SHA-256 manifests, run ids, crash recovery, independent recomputation, git | `src/common/`, `scripts/w1_recompute_metrics.py`, `git log` | PASS |
| W0-5 | unit tests for the infrastructure | `pytest tests` green | PASS |

**Exit condition:** all W0 criteria PASS → proceed to W1.

---

## Gate W1 — data, protocol, baseline and evaluation framework

| # | criterion | evidence required | status |
|---|---|---|---|
| W1-1 | SWaT, PSM, MSL actually found and scanned recursively, content-verified | `data/manifests/local_data_inventory.csv` | PASS |
| W1-2 | dataset versions and provenance unambiguous (or BLOCKED per dataset) | `data/manifests/dataset_versions.json` | PASS |
| W1-3 | file manifest with SHA-256 | inventory CSV + `DATA_PROTOCOL.md` §2 | PASS |
| W1-4 | data-quality audit completed | `docs/DATA_QUALITY_AUDIT.md` | PASS |
| W1-5 | split protocol frozen with a time-unidirectional protocol and no test-label leakage | `docs/DATA_PROTOCOL.md` + `tests/test_splits.py` | PASS |
| W1-6 | baseline framework exists and every registered baseline passes the interface contract | `results/audit/w1_baseline_interface.json` (6/6 PASS) | PASS |
| W1-7 | a light GPU model completes a smoke test on all three datasets | `results/tables/w1_smoke_results.csv` | PASS |
| W1-8 | evaluation framework implemented and tested | `tests/test_metrics.py`, `tests/test_events.py`, `tests/test_calibration.py` | PASS |
| W1-9 | metrics independently recomputed from stored raw scores | `results/audit/w1_recompute.md` | PASS |
| W1-10 | documentation consistent with code | docs cross-references + `CHANGELOG.md` | PASS |

**Exit condition:** W1 PASS → the H1–H4 phase may be *proposed*. It does not start automatically.

---

## Gate W1.7 — calibration-transfer diagnosis and independent protocol audit

| # | criterion | evidence required | status |
|---|---|---|---|
| W1.7-1 | both projects' files and protocols audited, protocols kept separate | `results/audit/w17_a_protocol_audit.{json,md}` | PASS |
| W1.7-2 | threshold / FPR / AUROC / direction / model-state implementation audited from stored scores | `results/audit/w17_b_score_impl_audit.{json,md}` — 430/430 thresholds exact | PASS |
| W1.7-3 | distribution, joint, correlation and regime drift measured | `results/audit/w17_c_distribution_drift.{json,md}` | PASS |
| W1.7-4 | serial dependence, effective sample size, block bootstrap and tail stability measured | `results/audit/w17_d_tail_stability.{json,md}` | PASS |
| W1.7-5 | MSL duplicate row / window / constant-variable audit | `results/audit/w17_e_msl_entropy.{json,md}` | PASS |
| W1.7-6 | prefix invariance, future perturbation, window boundary and online-ness audited | `results/audit/w17_f_online_audit.{json,md}` | PASS |
| W1.7-7 | cause synthesis with evidence grades and explicit rule-outs | `results/audit/w17_g_synthesis.{json,md}` | PASS |
| W1.7-8 | protocol-change question answered explicitly, without FPR-driven protocol switching | `docs/W1.7_PROTOCOL_RECOMMENDATION.md`, `results/audit/w17_h_protocol_option.{json,md}` | PASS |
| W1.7-9 | every diagnostic independently recomputable | `scripts/w17_run_all.py`, `scripts/w17_verify.py` (23 numeric checks, 0 violations) | PASS |
| W1.7-10 | acceptance report written; no retraining, no protocol modification, no W2/H start | `docs/W1.7_ACCEPTANCE.md` | PASS |

**Exit condition:** W1.7 PASS → the WG can review the protocol recommendation. It does **not**
authorise W2 or the H phase.

---

## Gate W2-entry — before any full multi-seed baseline run

| # | criterion | status |
|---|---|---|
| W2-1 | Gate W0, Gate W1 and Gate W1.7 all PASS | met |
| W2-2 | pre-registration `p1-pre-v1.0` registered before the runs | met |
| W2-3 | training budgets fixed per dataset and recorded in configs | pending |
| W2-4 | failure-log path initialised (`results/logs/failure_log.csv`) | pending |
| W2-5 | **calibration-transfer diagnostics agreed and mandatory in every result table** (realised test FPR, ESS, effective tail points, threshold-gap/SE, score q99 ratio, identifiability flag) — see `docs/W1.7_PROTOCOL_RECOMMENDATION.md` §2 | pending reviewer approval |
| W2-6 | protocol tier labels fixed (P-CAL primary, P-BUDGET diagnostic-only, adaptive rule only if pre-registered) | pending reviewer approval |

---

## Gate H-entry — before starting H1–H4

| # | criterion | status |
|---|---|---|
| H-1 | W2 baseline run set complete for all 3 datasets, or explicitly marked PARTIAL with reasons | pending |
| H-2 | strongest-baseline reference frozen using Fit/Val only | pending |
| H-3 | statistical machinery (block bootstrap, Holm, effect size) implemented and unit-tested | pending |
| H-4 | resource budget confirmed against `results/audit/environment.json` (GPU, RAM, disk) | pending |
| H-5 | W1.7 protocol recommendation reviewed and accepted (or rejected with reasons) | pending |
| H-6 | user authorisation to start the H phase | pending |

---

## Blocking conditions (stop, do not degrade silently)

The following must halt the phase and be reported as BLOCKED:

1. A dataset cannot be found or its version cannot be confirmed.
2. CUDA is unavailable when a GPU run is required (no silent CPU substitution).
3. Raw-file SHA-256 changes (data tampering or replacement).
4. A leakage check fails (prefix invariance / future perturbation / test-label access) for a
   method that claims to be online.
5. Disk or memory insufficiency that would require undocumented downscaling.
6. Failure to reproduce a stored metric within the independent recomputation tolerance
   (1e-9), which indicates a metric bug.

## Reporting rule

Every gate status in this file must be backed by a path that a reviewer can open. A gate marked
PASS without evidence is a documentation defect and must be corrected before the next gate.
