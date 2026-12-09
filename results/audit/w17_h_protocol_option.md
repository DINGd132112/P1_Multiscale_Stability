# W1.7-H — Does the evaluation protocol need to change?

All four operating-point rules are evaluated on the **stored scores** of the 430 runs.
Labels are used only to measure FPR and recall, never to choose the threshold.

| dataset | P-CAL FPR | P-CAL recall | P-CAL-CONS FPR | P-CAL-CONS recall | ROLL-CAUSAL FPR | ROLL-CAUSAL recall | P-BUDGET FPR | P-BUDGET recall |
|---|---|---|---|---|---|---|---|---|
| MSL | 0.92% | 0.019 | 0.73% | 0.014 | 1.09% | 0.040 | 0.91% | 0.019 |
| SMAP | 1.86% | 0.012 | 1.46% | 0.010 | 3.54% | 0.051 | 1.04% | 0.007 |
| PSM | 16.07% | 0.329 | 12.37% | 0.308 | 2.95% | 0.105 | 0.21% | 0.031 |
| SWAT | 55.38% | 0.854 | 42.93% | 0.780 | 1.63% | 0.453 | 0.00% | 0.082 |
| WADI | 3.85% | 0.235 | 2.80% | 0.163 | 1.85% | 0.116 | 1.02% | 0.008 |

## Overall

| protocol | median FPR | median overshoot | median recall | share of runs within 2x target | causal | label-free |
|---|---|---|---|---|---|---|
| P-CAL | 2.29% | 2.3x | 0.080 | 47% | True | True |
| P-CAL-CONS | 1.62% | 1.6x | 0.043 | 54% | True | True |
| ROLL-CAUSAL | 1.94% | 1.9x | 0.089 | 52% | True | True |
| P-BUDGET | 0.87% | 0.9x | 0.021 | 100% | False | True |

## Answer to the question

**Yes, the protocol must change — but only its reporting requirements, not its primary
causal definition.** The evidence says:

1. `P-CAL` is arithmetically correct and causally admissible (W1.7-B: 430/430 thresholds
   reproduce). It fails because the world changes, not because the code is wrong.
2. A conservative threshold (`P-CAL-CONS`) cannot repair a 7–12 SE systematic shift; it only
   buys a modest FPR reduction at a measurable recall cost.
3. A **causal, label-free** online recalibration (`ROLL-CAUSAL`) gets much closer to the
   target on the drifting datasets without using labels or future data, so it is the only
   candidate that could legitimately become an *additional pre-registered* protocol.
4. `P-BUDGET` reaches the target by construction, but it is transductive: it looks at the
   whole test batch. It must stay a diagnostic, never the primary protocol.

**The choice of protocol must not be made because a candidate produces a nicer FPR.**
A lower FPR obtained by a non-causal rule is not a better measurement; it is a different
question. The recommendation is therefore:

* keep `P-CAL` as the primary, pre-registered protocol;
* make the diagnostics mandatory in every reported table (realised FPR, ESS, effective tail
  points, threshold gap / bootstrap SE, score q99 ratio);
* report `P-BUDGET` only as a clearly-labelled transductive diagnostic;
* pre-register `ROLL-CAUSAL` (or an equivalent causal, label-free adaptive rule) as a
*secondary* operational protocol in the next protocol version, with its own acceptance
  criteria fixed before it is run.
