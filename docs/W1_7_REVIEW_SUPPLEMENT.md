# W1.7-R — Independent Review & Supplemental Verification (Synthesis)

**Work package:** W1.7-R (R1–R5 + R6)
**Object of review:** W1.7 Calibration Transfer Diagnosis & Independent Protocol Audit
(commits `ac9f6a0`, `5bbfce7`) and, through it, the full-baseline project at `D:/第三篇论文/`.
**Review workspace:** `reports/w1_7_review/` (scripts, results, logs). The two published
documents are this file and `docs/W1_7_REVIEW_ACCEPTANCE.md`.
**Constraints honoured:** no model trained, no experiment re-run, no frozen file edited, no test
label used to choose a statistical method or parameter, no W2 / H1–H4 started.
**Date:** 2026-12-09.

**Final status: B — PASS_WITH_LIMITATIONS.**
The core W1.7 conclusion stands; three of its evidentiary statements must be restated more
weakly, and three provenance/documentation defects must be carried into the next protocol.

---

## 9.1 The five reviews

| work package | result | evidence grade | affects a W1.7 conclusion? |
|---|---|---|---|
| **R1** file-level review of the W1.7 core reports | **PASS_WITH_LIMITATIONS** | **E3** — 41/41 artefacts present; 430/430 thresholds, FPR and AUROC independently reproduced; 34/34 registered claims match their JSON source; 145-point constant-sensitivity grid | **partly** — no conclusion overturned; three evidentiary statements need weaker wording |
| **R2** statistical dependence / sensitivity of the 430-run correlation | **PASS_WITH_LIMITATIONS** | **E3** — rebuilt from run records; two independent rank implementations; dataset / detector / seed / two-way cluster resampling; leave-one-out; mechanical-floor simulation | **yes** — the correlation is reproducible and robust, but `p ≈ 7e-163` is not a valid inference and most of the magnitude is mechanically induced |
| **R3** numerical audit of the 13 prefix-consistency failures | **PASS** | **E2** (class) + **E3** (future-perturbation result) — no model weights exist, so exact re-scoring is impossible; class established from source code, tolerance history, non-monotone pattern, and a controlled FP fixture | **no** — confirms W1.7's "numerical, not a driver"; adds the missing tolerance history and a zero decision-impact bound |
| **R4** reconciliation of 572 index records vs 430 completed runs | **PASS** | **E3** — matching by config hash recorded inside each run's metrics, not by filename; 430 + 142 = 572; AP in the index equals AP stored in the metrics for all 430 | **no** — confirms the 430 are complete and traceable |
| **R5** reconciliation of eval.yaml v1.0/v1.1 against executed runs | **PASS_WITH_LIMITATIONS** | **E3** — git history, code constants, calibration-array lengths and per-run protocol fields all agree | **no** on the science; **yes** on one documentation claim (eval.yaml is never read and its hash is not recorded) |

Evidence grades: E0 none · E1 preliminary observation · E2 several independent supporting
evidences · E3 independent recomputation or multi-method verification.

---

## 9.2 Re-adjudication of the W1.7 conclusions

### 1. Does the calibration failure really exist? — **YES (E3)**

Realised FPR at a 1 % target: SWaT 55.4 %, PSM 16.1 %, WADI 3.9 %, SMAP 1.9 %, MSL 0.9 %
(R1 independently reproduced the underlying thresholds, FPRs and AUROCs for all 430 runs).
The five-dataset pattern is unchanged by this review.

### 2. Is an implementation error sufficiently excluded? — **YES (E3)**

* 430/430 stored thresholds reproduce from the stored calibration scores to 1e-12 (R1, own code);
* FPR and AUROC reproduce exactly (R1);
* zero label-use declarations, zero substantive leakage failures, zero future-perturbation
  failures (R1 + W1.7-B/F, cross-checked).

**Caveat (R1-F03).** Both W1.7-B and the full-baseline project call `numpy.quantile`, so the
independence is at code-path level, not numerical-primitive level. Adequate for an arithmetic
check, but it must be stated rather than implied.

### 3. Is normal-distribution drift still the main explanation? — **YES, but the evidence hierarchy must change (E3/E2)**

The mechanism evidence is:

* feature-level marginal / joint / correlation / regime drift measured on the canonical arrays
  (W1.7-C): SWaT test 0.152 σ with Mahalanobis ×9.35 and Δcorr 0.109; PSM 0.27 σ with Δcorr
  0.144; WADI test-block drift 0.15–0.35 σ vs 0.04–0.11 σ in train; MSL and SMAP stationary;
* threshold gap of 7.4–12.5 bootstrap SE on the three failing datasets (W1.7-D), which is a
  quantity that does **not** share its construction with the realised FPR.

The 430-run correlation between the q99 ratio and the realised FPR is **not** independent
evidence for the mechanism:

* its magnitude is 0.907, while a simulation in which the *only* effect is a location shift
  already produces **0.861** (R2 §7);
* the two quantities are both functions of the same test-normal scores relative to the same
  calibration quantile;
* `p ≈ 7e-163` treats 430 dependent runs as independent observations. The FPR has an ICC of
  0.595 across the five datasets, i.e. an **effective n of about 8** independent observations
  (R2 §5).

**Correct reading:** the correlation is a consistency check. The mechanism claim rests on C+D.

### 4. Does the effective sample size limit the tail estimate? — **YES, and it cannot be separated from drift here (E3)**

* ESS/n is 0.4–1.3 % on PSM/SWaT/WADI; effective tail points at 1 % are 0.9 / 6.3 / 3.3
  (two independent estimators agree within a factor of ~3).
* This means a 1 % target is **not identifiable** from a 10 % historical calibration block even
  if the world were stationary.
* Consequently, on these datasets "drift" and "insufficient effective calibration information"
  are entangled: the data cannot tell us how much of the 55× overshoot would remain with an
  unlimited, equally drifted calibration block. W1.7 states this limitation; R2 confirms it.

### 5. Does the 430-run correlation weaken the original statistical inference? — **YES (E3)**

| statistic | value |
|---|---|
| Spearman rho, pooled (two implementations agree) | 0.90704 |
| within-dataset rank-transformed rho (controls dataset composition) | 0.694 |
| pure-location-shift mechanical floor | **0.861** |
| dataset-cluster bootstrap 95 % CI (5 clusters) | [0.767, 0.924] |
| detector-cluster bootstrap 95 % CI (26 clusters) | [0.877, 0.927] |
| two-way (dataset × detector) pigeonhole bootstrap CI | [0.732, 0.935] |
| leave-one-dataset-out rho range | 0.878 – 0.917 |
| leave-one-detector-out rho range | 0.899 – 0.913 |
| sign test across 5 within-dataset rhos | 5/5 positive, p = 0.0625 |
| sign test across 26 within-detector rhos | 26/26 positive, p = 3.0e-8 |
| ICC of FPR across datasets / effective n | 0.595 / ≈8.3 |
| ICC of q99 ratio across datasets | ≈0.000 (variation is detector-level) |

**What this means.** The relationship is reproducible, positive in every dataset and every
detector, and robust to leave-one-out. But (i) the p-value is invalid, (ii) the magnitude is
largely mechanical, and (iii) the FPR is a dataset-level quantity with ~8 effective
observations, while the q99 ratio is detector-level. The two variables do not share a variance
structure, so the pooled correlation mixes two different sources of variation. **The correct
language is descriptive association, never "dose–response" or a significance claim.**

### 6. Do the 13 prefix differences affect the online conclusions? — **NO (E2/E3)**

* future-perturbation differences are **exactly 0.0 on all 430 runs**;
* the 13 raw prefix failures are 0.3–9 float32 epsilons (3.6e-8 … 1.02e-6), and **pass/fail is
  not monotone in that magnitude** (a 2.86e-6 deviation passed while a 3.6e-8 deviation failed)
  — the signature of the `atol + rtol·|b|` rule, not of a data dependence;
* the tolerance in force when the runs were produced was `atol=1e-8`; it was relaxed to
  `1e-5/1e-4` in commit `10f4077` **after** the 430 runs were launched (`43926e1`), and the
  aggregation layer (`_prefix_verdict`) already overrides such failures;
* source audit: both detectors score a window with constants estimated on the Fit split, under
  `eval()` / `no_grad()`, with no BatchNorm or state update — there is no path for future data;
* decision impact bound: **0** — no test score lies within the recorded deviation of any
  threshold in any of the 13 runs;
* the raw flags are preserved; this review does not overwrite them.

### 7. Are the 430 completed runs complete and traceable? — **YES, with two recorded gaps (E3)**

* 572 = 430 `COMPLETED_SCORED` + 142 difference records: 71 completed-but-superseded re-runs,
  1 exact duplicate registration (index lines 142/143), 47 scoring-stage memory failures,
  23 training-stage memory failures;
* every failed record's (dataset, detector, seed) was subsequently completed successfully —
  no silently dropped failure;
* every stored run's config hash matches exactly one scored index record; the index `headline.ap`
  equals the AP stored in the run's own metrics JSON for **all 430** (provenance test);
* no run is counted twice (430 distinct keys, 430 distinct config hashes);
* **gap 1:** no data fingerprint is stored in the run record;
* **gap 2:** no git commit is stored in the run record.

### 8. Does the executed protocol match the reported version? — **YES (v1.1), but the version cannot be cited from eval.yaml (E3)**

* classification: **A. METADATA_ONLY_MISMATCH**;
* all 430 runs have a calibration array of 10 % of the canonical train (0.099998–0.100005);
* the code constants that drive execution are `loader.SPLITS fit_ratio=0.9`,
  `thresholds.TARGET_FPRS`, `runner.PRIMARY_FPR=0.01` — all corresponding to v1.1;
* the alert-budget protocol (a v1.1 addition) is present in all 430 runs;
* **but** `configs/protocol/eval.yaml` is **never read by any code**, its `version:` string still
  says "1.0", and its header claim *"the hash of this file is recorded in every run"* is **false**:
  no run record contains a protocol hash or version. The declared protocol version therefore
  cannot be verified from a run record; it has to be reconstructed from the stored arrays and the
  code, exactly as this review did.

---

## 9.3 Consequences for Paper 1 (no experiment started)

**Keep the "normal-relationship stability" research line.** Nothing in R1–R5 touches the
hypotheses themselves. The calibration finding is about *evaluation validity*: on three of the
five datasets a nominal FPR cannot be delivered, so any result reported at a nominal operating
point is not comparable across datasets. That constrains reporting, not the research question.

**Keep relationship-estimation stability as the first research question.** The review found no
evidence that the drift mechanism is specific to a detector family (R2: the association is
present in all 26 detectors and all 5 datasets). A relational-stability question is therefore
not undermined — if anything it is the natural candidate, because the drift the W1.7 audit
measures is a *change in the joint/correlation structure*, which is exactly what a relational
stability study would have to model.

**Adjust the reporting requirements** (unchanged in substance from
`docs/W1.7_PROTOCOL_RECOMMENDATION.md`, now with stronger justification):

1. **Mandatory per-table fields:** realised test FPR, calibration ESS, effective tail points,
   threshold bootstrap CI, threshold-gap/SE, score q99 ratio, identifiability flag.
2. **Time-block FPR should become mandatory** for this project: the failure is a *within-test
   regime change* on SWaT (test block 6 at 1.58 σ vs 0.02–0.11 σ elsewhere) and a *persistent
   displacement* on PSM; a single test-period average hides both. (R2/R1 evidence: the FPR is
   dataset- and block-dominated, ICC 0.595.)
3. **ESS and effective tail points must be reported** wherever a low FPR target is claimed:
   with 0.9–6.3 effective tail points, a 1 % target is not identifiable.
4. **The 430-run correlation must not be reported with its p-value.** Report it as a descriptive
   association, with the mechanical floor and the cluster-aware CI.
5. **Record protocol version, protocol hash and git commit in every run record** (R5-F1), and make
   `eval.yaml` either authoritative or explicitly documentation-only.
6. **Record model online and numerical stability** per run: the raw prefix flag, the effective
   verdict, the future-perturbation difference, and a numerical-tolerance field (R3 shows that a
   raw flag without its tolerance is not interpretable).
7. **Do not select or change a protocol because it yields a realised FPR closer to the target**
   (unchanged from W1.7; R2/R3 give further support).

**What must be restated in the W1.7 record (not edited here):**

| W1.7 statement | required restatement |
|---|---|
| "ρ = 0.907 (p ≈ 7e-163)" | descriptive association; p not valid; mechanical floor 0.861 |
| "dose–response" | "consistency check" — the mechanism evidence is C and D |
| "evidence grade A" on all five datasets | re-graded under an explicit E0–E3 rubric (R1-F08) |
| MSL/SMAP "no material score shift" | their `systematic_shift` indicator is `true` (2.04 / 3.44 SE); the text contradicts the indicator (R1-F04) |
| WADI "feature/correlation drift" | rests on a numerically degenerate Mahalanobis ratio of 3592; the support is marginal shift 0.0571 vs a 0.05 constant (R1-F05) |
| "13 prefix-consistency failures … numerical" | correct, and now supported: tolerance history × non-monotone pattern × zero future perturbation × zero decision impact (R3) |
| "430 completed runs" | correct and traceable, but the project records neither data fingerprints nor git commits per run (R4) |

---

## 9.4 Unresolved issues carried forward

1. **Concept drift vs covariate drift** cannot be separated without re-scoring, and the weights
   are gone (R3), so a controlled re-scoring study would be a new work package.
2. **Drift vs weak identifiability** are entangled on PSM/SWaT/WADI; no dataset in this set has
   a stationary normal period long enough to isolate them.
3. **The calibration block's normality** remains an assumption (no labels).
4. **No timestamps** — the regime changes can be located by row index but not dated.
5. **Protocol provenance** is indirect (array lengths + code constants), and
   `manifests/final_freeze.json` in the audited project has a pre-existing uncommitted
   modification (mtime 07:35:41, five hours before this review started at 12:54:54) which this
   review did not cause and did not touch.

---

## 9.5 Reproduction

```powershell
$env:PYTHONUTF8=1
cd D:\第三篇论文\P1_Multiscale_Stability

python reports\w1_7_review\scripts\review_w17_files.py          # R1
python reports\w1_7_review\scripts\analyze_run_dependence.py     # R2
python reports\w1_7_review\scripts\audit_prefix_numerics.py      # R3
python reports\w1_7_review\scripts\reconcile_run_index.py        # R4
python reports\w1_7_review\scripts\reconcile_protocol_version.py # R5
python reports\w1_7_review\scripts\verify_review_results.py      # cross-checks + protection
python -m pytest tests\test_w17_review.py -o addopts="" --tb=short
```

All scripts are read-only with respect to `D:/第三篇论文/` and to every W1.7 artefact.
