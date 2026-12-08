# OBJECTIVE — P1 Multiscale Probabilistic Relational Modeling

**Project codename:** `P1_Multiscale_Stability`
**Phase covered by this document set:** W0–W1 only
**Status:** W0 PASS, W1 PASS (see `docs/W0_W1_ACCEPTANCE.md`)

---

## 1. Research objective

The long-term objective of Paper 1 is to determine, with measurements that can be defended,
**whether anomalies in multivariate telemetry are better explained by multiscale temporal
structure, by explicit inter-variable relational structure, and by a probabilistic
(normal-score-distribution) formulation, than by current single-scale / point-score detectors —
and how stable that advantage is across datasets and seeds.**

The model family is *not* presupposed. Diffusion models, complex relational probability models,
Long+Short joint training, multiscale training and multi-view fusion are all **out of scope for
W0–W1** and must not be started in this phase.

## 2. Scope of the current phase (W0–W1)

### W0 — project initialisation

| item | deliverable | status |
|---|---|---|
| W0.1 | independent project directory with the required structure; raw data neither copied nor modified | done |
| W0.2 | real environment audit incl. GPU matrix-multiplication and autograd test | done — `results/audit/environment_report.md`, `results/audit/environment.json` |
| W0.3 | dependency management reusing the existing compatible installation, no core upgrades | done — `requirements.txt`, `requirements.lock.txt`, `manifests/environment.lock.json` |
| W0.4 | unified config, logging, seeding, data versioning, SHA-256 manifests, run ids, crash recovery, independent recomputation entry, git, unit tests | done |

### W1 — data discovery, audit, protocol, baseline and evaluation framework

| item | deliverable | status |
|---|---|---|
| W1.1 | recursive content-verified scan of the local data; inventory with SHA-256 | done — `data/manifests/local_data_inventory.csv` |
| W1.2 | version / provenance confirmation for SWaT, PSM, MSL | done — `data/manifests/dataset_versions.json`, `docs/DATASET_INVENTORY.md` |
| W1.3 | data-quality audit | done — `data/manifests/quality_report.json`, `docs/DATA_QUALITY_AUDIT.md` |
| W1.4 | frozen data protocol | done — `docs/DATA_PROTOCOL.md` (`p1-data-v1.0`) |
| W1.5 | baseline framework + GPU smoke test on all three datasets | done — `src/baselines/`, `results/tables/w1_smoke_results.csv`, `results/audit/w1_baseline_interface.json` |
| W1.6 | evaluation framework with independent tests | done — `src/evaluation/`, `tests/`, `results/audit/w1_recompute.md` |

## 3. Non-goals for this phase (explicitly prohibited)

* Starting a diffusion model, a complex relational probabilistic model, Long+Short joint
  training, multiscale formal training, or multi-view fusion.
* Starting Paper 2.
* Modifying raw data or any other project's data/environment.
* Using test labels for calibration, preprocessing, relation estimation, threshold choice,
  feature screening or model selection.
* Changing the experimental protocol after inspecting test results.
* Substituting synthetic data for real data.
* Switching the model route / provider.
* Full multi-seed training of every baseline (a single light-model smoke test is required and
  sufficient at W1).

## 4. Hard rules

1. **Evidence over claims.** Every number is produced by a script in `scripts/` that writes a file
   under `results/` or `data/manifests/`. No paper-reported numbers are presented as measured
   results.
2. **Data integrity.** Raw data read-only. Repairs, if ever needed, are logged with rule, reason
   and impact.
3. **No leakage.** Enforced by the frozen protocol and by the automated probes (prefix
   invariance, future perturbation, calibration-source checks).
4. **No silent degradation.** If the GPU or a dataset is unavailable, the work package is marked
   BLOCKED with a diagnosis — never silently downgraded to CPU or to a substitute dataset.
5. **Deterministic models get no invented seed variance.** Only stochastic (neural) models are
   run over seeds 42–46.
6. **Failure logs are append-only.**
7. **Stop before the mainline.** W2+ and H1–H4 are not started automatically; they require the
   W0–W1 gate to pass and the planned work to be confirmed.

## 5. Deliverables of this phase

1. `P1_Multiscale_Stability/` project directory (this tree).
2. `results/audit/environment_report.md` + `environment.json`.
3. `data/manifests/local_data_inventory.csv` (+ `.json`).
4. `docs/DATA_QUALITY_AUDIT.md` + `data/manifests/quality_report.json`.
5. `docs/DATA_PROTOCOL.md` (frozen).
6. `docs/PREREGISTRATION.md`.
7. `src/baselines/` unified baseline framework (AE, LSTM predictor, VAR, statistical, graph
   residual, PyPOTS adapter).
8. GPU smoke test results: `results/tables/w1_smoke_results.csv`,
   `results/tables/w1_smoke_fpr_sweep.csv`, `results/audit/w1_baseline_interface.json`.
9. Evaluation framework `src/evaluation/` + independent recomputation
   `scripts/w1_recompute_metrics.py`.
10. Test results (`tests/`, 100+ unit tests).
11. `docs/W0_W1_ACCEPTANCE.md`.
12. H1–H4 implementation recommendations for the next phase.

## 6. Current status

* **W0: PASS.** GPU verified with real FP32/FP16 matrix products and a training step;
  dependencies pinned; git initialised; unit tests green.
* **W1: PASS.** All three datasets scanned, version-confirmed and audited; protocol frozen;
  baseline framework established; GPU smoke test completed on SWaT, PSM and MSL; evaluation
  framework tested and independently verified.
* **Per-dataset:** SWaT CONFIRMED, PSM CONFIRMED, MSL CONFIRMED (all with documented
  limitations, chiefly the absence of timestamps).
* **H1–H4:** pre-registered, **not started**. Entry requires the W0–W1 gate to be accepted as PASS.

See `ACCEPTANCE` details in `docs/W0_W1_ACCEPTANCE.md` and the change history in
`docs/CHANGELOG.md`.
