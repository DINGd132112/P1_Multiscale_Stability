# W1.7-E — Duplicate rows, duplicate windows and constant variables (MSL focus)

Exact 64-bit rolling-hash counts over the canonical arrays. `unique fraction` = distinct
windows / total windows; low values mean the detector is repeatedly shown the same input.

| dataset | n calib | n test-normal | dup rows (calib) | dup rows (test) | unique w=20 (calib) | unique w=20 (test) | unique w=100 (calib) | constant cols | effective dims | test w=100 windows seen in calib |
|---|---|---|---|---|---|---|---|---|---|---|
| MSL | 5832 | 65963 | 0.975 | 0.667 | 0.825 | 0.889 | 1.0000 | 22 | 33/55 | 0.000 |
| SMAP | 13518 | 372921 | 0.827 | 0.854 | 0.788 | 0.588 | 0.8514 | 1 | 24/25 | 0.000 |
| PSM | 13248 | 63460 | 0.000 | 0.000 | 1.000 | 1.000 | 1.0000 | 0 | 25/25 | 0.000 |
| SWAT | 47340 | 395298 | 0.018 | 0.018 | 1.000 | 1.000 | 1.0000 | 14 | 37/51 | 0.000 |
| WADI | 78457 | 162826 | 0.740 | 0.740 | 1.000 | 1.000 | 1.0000 | 30 | 93/123 | 0.000 |

## Interpretation

* MSL is the extreme case: a large share of its rows and windows repeat, so the
  *information* available in a 10 % calibration block is far smaller than its row count
  suggests. This compounds the ESS collapse measured in W1.7-D.
* Constant variables reduce the effective dimensionality; they contribute no distance and
  no calibration information, and the few that change in the test period dominate the
  score (a separate, already-documented mechanism).
* Window overlap between calibration and test is reported because windowed detectors can
  receive literally identical inputs in both periods; that is a property of the data, not
  a leak (the two periods are distinct time ranges).

## Do identical rows receive identical scores?

| dataset | detector | duplicate groups | median score std within group | groups with zero score variance |
|---|---|---|---|---|
| msl | B01a_global_zscore | 4399 | 0 | 1.00 |
| swat | B01a_global_zscore | 7147 | 0 | 1.00 |
| msl | B03a_PCA_SPE | 4399 | 0 | 1.00 |
| swat | B03a_PCA_SPE | 7147 | 0 | 1.00 |
| msl | M_GDN | 4399 | 0.0544 | 0.07 |
| swat | M_GDN | 7147 | 0.0203 | 0.00 |
| msl | P_DLinear | 4399 | 0.000347 | 0.07 |
| swat | P_DLinear | 7147 | 0.000315 | 0.00 |
