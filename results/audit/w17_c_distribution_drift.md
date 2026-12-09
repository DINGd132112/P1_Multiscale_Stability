# W1.7-C — Normal / joint / correlation / regime drift

Computed from the canonical arrays the full-baseline detectors actually consumed.
Feature shifts are in **Fit-sigma** units. The last four columns describe the **scores**
the detectors produced: Calib vs test-normal, which is the quantity the threshold is
supposed to transfer across.

| dataset | median |shift| Calib vs Fit | median |shift| TestNormal vs Fit | median KS(Calib,TestNormal) | Mahalanobis Calib | Mahalanobis TestNormal | mean |Δcorr| TestNormal vs Calib | const/varies | score KS | score median shift (σ) | score q99 ratio | median test FPR @1% | runs > 2x target |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| MSL | 0.016 | 0.011 | 0.000 | 0.89 | 0.59 | 0.001 | 22/3 | 0.238 | -0.01 | 0.66 | 0.9% | 6% |
| SMAP | 0.017 | 0.014 | 0.000 | 1.21 | 0.18 | 0.016 | 1/0 | 0.343 | -0.22 | 1.11 | 1.9% | 17% |
| PSM | 0.271 | 0.263 | 0.198 | 4.05 | 4.31 | 0.144 | 0/0 | 0.163 | +0.33 | 2.24 | 16.1% | 71% |
| SWAT | 0.017 | 0.152 | 0.016 | 4.12 | 38.55 | 0.109 | 14/6 | 0.678 | +41.61 | 3.41 | 55.4% | 90% |
| WADI | 0.095 | 0.057 | 0.066 | 4.26 | 15319.24 | 0.045 | 30/5 | 0.539 | +15.85 | 1.60 | 3.9% | 80% |

Kolmogorov–Smirnov alone does **not** predict the FPR failure: MSL has the second-highest
score KS yet undershoots its target, because its test scores are *lower* than the
calibration scores (q99 ratio < 1). The sign and the tail ratio matter, not the shape change.

## Regime trajectory (median |z-shift| vs Fit, 10 temporal blocks)

Train blocks show how atypical the calibration tail is; test blocks show how the test
period moves relative to the training period.

| dataset | train[0] | train[1] | train[2] | train[3] | train[4] | train[5] | train[6] | train[7] | train[8] | train[9] | test[0] | test[1] | test[2] | test[3] | test[4] | test[5] | test[6] | test[7] | test[8] | test[9] |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| MSL | 0.04 | 0.02 | 0.02 | 0.01 | 0.04 | 0.02 | 0.03 | 0.03 | 0.03 | 0.02 | 0.04 | 0.02 | 0.01 | 0.01 | 0.02 | 0.03 | 0.03 | 0.03 | 0.02 | 0.07 |
| SMAP | 0.02 | 0.05 | 0.03 | 0.01 | 0.02 | 0.02 | 0.01 | 0.01 | 0.01 | 0.02 | 0.01 | 0.04 | 0.02 | 0.01 | 0.01 | 0.01 | 0.02 | 0.00 | 0.02 | 0.03 |
| PSM | 0.39 | 0.29 | 0.13 | 0.27 | 0.32 | 0.38 | 0.16 | 0.42 | 1.23 | 0.25 | 0.21 | 0.30 | 0.14 | 0.39 | 0.44 | 0.31 | 0.37 | 0.56 | 0.39 | 0.71 |
| SWAT | 0.07 | 0.08 | 0.04 | 0.04 | 0.03 | 0.02 | 0.05 | 0.04 | 0.05 | 0.02 | 0.12 | 0.06 | 0.06 | 0.05 | 0.11 | 1.58 | 0.14 | 0.06 | 0.16 | 0.15 |
| WADI | 0.05 | 0.06 | 0.07 | 0.11 | 0.06 | 0.05 | 0.05 | 0.04 | 0.06 | 0.09 | 0.17 | 0.25 | 0.15 | 0.33 | 0.26 | 0.35 | 0.23 | 0.14 | 0.22 | 0.21 |

## Largest correlation-structure changes (TestNormal vs Calib)

- **MSL**: (0,13) 0.28->0.01; (0,14) 0.28->0.02; (5,11) -0.10->-0.05
- **SMAP**: (4,20) 0.00->0.45; (0,5) -0.15->0.06; (0,6) -0.12->0.07
- **PSM**: (1,2) -0.24->0.43; (9,19) 0.72->0.18; (8,19) 0.71->0.22
- **SWAT**: (38,40) -0.68->0.84; (38,41) -0.69->0.75; (27,40) -0.66->0.77
- **WADI**: (97,99) 0.91->-0.68; (97,103) 0.86->-0.70; (99,101) 0.52->-0.70
