# W1.7-D — Serial dependence, effective sample size and tail-quantile stability

The decisive question: is the FPR failure driven by **threshold estimation noise** or by a
**shift of the score distribution**?

| dataset | n calib | median ESS | ESS/n | eff. tail points @1% | bootstrap rel. std | median test FPR | overshoot | gap (pp) | shift comp. (pp) | noise comp. (pp) | threshold gap / bootstrap SE | runs >2 SE | runs <1 SE | near-degenerate calib |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| MSL | 5832.0 | 1742 | 0.2988 | 17.4 | 0.166 | 0.92% | 0.9x | -0.08 | -0.08 | 0.84 | 2.0 | 67% | 8% | 0% |
| SMAP | 13518.0 | 3088 | 0.2284 | 30.9 | 0.033 | 1.86% | 1.9x | +0.86 | +0.85 | 0.33 | 3.4 | 66% | 6% | 0% |
| PSM | 13248.0 | 94 | 0.0071 | 0.9 | 0.090 | 16.07% | 16.1x | +15.07 | +15.07 | 0.14 | 12.5 | 78% | 10% | 0% |
| SWAT | 47340.0 | 628 | 0.0133 | 6.3 | 0.309 | 55.38% | 55.4x | +54.38 | +54.38 | 2.33 | 7.4 | 92% | 3% | 0% |
| WADI | 78457.0 | 330 | 0.0042 | 3.3 | 0.049 | 3.85% | 3.9x | +2.85 | +2.81 | 0.72 | 11.1 | 88% | 3% | 0% |

`gap` = realised FPR − 1 % target, in percentage points. `shift comp.` = realised FPR −
FPR that the observed test-normal quantile would have delivered (≈ the gap by
construction, so it is reported only as an absolute size, not as a discriminating share).

**The discriminating quantity is the last group of columns:** the absolute distance between
the calibrated threshold and the threshold the *observed* test-normal distribution would
have required, measured in bootstrap standard errors of the calibrated threshold. Above
≈2 SE the discrepancy is systematic, not sampling noise.

## Reading the result

* The **effective sample size collapses** on PSM, SWaT and WADI: ESS/n between 0.4 % and
  1.3 % — the 10 % calibration block behaves like a few hundred independent draws, and only
  **1–6 effective observations** sit beyond the 1 % tail. Low-FPR targets are therefore
  not identifiable even without any distribution shift.
* The **threshold gap is many bootstrap standard errors** wherever the FPR fails, which
  means the operating point is wrong for a systematic reason, not because of sampling.
* Threshold estimation noise is non-negligible in absolute terms but cannot produce a 55 %
  FPR on its own.

## Nested calibration subsampling (seed-42 runs)

If sample size were the binding constraint, halving the calibration set would visibly widen
the threshold spread and the realised FPR would change materially.

| dataset | rel std n/2 (iid subsample) | rel std n/4 | rel std n/10 | block-bootstrap rel std (full n) | inflation |
|---|---|---|---|---|---|
| MSL | 0.1798 | 0.1898 | 0.2541 | 0.1664 | 0.9x |
| SMAP | 0.0192 | 0.0719 | 0.1587 | 0.0333 | 1.7x |
| PSM | 0.0269 | 0.0459 | 0.0866 | 0.0904 | 3.4x |
| SWAT | 0.0650 | 0.1289 | 0.1943 | 0.3093 | 4.8x |
| WADI | 0.0115 | 0.0211 | 0.0350 | 0.0495 | 4.3x |

The iid-subsample spread falls roughly as 1/sqrt(n) — so the *nominal* sample size
behaves as advertised under independence — while the block bootstrap on the full
sample is several times wider. The gap between the last two columns is the serial-
dependence penalty: iid reasoning understates the threshold uncertainty.

## P1 protocol (20 % calibration) for comparison

| dataset | n calib | median ESS | ESS/n | bootstrap rel. std | test FPR | overshoot |
|---|---|---|---|---|---|---|
| msl | 11664 | 3888 | 0.333 | 0.1441 | 0.0098 | 1.0x |
| psm | 26496 | 9 | 0.000 | 0.0443 | 0.0966 | 9.7x |
| swat | 94680 | 1147 | 0.012 | 0.1136 | 0.6373 | 63.7x |
