# W1.7-G — Why the calibrated threshold does not transfer

| dataset | verdict | realised FPR | overshoot | threshold gap (SE) | ESS/n | eff. tail points | feature |shift| test (σ) | Maha ratio | Δcorr | score q99 ratio | grade |
|---|---|---|---|---|---|---|---|---|---|---|---|
| MSL | TRANSFERS | 0.92% | 0.9x | 2.0 | 0.2988 | 17.4 | 0.011 | 0.7 | 0.001 | 0.66 | A |
| SMAP | TRANSFERS | 1.86% | 1.9x | 3.4 | 0.2284 | 30.9 | 0.014 | 0.1 | 0.016 | 1.11 | A |
| PSM | FAILS | 16.07% | 16.1x | 12.5 | 0.0071 | 0.9 | 0.263 | 1.1 | 0.144 | 2.24 | A |
| SWAT | FAILS | 55.38% | 55.4x | 7.4 | 0.0133 | 6.3 | 0.152 | 9.3 | 0.109 | 3.41 | A |
| WADI | FAILS | 3.85% | 3.9x | 11.1 | 0.0042 | 3.3 | 0.057 | 3592.3 | 0.045 | 1.60 | A |

## Attribution (rule-based, constants fixed in the script)

**MSL — TRANSFERS (evidence grade A)**

- primary: no material score shift between calibration and test-normal
- secondary: low effective sample size reduces identifiability but does not bias the point estimate

**SMAP — TRANSFERS (evidence grade A)**

- primary: no material score shift between calibration and test-normal
- secondary: low effective sample size reduces identifiability but does not bias the point estimate

**PSM — FAILS (evidence grade A)**

- primary: systematic shift of the normal score distribution: the calibrated threshold sits far below the quantile required by the test period
- secondary: feature-level marginal/joint/correlation drift between the training period and the test period produces the score shift

**SWAT — FAILS (evidence grade A)**

- primary: systematic shift of the normal score distribution: the calibrated threshold sits far below the quantile required by the test period
- secondary: feature-level marginal/joint/correlation drift between the training period and the test period produces the score shift

**WADI — FAILS (evidence grade A)**

- primary: systematic shift of the normal score distribution: the calibrated threshold sits far below the quantile required by the test period
- secondary: feature-level marginal/joint/correlation drift between the training period and the test period produces the score shift

## Dose–response: tail-ratio vs realised FPR

| group | n runs | Spearman ρ (q99 ratio vs FPR) | p | median q99 ratio | median FPR | share q99>1.5 |
|---|---|---|---|---|---|---|
| all | 430 | 0.907 | 6.9e-163 | 1.48 | 2.29% | 0.50 |
| msl | 86 | 0.511 | 5e-07 | 0.66 | 0.92% | 0.07 |
| smap | 86 | 0.527 | 1.8e-07 | 1.11 | 1.86% | 0.27 |
| psm | 86 | 0.872 | 7.9e-28 | 2.24 | 16.07% | 0.62 |
| swat | 86 | 0.847 | 8.3e-25 | 3.41 | 55.38% | 0.90 |
| wadi | 86 | 0.711 | 1.6e-14 | 1.60 | 3.85% | 0.64 |

Threshold-gap / bootstrap-SE vs realised FPR: Spearman ρ = **0.714** (p = 3.4e-68, n = 430); median gap = **5.2 SE**, and 78% of runs exceed 2 SE.

## Independent ESS cross-check (batch means)

| dataset | IPS ESS/n | batch-means ESS/n |
|---|---|---|
| msl | 0.2988 | 0.0861 |
| smap | 0.2284 | 0.0489 |
| psm | 0.0071 | 0.0101 |
| swat | 0.0133 | 0.0274 |
| wadi | 0.0042 | 0.0044 |

## Hypotheses ruled out

| hypothesis | status | evidence |
|---|---|---|
| threshold arithmetic / off-by-one error | RULED OUT | 430/430 stored thresholds reproduce exactly (max |diff| 0) |
| FPR or AUROC computation error | RULED OUT | max |diff| FPR 0, AUROC 0 |
| quantile convention artefact | RULED OUT | linear/higher/lower conventions move the test FPR by < 1e-4 on every dataset |
| score-direction bug | RULED OUT | 69 inverted runs, concentrated on one dataset ({'smap': 56, 'swat': 6, 'wadi': 3, 'msl': 4}); no detector inverts on all datasets |
| label leakage into the threshold | RULED OUT | 0 runs declare label use; the 13 runs whose leakage.all_passed is False fail only the prefix-consistency component (1e-6 magnitude), not the label / standardisation / threshold components (0 failures) |
| future-information leakage | RULED OUT | 0 future-perturbation failures over 430 runs |
| window-boundary artefact | RULED OUT (as a driver) | 21 of 380 evaluable runs show a spike ratio > 1.5; the worst-calibrating dataset (SWaT) has a median ratio ~1.0 |
| clipping / saturation of standardised inputs | RULED OUT | median share of values beyond the +-20 clip is 0 on every dataset; only 0-1 features exceed 1 % clipped in test |
| too few calibration points (sample size alone) | RULED OUT as the primary cause | iid subsampling shows the threshold SE scales as 1/sqrt(n); observed discrepancies are 2-12 bootstrap SE, so more data cannot close them |
| calibration segment is itself anomalous, not normal | NOT VERIFIABLE (no labels) | the calibration block is assumed normal by protocol; its marginal shift from Fit is measured (0.02-0.27 sigma) but anomaly content cannot be tested |
