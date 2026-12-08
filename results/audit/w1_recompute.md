# W1.6 — Independent recomputation of stored metrics

- run: `w1_gpu_smoke__20261209T013240_176948_0000`
- tolerance (absolute): `1e-09`
- cases: 3
- result: **PASS**

The recomputation uses scikit-learn and plain Python loops, i.e. a code path that is
independent of `src/evaluation`. Labels are only used here for verification.

| dataset | baseline | max abs diff | fields matched | status |
|---|---|---|---|---|
| msl | ae | 0.000e+00 | 13/13 | PASS |
| psm | ae | 1.110e-16 | 13/13 | PASS |
| swat | ae | 1.110e-16 | 13/13 | PASS |

## Field-level detail

### msl / ae

| field | stored | recomputed | abs diff | match |
|---|---|---|---|---|
| auroc | 0.5658719228 | 0.5658719228 | exact | True |
| auprc_ap | 0.1454883654 | 0.1454883654 | exact | True |
| threshold | 5.481585026 | 5.481585026 | exact | True |
| precision | 0.292358804 | 0.292358804 | exact | True |
| recall | 0.03399433428 | 0.03399433428 | exact | True |
| f1 | 0.06090667897 | 0.06090667897 | exact | True |
| fp_steps | 639 | 639 | exact | True |
| far_per_10k_normal | 96.87248912 | 96.87248912 | exact | True |
| n_events | 36 | 36 | exact | True |
| n_detected | 24 | 24 | exact | True |
| event_recall | 0.6666666667 | 0.6666666667 | exact | True |
| mean_first_detection_delay | 74.54166667 | 74.54166667 | exact | True |
| realized_calibration_fpr | 0.0100308642 | 0.0100308642 | exact | True |

### psm / ae

| field | stored | recomputed | abs diff | match |
|---|---|---|---|---|
| auroc | 0.7067652417 | 0.7067652417 | 1.110e-16 | True |
| auprc_ap | 0.5436732191 | 0.5436732191 | exact | True |
| threshold | 5.585990429 | 5.585990429 | exact | True |
| precision | 0.5439666716 | 0.5439666716 | exact | True |
| recall | 0.2999056642 | 0.2999056642 | exact | True |
| f1 | 0.3866430479 | 0.3866430479 | exact | True |
| fp_steps | 6130 | 6130 | exact | True |
| far_per_10k_normal | 965.9628112 | 965.9628112 | exact | True |
| n_events | 72 | 72 | exact | True |
| n_detected | 41 | 41 | exact | True |
| event_recall | 0.5694444444 | 0.5694444444 | exact | True |
| mean_first_detection_delay | 94.46341463 | 94.46341463 | exact | True |
| realized_calibration_fpr | 0.01000150966 | 0.01000150966 | exact | True |

### swat / ae

| field | stored | recomputed | abs diff | match |
|---|---|---|---|---|
| auroc | 0.8178659751 | 0.8178659751 | 1.110e-16 | True |
| auprc_ap | 0.7116654217 | 0.7116654217 | 1.110e-16 | True |
| threshold | 1.099545598 | 1.099545598 | exact | True |
| precision | 0.1631716189 | 0.1631716189 | exact | True |
| recall | 0.8993244357 | 0.8993244357 | exact | True |
| f1 | 0.2762254475 | 0.2762254475 | exact | True |
| fp_steps | 251923 | 251923 | exact | True |
| far_per_10k_normal | 6372.989491 | 6372.989491 | exact | True |
| n_events | 35 | 35 | exact | True |
| n_detected | 26 | 26 | exact | True |
| event_recall | 0.7428571429 | 0.7428571429 | exact | True |
| mean_first_detection_delay | 14.61538462 | 14.61538462 | exact | True |
| realized_calibration_fpr | 0.01000211238 | 0.01000211238 | exact | True |
