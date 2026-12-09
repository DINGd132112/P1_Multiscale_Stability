# W1.7-R3 — Numerical audit of the 13 prefix-consistency failures

M_GDN (11 records) and M_MTADGAT (2 records), all declared ONLINE/BOTH, whose stored
`leakage.prefix_consistency.passed` is False. This audit neither rewrites them as passes nor
interprets them as future-information leakage.

## 1. What can and cannot be reproduced

| item | status | reason |
|---|---|---|
| original model weights | **absent** | 0 checkpoint files exist anywhere in the project |
| exact re-scoring of the 13 runs | **NOT_REPRODUCIBLE** | re-training is forbidden and the weights cannot be reconstructed from a config hash |
| stored test scores / thresholds / labels | available | all 430 score files present |
| per-point prefix deviations | not stored | only max_abs_diff was recorded |

## 2. The decisive pattern

- largest recorded deviation among **passing** records: **2.86e-06**
- smallest recorded deviation among **failing** records: **3.6e-08**
- pass/fail is **not monotone** in the recorded magnitude: **True**

`np.allclose` accepts a point when `|a-b| <= atol + rtol*|b|`. With `atol=1e-8, rtol=1e-6`
in force when the runs were produced, a 3.6e-8 deviation fails if it occurs at a score of
magnitude ~0.03, while a 2.9e-6 deviation passes if it occurs at a score of magnitude ~3.
The flag therefore measures the relative deviation at the worst point, not the absolute
magnitude - which is exactly the observed pattern.

## 3. Tolerance history

| commit | prefix-consistency tolerance |
|---|---|
| `7c708d3` (scaffold) | `atol=1e-8, rtol=1e-6` for both checks |
| `10f4077` (later) | future perturbation unchanged; prefix relaxed to `1e-5/1e-4`, plus an effective-verdict override in `src/statistics/aggregate.py::_prefix_verdict` |

The 430 runs were launched at `43926e1`, i.e. before `10f4077`. Every one of the 13 recorded
deviations is ≤ 1.02e-6, i.e. at least 10x below the current 1e-5 prefix tolerance; under
today's code they would all pass. W1.7 counted the raw flag and did not cite this history.

## 4. Numerical comparison

| run | max |Δ| | Δ/σ_score | float32 eps | critical |s| | share of scores below it | passes current 1e-5 | future |Δ| |
|---|---|---|---|---|---|---|---|
| M_GDN/msl/seed42 | 1.01e-06 | 4.47e-07 | 8.5 | 1 | 0.905 | True | 0 |
| M_GDN/msl/seed43 | 1.07e-06 | 5.09e-07 | 9 | 1.06 | 0.884 | True | 0 |
| M_GDN/msl/seed44 | 5.96e-07 | 3.13e-07 | 5 | 0.586 | 0.832 | True | 0 |
| M_GDN/msl/seed45 | 7.15e-07 | 3.04e-07 | 6 | 0.705 | 0.811 | True | 0 |
| M_GDN/msl/seed46 | 4.25e-07 | 2.05e-07 | 3.56 | 0.415 | 0.739 | True | 0 |
| M_GDN/psm/seed44 | 9.54e-07 | 3.9e-06 | 8 | 0.944 | 0.945 | True | 0 |
| M_GDN/smap/seed42 | 2.98e-07 | 5.64e-07 | 2.5 | 0.288 | 0.862 | True | 0 |
| M_GDN/smap/seed43 | 2.53e-07 | 4.84e-07 | 2.12 | 0.243 | 0.845 | True | 0 |
| M_GDN/smap/seed44 | 2.83e-07 | 5.26e-07 | 2.38 | 0.273 | 0.853 | True | 0 |
| M_GDN/smap/seed45 | 3.5e-07 | 6.67e-07 | 2.94 | 0.34 | 0.867 | True | 0 |
| M_GDN/smap/seed46 | 2.38e-07 | 4.66e-07 | 2 | 0.228 | 0.852 | True | 0 |
| M_MTADGAT/smap/seed42 | 3.6e-08 | 1.8e-08 | 0.302 | 0.026 | 0.805 | True | 0 |
| M_MTADGAT/smap/seed45 | 5.13e-08 | 2.52e-08 | 0.43 | 0.0413 | 0.841 | True | 0 |

All deviations are 0.3-9 float32 epsilons at the score scale and 1.8e-8 to 3.9e-6 relative
to the score standard deviation. The **critical |s|** column is `(|Δ|-atol)/rtol`: the
largest score magnitude at which the recorded deviation would still violate `np.allclose`
under the old tolerance. 74-95 % of the compared scores lie below that magnitude, so a
deviation of this size occurring anywhere in the low-score mass fails. A passing record with
a *larger* maximum deviation must have had its largest deviation at a large-magnitude score -
which is exactly why the flag is not monotone in the reported maximum (section 2).

**Future perturbation is exactly 0.0 for every one of the 430 runs** (all_future_zero = True): changing the future changes no past score.

## 5. Source audit: no mechanism for future dependence

* `M_GDN._window_score = mean_i (|err_i| - err_mu_i)/err_sigma_i`, with `err_mu`/`err_sigma`
  constants estimated once on the Fit split (`_post_fit`); nothing is recomputed at scoring.
* `M_MTADGAT._window_score` is a weighted sum of reconstruction and forecast errors of the
  last window row: a pure function of the window.
* Both score under `model.eval()` and `torch.no_grad()`; no BatchNorm, no running-statistics
  update, no dropout at scoring time.

The only possible source of a nonzero difference is floating-point reduction order under
different tensor shapes (prefix vs full series).

## 6. Decision impact (upper bound, no threshold reselection, no labels used)

| run | max |Δ| | scores within |Δ| of the 1% threshold | max FPR change bound |
|---|---|---|---|
| M_GDN/msl/seed42 | 1.01e-06 | 0 | 0 |
| M_GDN/msl/seed43 | 1.07e-06 | 0 | 0 |
| M_GDN/msl/seed44 | 5.96e-07 | 0 | 0 |
| M_GDN/msl/seed45 | 7.15e-07 | 0 | 0 |
| M_GDN/msl/seed46 | 4.25e-07 | 0 | 0 |
| M_GDN/psm/seed44 | 9.54e-07 | 0 | 0 |
| M_GDN/smap/seed42 | 2.98e-07 | 0 | 0 |
| M_GDN/smap/seed43 | 2.53e-07 | 0 | 0 |
| M_GDN/smap/seed44 | 2.83e-07 | 0 | 0 |
| M_GDN/smap/seed45 | 3.5e-07 | 0 | 0 |
| M_GDN/smap/seed46 | 2.38e-07 | 0 | 0 |
| M_MTADGAT/smap/seed42 | 3.6e-08 | 0 | 0 |
| M_MTADGAT/smap/seed45 | 5.13e-08 | 0 | 0 |

Runs where any decision change is possible: **0** of 13; worst-case FPR change over all targets: **0**.

## 7. Mechanism fixture (explicitly not the original model)

| device | max |Δ| prefix vs full | max |Δ| different batch partition |
|---|---|---|
| cpu | 2.53e-07 | 2.98e-07 |
| cuda | 0 | 2.98e-07 |

random 3-layer MLP on a 51-feature input; only the order of magnitude of shape-dependent floating-point differences is relevant, not any model value

The fixture produces shape-dependent differences of 0-3e-7 on CPU/GPU, i.e. the same order
of magnitude as the recorded 3.6e-8-3.0e-6 deviations. It does **not** reproduce the exact
values (the original graph/GRU operators are not reproduced), so this is supporting evidence
for the mechanism, not a proof for the original models. The proof for the original models is
the source audit in §5 plus the zero future-perturbation result.

## 8. Classification

All 13 records: **A. NUMERICAL_TOLERANCE**.

Not B (no per-batch statistic enters the score). Not C (no state update at scoring time).
Not D (future perturbation exactly zero). Not E for the class (weights are gone, but the
class follows from code + recorded evidence). Not F (mechanism and tolerance history
explain the flag).

## 9. Answers

**Do the 13 records constitute a real future-information leakage risk?** **No.** The strict
same-length future-perturbation test is exactly 0.0 on all 430 runs, and the source has no
path by which future data could reach a past score.

**Can online prefix invariance be regarded as satisfied under an explicit numerical
tolerance?** Yes, with the tolerance stated: at the project's current prefix tolerance
(1e-5 / 1e-4) all 13 pass, and the maximum recorded deviation is 1.02e-6 (about 9 float32
epsilons at score scale, and 3.9e-6 relative to the score standard deviation at most). The
raw flags remain in the record and must not be overwritten - this audit does not overwrite
them.
