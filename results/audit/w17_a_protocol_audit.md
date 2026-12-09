# W1.7-A — File-level audit and protocol consistency

Two protocols are audited side by side and are **never merged**.

| protocol | datasets | split | runs on disk |
|---|---|---|---|
| FB (full baseline) | MSL, SMAP, PSM, SWaT, WADI | Fit 90% / Calibration 10% of official train | 430 (26 detectors) |
| P1 | SWaT, PSM, MSL | Fit 60% / Val 20% / Calibration 20% | 9 (light AE smoke) |

## 1. Split-size verification (FB protocol)

| dataset | canonical train rows | expected calib (10%) | observed calib lengths | calib match | label count match | runs |
|---|---|---|---|---|---|---|
| msl | 58317 | 5832 | [5832] | True | True | 86 |
| smap | 135183 | 13518 | [13518] | True | True | 86 |
| psm | 132481 | 13248 | [13248] | True | True | 86 |
| swat | 473400 | 47340 | [47340] | True | True | 86 |
| wadi | 784571 | 78457 | [78457] | True | True | 86 |

## 2. Independent reproduction of the documented realised-FPR numbers

FB, target FPR = 1 %, realised FPR on test-normal steps.

| dataset | median over all runs (recomputed) | report §7.2 | agrees | median seed42 (recomputed) | report appendix | agrees |
|---|---|---|---|---|---|---|
| MSL | 0.0092 | 0.0090 | True | 0.0094 | 0.0090 | True |
| SMAP | 0.0186 | 0.0190 | True | 0.0185 | 0.0190 | True |
| PSM | 0.1607 | 0.1610 | True | 0.1177 | 0.1180 | True |
| SWAT | 0.5538 | 0.5540 | True | 0.5366 | 0.5370 | True |
| WADI | 0.0385 | 0.0390 | True | 0.0370 | 0.0370 | True |

## 3. Independent reproduction of the documented best-AP values

The documented best-AP is the **seed-mean** AP of the best detector (not a single seed).

| dataset | best detector (recomputed) | seed-mean AP | seeds | report | agrees | seed-42 AP (for reference) |
|---|---|---|---|---|---|---|
| MSL | P_ImputeFormer | 0.1814 | 5 | 0.1814 | True | 0.1790 |
| SMAP | P_ImputeFormer | 0.1714 | 5 | 0.1714 | True | 0.1851 |
| PSM | M_OmniAnomaly | 0.5801 | 5 | 0.5801 | True | 0.5997 |
| SWAT | P_DLinear | 0.7376 | 5 | 0.7376 | True | 0.7408 |
| WADI | M_GDN | 0.3957 | 5 | 0.3957 | True | 0.4078 |

## 4. P1 protocol checks

| run | dataset | calibration length | expected | match | test rows | labels match |
|---|---|---|---|---|---|---|
| w1_gpu_smoke__20261209T013004 | msl | 11664 | 11664 | True | 73729 | True |
| w1_gpu_smoke__20261209T013004 | psm | 26496 | 26496 | True | 87841 | True |
| w1_gpu_smoke__20261209T013004 | swat | 94680 | 94680 | True | 449919 | True |
| w1_gpu_smoke__20261209T013150_101911_0000 | msl | 11664 | 11664 | True | 73729 | True |
| w1_gpu_smoke__20261209T013150_101911_0000 | psm | 26496 | 26496 | True | 87841 | True |
| w1_gpu_smoke__20261209T013150_101911_0000 | swat | 94680 | 94680 | True | 449919 | True |
| w1_gpu_smoke__20261209T013240_176948_0000 | msl | 11664 | 11664 | True | 73729 | True |
| w1_gpu_smoke__20261209T013240_176948_0000 | psm | 26496 | 26496 | True | 87841 | True |
| w1_gpu_smoke__20261209T013240_176948_0000 | swat | 94680 | 94680 | True | 449919 | True |

## 5. Findings

| id | severity | finding | impact |
|---|---|---|---|
| A-1 | documentation | configs/protocol/eval.yaml declares version "1.0" while encoding the v1.1 90/10 split; PROTOCOL.md's title also still says v1.0 but its body describes the v1.1 rationale | no effect on stored numbers; version string is ambiguous for a reviewer |
| A-2 | none | the two protocols' code paths are independent; no cross-reads | the protocols can be compared but never merged |
| A-3 | none | results/raw_scores holds 430 completed runs while runs_index.jsonl holds 572 records | index includes failed/superseded attempts; the 430 score files are the authoritative completed set |

> The key protocol fact this module establishes: the calibration block is only **10 %** of the
> official training split in FB (5,832–78,457 points) and **20 %** in P1. Any conclusion about
> calibration transfer must state which protocol produced it.
