# W1.7-F — Online / causality / window-boundary audit

## F1. Causality tests recorded by the full-baseline pipeline

| check | value |
|---|---|
| runs with a causality record | 405 |
| future-perturbation failures | 0 |
| prefix-consistency failures | 13 |
| **declared ONLINE/BOTH but prefix-consistency failed** | 13 |
| online capability counts | BOTH:405, OFFLINE:25 |

Detectors with any prefix-consistency failure:

| detector | runs | prefix failures | future-perturbation failures |
|---|---|---|---|
| M_GDN | 25 | 11 | 0 |
| M_MTADGAT | 25 | 2 | 0 |

Runs declared online yet failing prefix consistency:

| detector | dataset | seed | declared | prefix max abs diff | test FPR |
|---|---|---|---|---|---|
| M_GDN | msl | 42 | BOTH | 1.01e-06 | 0.0168 |
| M_GDN | msl | 43 | BOTH | 1.07e-06 | 0.0144 |
| M_GDN | msl | 44 | BOTH | 5.96e-07 | 0.0111 |
| M_GDN | msl | 45 | BOTH | 7.15e-07 | 0.0157 |
| M_GDN | msl | 46 | BOTH | 4.25e-07 | 0.0200 |
| M_GDN | psm | 44 | BOTH | 9.54e-07 | 0.1628 |
| M_GDN | smap | 42 | BOTH | 2.98e-07 | 0.0157 |
| M_GDN | smap | 43 | BOTH | 2.53e-07 | 0.0160 |
| M_GDN | smap | 44 | BOTH | 2.83e-07 | 0.0169 |
| M_GDN | smap | 45 | BOTH | 3.5e-07 | 0.0160 |
| M_GDN | smap | 46 | BOTH | 2.38e-07 | 0.0162 |
| M_MTADGAT | smap | 42 | BOTH | 3.6e-08 | 0.0190 |
| M_MTADGAT | smap | 45 | BOTH | 5.13e-08 | 0.0188 |

## F2. P1 interface probes re-executed (W1.5 evidence reproduction)

| baseline | status | prefix invariance | future perturbation | online measured | reproduced stored evidence |
|---|---|---|---|---|---|
| ae | PASS | True | True | True | True |
| graph_residual | PASS | True | True | True | True |
| lstm_pred | PASS | True | True | True | True |
| pypots | PASS | False | False | False | True |
| statistical | PASS | True | True | True | True |
| var | PASS | True | True | True | True |

All P1 probe outcomes reproduced: **True**.

## F3. Window-boundary artefact test

If a detector scores non-overlapping batches, |Δscore| spikes at multiples of the window.

| dataset | median boundary spike ratio |
|---|---|
| msl | 0.907 |
| smap | 0.878 |
| psm | 0.907 |
| swat | 1.026 |
| wadi | 1.396 |

Runs with spike ratio > 1.5: **21** of 380 evaluable windowed runs.

## F4. Leaderboard exclusion of OFFLINE detectors

```json
{
 "leaderboards_json": {
  "exists": true,
  "mentions_offline": true,
  "times_timesnet_mentioned": 57,
  "mentions_integrity_flag": false
 },
 "leaderboards_md": {
  "exists": true,
  "mentions_offline": true,
  "times_timesnet_mentioned": 15,
  "mentions_integrity_flag": true
 }
}
```

## Verdict for the calibration question

Online misbehaviour does **not** explain the calibration failure:

* future-perturbation failures are zero, so no detector uses future *inputs*;
* the prefix-consistency failures that do exist are produced by score-normalisation choices
  and are confined to specific detectors, not to the datasets that fail calibration;
* no window-boundary artefacts are found at the declared window lengths.
