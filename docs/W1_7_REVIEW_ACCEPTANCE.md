# W1.7-R — Acceptance Report

**Work package:** W1.7-R Independent Review & Supplemental Verification (R1–R6)
**Date:** 2026-12-09
**Final status: B — PASS_WITH_LIMITATIONS**

> The core W1.7 conclusion (the calibration failure is a real distribution shift, not an
> implementation defect) is confirmed and strengthened. Three of its evidentiary statements must
> be restated more weakly, and three provenance/documentation defects must be carried into the
> next protocol. No model was trained, no experiment re-run, no frozen file edited, and no W2 /
> H1–H4 work was started.

---

## 1. Acceptance criteria (§十二 of the order)

| criterion | PASS condition | result | evidence |
|---|---|---|---|
| R1 | core conclusions consistent with the actual files | **PASS_WITH_LIMITATIONS** | `reports/w1_7_review/docs/W1_7_R1_FILE_REVIEW.md`, `results/r1_file_review/W1_7_R1_FINDINGS.json` |
| R2 | stratified, clustered and leave-one-out sensitivity completed | **PASS_WITH_LIMITATIONS** | `W1_7_R2_CLUSTER_DEPENDENCE_AUDIT.md`, `results/r2_cluster_analysis/*` |
| R3 | all 13 records classified or explicitly non-reproducible | **PASS** | `W1_7_R3_PREFIX_NUMERICAL_AUDIT.md`, `results/r3_prefix_analysis/*` |
| R4 | all 572 records reconciled | **PASS** | `W1_7_R4_RUN_INDEX_RECONCILIATION.md`, `results/r4_run_reconciliation/*` |
| R5 | executed protocol version traceable | **PASS** | `W1_7_R5_PROTOCOL_VERSION_RECONCILIATION.md`, `results/r5_protocol_reconciliation/*` |
| synthesis | every conclusion has a source | **PASS** | `docs/W1_7_REVIEW_SUPPLEMENT.md` |
| independent recomputation | the main numbers reproduce | **PASS** | 430/430 thresholds exact; two rank implementations agree; index AP == stored AP for 430/430 |
| original protection | frozen files not modified | **PASS** | `results/W1_7_REVIEW_VERIFY.json` protection checks: 0 violations; the one pre-existing uncommitted file in the audited project was last written 07:35:41, five hours before this review started (12:54:54) |
| git | new results independently committed | **PASS** | dedicated W1.7-R commit (this tree) |

## 2. Deliverables

| required | delivered |
|---|---|
| `W1_7_R1_FILE_REVIEW.md` + findings JSON | `reports/w1_7_review/docs/W1_7_R1_FILE_REVIEW.md`, `results/r1_file_review/W1_7_R1_FINDINGS.json` (+ 5 CSVs) |
| `W1_7_R2_CLUSTER_DEPENDENCE_AUDIT.md` + 4 CSVs | `reports/w1_7_review/docs/W1_7_R2_CLUSTER_DEPENDENCE_AUDIT.md`, `results/r2_cluster_analysis/` (run hierarchy, stratified, cluster bootstrap, leave-one-out) |
| `W1_7_R3_PREFIX_NUMERICAL_AUDIT.md` + 3 CSVs | `reports/w1_7_review/docs/W1_7_R3_PREFIX_NUMERICAL_AUDIT.md`, `results/r3_prefix_analysis/` (run details, numeric comparison, decision impact) |
| `W1_7_R4_RUN_INDEX_RECONCILIATION.md` + 3 CSVs + summary JSON | `reports/w1_7_review/docs/W1_7_R4_RUN_INDEX_RECONCILIATION.md`, `results/r4_run_reconciliation/` |
| `W1_7_R5_PROTOCOL_VERSION_RECONCILIATION.md` + 2 CSVs | `reports/w1_7_review/docs/W1_7_R5_PROTOCOL_VERSION_RECONCILIATION.md`, `results/r5_protocol_reconciliation/` |
| `W1_7_REVIEW_SUPPLEMENT.md` | `docs/W1_7_REVIEW_SUPPLEMENT.md` |
| `W1_7_REVIEW_ACCEPTANCE.md` | this file |
| scripts (review, dependence, prefix, reconciliation ×2, verify) | `reports/w1_7_review/scripts/` |
| logs | `reports/w1_7_review/logs/` (execution log) |

Path note: the review workspace is `reports/w1_7_review/` as suggested by the order; the two
documents the order names with an explicit `docs/` path are published under `docs/` so they can
be found exactly where the order says.

## 3. Verification

| check | result |
|---|---|
| required review artefacts present | **28 / 28** (`results/W1_7_REVIEW_VERIFY.json`) |
| cross-module numeric checks | **26 / 26 pass**, 0 failures |
| protection checks (P1 tree, audited project, mtime causality) | **0 violations** |
| unit tests | **158 passed, 1 skipped** in the whole project, of which **16** are the new review tests (`tests/test_w17_review.py`) |
| one-command reproduction | `reports/w1_7_review/scripts/run_all_reviews.py` — all 6 stages exit 0; log in `reports/w1_7_review/logs/review_execution.log` |
| independent recomputation of the R2 correlation from the 430 run records | in-house and scipy agree to machine precision (0.9070395631212634) |
| W1.7 published files unchanged | verified with `git status` on the W1.7 documents, `docs/DATA_PROTOCOL.md` and `w17_g_synthesis.json` — no modification |

Run: `python reports\w1_7_review\scripts\verify_review_results.py`

## 4. Test evidence

```
python -m pytest tests/test_w17_review.py -o addopts="" --tb=short
```

Covers: rank/Spearman against scipy, tie handling, exact binomial sign test, ESS on a known
AR(1) process, cluster bootstrap determinism and direction, the R4 failure classifier, the R3
float32-ulp helper, and the JSON/CSV helpers.

## 5. Five review results (summary)

| package | verdict | key number |
|---|---|---|
| R1 | PASS_WITH_LIMITATIONS | 41/41 artefacts; 430/430 thresholds exact; 34/34 claims match; 11 findings |
| R2 | PASS_WITH_LIMITATIONS | ρ = 0.907 reproducible and robust (5/5 datasets, 26/26 detectors) but a pure location shift alone yields **0.861**; FPR ICC by dataset 0.595 (effective n ≈ 8) |
| R3 | PASS | 13/13 classified **A. NUMERICAL_TOLERANCE**; future perturbation exactly 0; decision impact **0**; exact re-scoring NOT_REPRODUCIBLE (no weights stored) |
| R4 | PASS | 572 = 430 + (71 superseded + 1 duplicate + 47 score-failed + 23 train-failed); index AP == stored AP for 430/430 |
| R5 | PASS | **A. METADATA_ONLY_MISMATCH**; executed v1.1 on 430/430; but eval.yaml is never read and its hash is not recorded |

## 6. Research conclusions: did they change?

| question | W1.7 said | after W1.7-R |
|---|---|---|
| calibration failure real? | yes | **yes (unchanged)** |
| implementation error excluded? | yes | **yes (unchanged, independently reproduced)** |
| distribution drift the main explanation? | yes | **yes, but the mechanism evidence is W1.7-C/D, not the 430-run correlation** |
| effective sample size limits tail estimation? | yes | **yes, and it is inseparable from drift on these datasets** |
| does the 430-run correlation weaken inference? | not addressed | **yes — the p-value is invalid and the magnitude is largely mechanical** |
| do the 13 prefix differences affect the online conclusion? | "numerical, not a driver" | **confirmed, now with tolerance history and a zero decision-impact bound** |
| are the 430 runs traceable? | asserted | **confirmed by config hash + AP match; data fingerprint and git commit are missing per run** |
| does the executed protocol match the reported version? | assumed | **executed v1.1 confirmed; but the version label is stale and eval.yaml cannot be cited as provenance** |

## 7. Unresolved issues (carried forward, not blocking)

1. Concept drift vs covariate drift cannot be separated without re-scoring; the weights no longer
   exist (R3).
2. Drift vs weak identifiability are entangled on PSM/SWaT/WADI.
3. The calibration block's normality remains an assumption (no labels).
4. No timestamps: regime changes are located by row index only.
5. The audited project carries a pre-existing uncommitted change
   (`manifests/final_freeze.json`, mtime 07:35:41) that this review did not cause and did not
   touch; it should be resolved by that project's owner.

## 8. Exit state and stop condition

**Status B — PASS_WITH_LIMITATIONS.** The W1.7 scientific conclusions stand with the
restatements listed in `docs/W1_7_REVIEW_SUPPLEMENT.md` §9.3. The results are now suitable for
submission to the independent reviewer (ChatGPT) for the next-phase decision, together with the
protocol recommendation `docs/W1.7_PROTOCOL_RECOMMENDATION.md`.

**Work stops here.** W2, H1, H2, H3, H4 and any new model training remain not started and are not
authorised by this report. Nothing in the audited project or in the frozen P1 protocols was
modified.
