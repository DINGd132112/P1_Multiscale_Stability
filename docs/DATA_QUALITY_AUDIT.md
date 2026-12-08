# W1.3 — Data quality audit

All numbers below were computed from the raw distributed files. Label vectors are used
**only** for audit accounting here; they are never used as model input, for preprocessing,
for feature selection, for threshold selection or for model selection.

## SWaT   (51 variables)

### Missing values and non-finite values

| split | rows | total missing | missing rate | columns affected | Inf count |
|---|---|---|---|---|---|
| train | 495000 | 0 | 0 | 0 | 0 |
| test | 449919 | 0 | 0 | 0 | 0 |

Training split has no missing values.

Natural missing vs anomaly labels (test split): 0 rows contain missing values — 0 in normal steps, 0 in anomalous steps.

### Constant variables

- constant in train: **11** (P102, P201, P202, P204, P206, P401, P403, P404, P502, P601, P603)
- constant in test: **7**
- informative columns after removing any column constant in train or test: **39** of 51

### Duplicates and ordering

| check | train | test |
|---|---|---|
| duplicate rows | 9649 (0.01949) | 8123 (0.01805) |
| consecutive repeats | 0.01949 | 0.01805 |

Train/test row overlap (identical full rows, and identical rows after dropping columns that are constant in either split):

| comparison | columns | test rows identical to a train row | rate |
|---|---|---|---|
| all columns | 51 | 1 | 2.223e-06 |
| non-constant columns | 39 | 1 | 2.223e-06 |

> Interpretation. Exact-row overlap must be read against within-split duplication: when a dataset contains many binary or near-constant channels, rows repeat inside each split too, so a high cross-split overlap is a property of low row entropy, not proof of split contamination. Compare the 'duplicate rows' row above (within split) with this overlap before drawing any leakage conclusion. Temporal disjointness of the official train/test boundary cannot be verified from the data because no timestamps are distributed (see Timestamps).

### Extreme values (train-calibrated robust z, threshold 8)

- values beyond threshold in train: 403714 across 24 columns
- values beyond threshold in test: 994890 across 24 columns

> Robust-z extremeness is dominated by legitimate on/off state changes on bimodal variables and by genuine anomalies; it is a data-shape observation, not evidence of corruption. No value is clipped or replaced.

| column | train max abs z | test max abs z |
|---|---|---|
| AIT401 | 4.182e+04 | 14.87 |
| FIT601 | 3.675e+04 | 3.794e+04 |
| FIT301 | 333 | 333 |
| AIT504 | 243.8 | 487.4 |
| FIT503 | 134 | 134.3 |
| FIT401 | 114.6 | 114.6 |
| FIT504 | 113.9 | 113.9 |
| FIT501 | 105.6 | 105.7 |

### Scale / units

- global train range [0, 1015], mean 83.12, std 200.6
- binary-like columns: 26
- max/min non-zero standard-deviation ratio: 6987 (a large ratio means the variables live on very different scales, so train-only standardisation is mandatory)

### Labels

| item | value |
|---|---|
| positive steps | 54621 |
| anomaly rate | 0.1214 |
| anomaly events | 35 |
| event length min/median/max | 101 / 444 / 35900 |
| starts / ends on anomaly | False / False |
| label length == test rows | True (449919 vs 449919) |

### Stuck / quantised sensors

- columns with zero first-difference rate >= 0.999 (train): 22
- columns with zero first-difference rate > 0.9 (train): 35

### Training-head (warm-up) shift

- drop rule: first **21600** rows (0.04364 of the official training split)
- median |mean shift| = 0.2612 sigma, max = 16.98 sigma
- columns shifted by > 1 sigma: 0.3529

### Timestamps

- status: **NOT_EVALUABLE** — no timestamp column exists in the distributed train/test CSVs
- not evaluable: duplicate timestamps, out-of-order timestamps, cross-file time continuity / gaps, sampling-interval verification from data

## PSM   (25 variables)

### Missing values and non-finite values

| split | rows | total missing | missing rate | columns affected | Inf count |
|---|---|---|---|---|---|
| train | 132481 | 4195 | 0.001267 | 12 | 0 |
| test | 87841 | 0 | 0 | 0 | 0 |

Training-gap structure: 17 NaN runs, lengths min=47 median=202 max=1573 (isolated runs=0).

Top missing columns (train):

| column | count | rate |
|---|---|---|
| feature_21 | 2136 | 0.01612 |
| feature_6 | 563 | 0.00425 |
| feature_5 | 249 | 0.00188 |
| feature_13 | 249 | 0.00188 |
| feature_22 | 204 | 0.00154 |
| feature_4 | 202 | 0.001525 |
| feature_14 | 202 | 0.001525 |
| feature_18 | 202 | 0.001525 |
| feature_7 | 47 | 0.0003548 |
| feature_8 | 47 | 0.0003548 |

Natural missing vs anomaly labels (test split): 0 rows contain missing values — 0 in normal steps, 0 in anomalous steps.

### Constant variables

- constant in train: **0** ()
- constant in test: **0**
- informative columns after removing any column constant in train or test: **25** of 25

### Duplicates and ordering

| check | train | test |
|---|---|---|
| duplicate rows | 0 (0) | 0 (0) |
| consecutive repeats | 0 | 0 |

Train/test row overlap (identical full rows, and identical rows after dropping columns that are constant in either split):

| comparison | columns | test rows identical to a train row | rate |
|---|---|---|---|
| all columns | 25 | 1 | 1.138e-05 |
| non-constant columns | 25 | 1 | 1.138e-05 |

> Interpretation. Exact-row overlap must be read against within-split duplication: when a dataset contains many binary or near-constant channels, rows repeat inside each split too, so a high cross-split overlap is a property of low row entropy, not proof of split contamination. Compare the 'duplicate rows' row above (within split) with this overlap before drawing any leakage conclusion. Temporal disjointness of the official train/test boundary cannot be verified from the data because no timestamps are distributed (see Timestamps).

### Extreme values (train-calibrated robust z, threshold 8)

- values beyond threshold in train: 14295 across 14 columns
- values beyond threshold in test: 11509 across 10 columns

> Robust-z extremeness is dominated by legitimate on/off state changes on bimodal variables and by genuine anomalies; it is a data-shape observation, not evidence of corruption. No value is clipped or replaced.

| column | train max abs z | test max abs z |
|---|---|---|
| feature_20 | 99.32 | 98.81 |
| feature_13 | 38.5 | 90.67 |
| feature_12 | 32.68 | 76.48 |
| feature_14 | 18.53 | 57.61 |
| feature_19 | 14.49 | 10.15 |
| feature_21 | 14.26 | 53.77 |
| feature_15 | 14.21 | 11.95 |
| feature_2 | 11.73 | 4.428 |

### Scale / units

- global train range [0, 1], mean 0.4417, std 0.2435
- binary-like columns: 0
- max/min non-zero standard-deviation ratio: 12.85 (a large ratio means the variables live on very different scales, so train-only standardisation is mandatory)

### Labels

| item | value |
|---|---|
| positive steps | 24381 |
| anomaly rate | 0.2776 |
| anomaly events | 72 |
| event length min/median/max | 1 / 5 / 8861 |
| starts / ends on anomaly | False / False |
| label length == test rows | True (87841 vs 87841) |

### Stuck / quantised sensors

- columns with zero first-difference rate >= 0.999 (train): 0
- columns with zero first-difference rate > 0.9 (train): 0

### Training-head (warm-up) shift

- no warm-up trim applied (no shift rule for this dataset)

### Timestamps

- status: **NOT_EVALUABLE** — no timestamp column exists in the distributed train/test CSVs
- not evaluable: duplicate timestamps, out-of-order timestamps, cross-file time continuity / gaps, sampling-interval verification from data

## MSL   (55 variables)

### Missing values and non-finite values

| split | rows | total missing | missing rate | columns affected | Inf count |
|---|---|---|---|---|---|
| train | 58317 | 0 | 0 | 0 | 0 |
| test | 73729 | 0 | 0 | 0 | 0 |

Training split has no missing values.

Natural missing vs anomaly labels (test split): 0 rows contain missing values — 0 in normal steps, 0 in anomalous steps.

### Constant variables

- constant in train: **22** (col_1, col_4, col_8, col_10, col_18, col_21, col_22, col_24, col_25, col_26, col_30, col_32, col_34, col_36, col_37, col_38, col_40, col_42, col_44, col_50…)
- constant in test: **21**
- informative columns after removing any column constant in train or test: **31** of 55

### Duplicates and ordering

| check | train | test |
|---|---|---|
| duplicate rows | 41318 (0.7085) | 48247 (0.6544) |
| consecutive repeats | 0.2005 | 0.1476 |

Train/test row overlap (identical full rows, and identical rows after dropping columns that are constant in either split):

| comparison | columns | test rows identical to a train row | rate |
|---|---|---|---|
| all columns | 55 | 39716 | 0.5387 |
| non-constant columns | 31 | 39723 | 0.5388 |

> Interpretation. Exact-row overlap must be read against within-split duplication: when a dataset contains many binary or near-constant channels, rows repeat inside each split too, so a high cross-split overlap is a property of low row entropy, not proof of split contamination. Compare the 'duplicate rows' row above (within split) with this overlap before drawing any leakage conclusion. Temporal disjointness of the official train/test boundary cannot be verified from the data because no timestamps are distributed (see Timestamps).

### Extreme values (train-calibrated robust z, threshold 8)

- values beyond threshold in train: 3933 across 27 columns
- values beyond threshold in test: 5397 across 26 columns

> Robust-z extremeness is dominated by legitimate on/off state changes on bimodal variables and by genuine anomalies; it is a data-shape observation, not evidence of corruption. No value is clipped or replaced.

| column | train max abs z | test max abs z |
|---|---|---|
| col_2 | 241.5 | 0 |
| col_17 | 241.5 | 241.5 |
| col_46 | 241.5 | 241.5 |
| col_48 | 241.5 | 241.5 |
| col_28 | 241.5 | 241.5 |
| col_15 | 170.8 | 170.8 |
| col_23 | 170.8 | 170.8 |
| col_3 | 139.4 | 0 |

### Scale / units

- global train range [-1.477, 4.163], mean 0.002811, std 0.1395
- binary-like columns: 54
- max/min non-zero standard-deviation ratio: 218.5 (a large ratio means the variables live on very different scales, so train-only standardisation is mandatory)

### Labels

| item | value |
|---|---|
| positive steps | 7766 |
| anomaly rate | 0.1053 |
| anomaly events | 36 |
| event length min/median/max | 11 / 121 / 1141 |
| starts / ends on anomaly | False / False |
| label length == test rows | True (73729 vs 73729) |

### Stuck / quantised sensors

- columns with zero first-difference rate >= 0.999 (train): 36
- columns with zero first-difference rate > 0.9 (train): 53

### Training-head (warm-up) shift

- no warm-up trim applied (no shift rule for this dataset)

### Timestamps

- status: **NOT_EVALUABLE** — no timestamp column exists in the distributed train/test CSVs
- not evaluable: duplicate timestamps, out-of-order timestamps, cross-file time continuity / gaps, sampling-interval verification from data
