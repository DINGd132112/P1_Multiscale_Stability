# W1.5 — GPU smoke test results

One light model (auto-encoder, 3 epochs, window 8) trained on the frozen Fit block and
evaluated on the official test split. Thresholds are calibrated on the Calib block at a
target FPR of 1 %. This is a pipeline smoke test, **not** a baseline performance claim.

- device used: `cuda` (all rows)

| dataset | AUROC | AUPRC (AP) | precision | recall | F1 | event recall | detected/total | mean delay | FAR / 10k normal | realised calib FPR |
|---|---|---|---|---|---|---|---|---|---|---|
| SWAT | 0.8179 | 0.7117 | 0.1632 | 0.8993 | 0.2762 | 0.743 | 26/35 | 14.62 | 6373.0 | 0.0100 |
| PSM | 0.7068 | 0.5437 | 0.5440 | 0.2999 | 0.3866 | 0.569 | 41/72 | 94.46 | 966.0 | 0.0100 |
| MSL | 0.5659 | 0.1455 | 0.2924 | 0.0340 | 0.0609 | 0.667 | 24/36 | 74.54 | 96.9 | 0.0100 |

## Key observation: calibration transfer

The target false-positive rate (1 % on Calib) is **not** reproduced on the test split for
SWaT and PSM:

| dataset | target FPR | realised alarm rate on test-normal steps |
|---|---|---|
| SWAT | 0.0100 | 0.6373 |
| PSM | 0.0100 | 0.0966 |
| MSL | 0.0100 | 0.0097 |

This is recorded as a W1 finding and a W2 diagnostic. It was **not** used to change the
frozen protocol, and no threshold was tuned on test data.

## Baseline interface verification

- registry entries: 6
- PASS: 6

| baseline | device | online (declared / measured) | prefix invariance | future perturbation |
|---|---|---|---|---|
| ae | cuda | True / True | True | True |
| graph_residual | cpu | True / True | True | True |
| lstm_pred | cuda | True / True | True | True |
| pypots | cuda | False / False | False | False |
| statistical | cpu | True / True | True | True |
| var | cpu | True / True | True | True |

## Operating-point sweep

| dataset | target FPR | AUROC | AUPRC | F1 | event recall | FAR / 10k normal |
|---|---|---|---|---|---|---|
| SWAT | 0.0010 | 0.8179 | 0.7117 | 0.3201 | 0.657 | 4198.8 |
| SWAT | 0.0050 | 0.8179 | 0.7117 | 0.2867 | 0.743 | 5536.2 |
| SWAT | 0.0100 | 0.8179 | 0.7117 | 0.2762 | 0.743 | 6373.0 |
| SWAT | 0.0200 | 0.8179 | 0.7117 | 0.2652 | 0.743 | 6782.8 |
| SWAT | 0.0500 | 0.8179 | 0.7117 | 0.2547 | 0.886 | 7317.4 |
| PSM | 0.0010 | 0.7068 | 0.5437 | 0.0323 | 0.403 | 2.4 |
| PSM | 0.0050 | 0.7068 | 0.5437 | 0.3848 | 0.569 | 946.3 |
| PSM | 0.0100 | 0.7068 | 0.5437 | 0.3866 | 0.569 | 966.0 |
| PSM | 0.0200 | 0.7068 | 0.5437 | 0.3886 | 0.569 | 1011.5 |
| PSM | 0.0500 | 0.7068 | 0.5437 | 0.3798 | 0.569 | 1284.1 |
| MSL | 0.0010 | 0.5659 | 0.1455 | 0.0499 | 0.222 | 13.9 |
| MSL | 0.0050 | 0.5659 | 0.1455 | 0.0534 | 0.472 | 59.4 |
| MSL | 0.0100 | 0.5659 | 0.1455 | 0.0609 | 0.667 | 96.9 |
| MSL | 0.0200 | 0.5659 | 0.1455 | 0.0679 | 0.722 | 152.1 |
| MSL | 0.0500 | 0.5659 | 0.1455 | 0.0930 | 0.889 | 355.5 |
