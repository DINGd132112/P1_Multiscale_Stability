# W1.7-B — Implementation, threshold and model-state audit

Audited **430** stored full-baseline runs (5 datasets x 26 detectors x seeds) and 3 P1 smoke runs, entirely from stored scores.

## 1. Threshold and FPR recomputation

| check | result |
|---|---|
| stored threshold == (1-alpha) quantile of calibration scores (5 alpha levels) | 430/430 exact (max |diff| = 0) |
| stored test FPR == recomputed test FPR | max |diff| = 0 |
| stored AUROC == recomputed AUROC | max |diff| = 0 |
| alert-budget thresholds == test-score quantiles (transductive) | 0 deviations |

**Conclusion:** thresholds and FPRs are implemented exactly as documented. The calibration
failure is therefore not an arithmetic or off-by-one defect.

## 2. Score direction and model state

| check | value |
|---|---|
| runs with inverted direction (AUROC < 0.5) | 69 |
| runs near chance (AUROC < 0.55) | 113 |
| runs declaring label use | 0 |
| runs with leakage.all_passed == False | 13 |
|   of which: prefix-consistency component | 13 |
|   of which: substantive leakage components | 0 |
| online==offline score mismatch | 0 |
| OFFLINE-declared runs | 25 |

Online capability distribution: BOTH: 405, OFFLINE: 25

## 3. Quantile-convention sensitivity and score saturation

A threshold convention difference (linear vs higher vs lower quantile) should be negligible
if the tail is dense and continuous. Large values mean the operating point is unstable.

| dataset | median FPR shift (higher-linear) | median convention spread | median unique-score fraction | median tie fraction above threshold | median fraction at max score | median AUROC |
|---|---|---|---|---|---|---|
| MSL | 86 | -0.0000 | 0.0000 | 0.9177 | 0.0670 | 0.0000 | 0.5765 |
| SMAP | 86 | -0.0000 | 0.0001 | 0.8330 | 0.0038 | 0.0000 | 0.4496 |
| PSM | 86 | -0.0000 | 0.0000 | 1.0000 | 0.0000 | 0.0000 | 0.7115 |
| SWAT | 86 | -0.0000 | 0.0000 | 1.0000 | 0.0000 | 0.0000 | 0.8271 |
| WADI | 86 | -0.0000 | 0.0000 | 0.9978 | 0.0000 | 0.0000 | 0.6064 |

## 4. P1 smoke runs (separate protocol, 20 % calibration)

P1 calibrates with the `higher` quantile convention (`src/evaluation/calibration.py`),
so the recomputation uses the same convention.

| dataset | n_calib | n_test | threshold stored | threshold recomputed | |diff| | test FPR recomputed | AUROC recomputed | online_capable |
|---|---|---|---|---|---|---|---|---|
| msl | 11664 | 73729 | 5.48159 | 5.48159 | 0 | 0.0097 | 0.5659 | True |
| psm | 26496 | 87841 | 5.58599 | 5.58599 | 0 | 0.0966 | 0.7068 | True |
| swat | 94680 | 449919 | 1.09955 | 1.09955 | 0 | 0.6373 | 0.8179 | True |
