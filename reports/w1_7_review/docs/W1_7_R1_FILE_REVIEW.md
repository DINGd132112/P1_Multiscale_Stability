# W1.7-R1 — File-level independent review of the W1.7 core reports

**Scope:** `docs/W1.7_CALIBRATION_TRANSFER_DIAGNOSIS.md`, `docs/W1.7_PROTOCOL_RECOMMENDATION.md`,
`docs/W1.7_ACCEPTANCE.md`, `results/audit/w17_g_synthesis.json`, and the A–H module artefacts,
scripts, tables and logs they reference.

**Reviewer stance:** read-only. No W1.7 file was modified; every check below is reproducible from
`reports/w1_7_review/scripts/review_w17_files.py`.

## 1. Artefact inventory

- expected artefacts: **41**
- present: **41**; MISSING: **0**

## 2. Independent recomputation of the central implementation claims

The three claims behind "this is not an implementation defect" were recomputed by this review
with its own loader and scikit-learn (different code path from both the full-baseline project and
the W1.7 audit):

| check | result |
|---|---|
| thresholds reproduced from stored calibration scores | **430/430** exact to 1e-12 (max |diff| 0) |
| FPR from stored threshold + stored test scores | recomputed for all runs (see CSV) |
| AUROC | recomputed with scikit-learn for all runs (see CSV) |

**Caveat (R1-F03):** W1.7-B and the FB project both call `numpy.quantile`, so the independence is
at code-path level, not numerical-primitive level. That is sufficient for an arithmetic check but
must be stated rather than implied.

## 3. Claim cross-check against the JSON artefacts

34 claims registered by the reviewer from the report text were checked against the JSON
they cite: **34/34 match**. No failures.

The dose–response correlation was recomputed independently from the per-run table:
in-house rho = **0.907040** (t-approx p = 0); scipy rho = **0.907040** (p = 6.93e-163); n = 430.

## 4. Attribution-constant audit

The seven constants in `w17_g_synthesis.json` are **post-hoc engineering thresholds**, not
pre-registered statistical criteria: W1.7 was delivered as two commits and the constants were
written after the C/D evidence existed (R1-F07). They are audited here on their merits.

| constant | value | meaning | source | pre-frozen? | outcome-influenced? | review opinion |
|---|---|---|---|---|---|---|
| transfer_ok_multiplier | 2.0 | realised FPR <= 2x target counts as transferring | engineering convention (2x is a common 'same order of magnitude' rule) | no | possibly (chosen after seeing the overshoot spread) | acceptable as a descriptive label; must be named descriptive |
| systematic_shift_se_threshold | 2.0 | threshold gap > 2 bootstrap SE = systematic | standard 2-SE heuristic (approximately 95% under normality) | no | possibly | acceptable, but it is a heuristic: the bootstrap distribution is not normal and the SE is itself estimated |
| ess_low | 0.05 | ESS/n < 5% = effective-sample-size collapse | engineering judgement; no canonical cutoff | no | possibly | acceptable as a flag; the exact 5% is arbitrary and must be reported as such |
| tail_points_low | 10.0 | fewer than 10 effective tail points = not identifiable | rule-of-thumb for a stable 1% quantile | no | possibly | defensible; aligns with the identifiability argument in D |
| corr_delta_high | 0.05 | mean |Δcorr| > 0.05 = structural drift | engineering judgement | no | possibly | weakest constant: WADI sits at 0.0449, i.e. just below it |
| mahalanobis_ratio_high | 2.0 | test/calibration Mahalanobis ratio > 2 | engineering judgement | no | possibly | reject for WADI: the ratio is 3592 because the denominator is numerically degenerate |
| marginal_shift_high | 0.05 | median |shift| > 0.05 Fit-sigma | engineering judgement | no | possibly | acceptable; WADI at 0.0571 is marginal |

### 4.1 Sensitivity of the verdicts to every constant

Grid: 145 (dataset × constant × alternative) points; all constants varied over a
plausible range. **Verdict-level changes: 2**; secondary-cause changes: 3.

| dataset | verdict | overshoot / threshold | gap-SE / threshold | ESS / threshold | corr Δ / threshold | marginal shift / threshold |
|---|---|---|---|---|---|---|
| msl | TRANSFERS | 0.46 | 1.02 | 5.98 | 0.03 | 0.22 |
| smap | TRANSFERS | 0.93 | 1.72 | 4.57 | 0.33 | 0.28 |
| psm | FAILS | 8.04 | 6.24 | 0.14 | 2.87 | 5.25 |
| swat | FAILS | 27.69 | 3.71 | 0.27 | 2.17 | 3.04 |
| wadi | FAILS | 1.93 | 5.56 | 0.08 | 0.90 | 1.14 |

**Decision margins.** A ratio close to 1.0 means the label sits on the boundary. MSL's
`systematic_shift` label is exactly at the boundary (2.04 / 2.0 = 1.02), which is why its
narrative and its indicator disagree (R1-F04). WADI's `corr_delta` (0.90 of the threshold) and
`marginal_shift` (1.14) are also boundary cases; its `mahalanobis_ratio` is not usable at all
(R1-F05).

## 5. Findings

| id | severity | finding | affects the W1.7 conclusion? |
|---|---|---|---|
| R1-F01 | info | All 41 expected W1.7 artefacts exist; none is missing. | no |
| R1-F02 | info | Threshold, FPR and AUROC are independently reproducible from the stored score files. | no (confirms W1.7-B) |
| R1-F03 | info | Independence caveat: both W1.7-B and the FB project call numpy.quantile for the threshold. | no (disclosure only) |
| R1-F04 | major | Attribution text and indicators disagree for the two TRANSFERS datasets: both have systematic_shift = true, yet their primary_cause string says 'no material score shift'. | no on the verdict (TRANSFERS is decided by the FPR rule first); yes on the wording |
| R1-F05 | major | The WADI attribution relies on a numerically unstable Mahalanobis ratio. | no on the WADI verdict (FAILS is driven by FPR + threshold gap), yes on the 'feature drift' secondary-cause wording |
| R1-F06 | major | The dose-response correlation is partly mechanically induced and its p-value is not a valid independence-based significance statement. | direction of the W1.7 conclusion is unaffected; the strength of the stated evidence is overstated (see R2) |
| R1-F07 | major | The seven attribution constants were not pre-frozen before the data were seen. | no if the sensitivity is reported; the report presents them as 'fixed in the script before the outcome table', which is not the same as pre-registered |
| R1-F08 | minor | Evidence grade 'A' used throughout W1.7 has no rubric in the W1.7 documents. | no on conclusions; yes on their formal grading |
| R1-F09 | minor | W1.7-G says 'ten alternative hypotheses ruled out' but one of the ten is recorded as NOT VERIFIABLE. | no (wording) |
| R1-F10 | info | Claim cross-check against the JSON artefacts. | no |
| R1-F11 | info | Attribution sensitivity over the plausible range of every constant. | no (robust at verdict level) |

## 6. Answers to the R1 questions

**A. Is the 430/430 threshold result complete evidence?** Yes, and this review reproduced it
independently (430/430 exact to 1e-12). The only caveat is that both
sides call `numpy.quantile`; the comparison is still a genuine code-path check.

**B. Is the drift evidence statistically adequate?** Feature-level drift (C) and the SE analysis
(D) are adequate. The score-level dose–response (ρ = 0.907) is a *consistency* check, not an
independent confirmation, because the two quantities share the same test-score distribution and
the same calibration quantile (R1-F06). The R2 review quantifies this under clustering.

**C. Are the ESS results over-interpreted?** The ESS collapse is measured with two independent
estimators and is reproducible. Using it as a *contributing factor* is justified. Treating it as
an independent cause is not: WADI's 3.3 effective tail points and PSM's 0.9 mean the 1 % target
**cannot be identified** from a 10 % historical block regardless of drift, which the W1.7 report
does say — so the wording is acceptable, but the two effects are entangled and cannot be separated
in this dataset set.

**D. MSL/SMAP.** Low entropy (MSL) is correctly distinguished from leakage, and SMAP's weak
detection signal is correctly described as a label/signal problem rather than a calibration
problem. Neither is overstated in the reports.

## 7. R1 verdict

**PASS_WITH_LIMITATIONS.** All artefacts exist, the central numeric claims reproduce, and no
finding overturns a W1.7 conclusion. Three limitations must be carried into the final research
protocol: the post-hoc attribution constants (R1-F07), the mechanically-induced dose–response
statistic and its invalid independence-based p-value (R1-F06), and the undefined evidence-grade
labels (R1-F08).
