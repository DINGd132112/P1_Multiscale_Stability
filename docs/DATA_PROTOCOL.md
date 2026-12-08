# DATA PROTOCOL — frozen at W1

**Protocol version:** `p1-data-v1.0`
**Frozen on:** 2026-12-09 (local time, Asia/Shanghai)
**Status:** FROZEN. Any change requires a new version number, a `CHANGELOG.md` entry, and a re-run
of the audit scripts. Changes made *after* looking at test metrics are prohibited.

Evidence for every number below: `data/manifests/local_data_inventory.csv`,
`data/manifests/dataset_versions.json`, `data/manifests/quality_report.json`,
`docs/DATASET_INVENTORY.md`, `docs/DATA_QUALITY_AUDIT.md`,
`results/audit/environment_report.md`.

---

## 0. Scope and authority

This protocol fixes, before any modelling experiment, how the data is versioned, split,
transformed and evaluated. It is binding for W2+ and for the pre-registered hypotheses H1–H4
in `docs/PREREGISTRATION.md`.

Hard invariants:

1. Raw data is opened **read-only** and is never modified, relabelled or deleted.
2. **No test label** is ever used for preprocessing, feature screening, relation estimation,
   threshold selection, hyper-parameter selection or model selection.
3. All transformation parameters are fitted on the **Fit** block only.
4. The official **test boundary is never changed**. Only the head of the official training
   split may be trimmed, and only for the documented SWaT warm-up.
5. Every data transformation is recorded with its parameters and the SHA-256 of its inputs.

---

## 1. Data version

**Protocol version:** `p1-data-v1.0`

| dataset | raw directory (read-only) | train rows | test rows | variables | version status |
|---|---|---|---|---|---|
| SWaT | `D:/第三篇论文/data/raw/swat` | 495,000 | 449,919 | 51 | CONFIRMED |
| PSM | `D:/第三篇论文/data/raw/psm` | 132,481 | 87,841 | 25 | CONFIRMED |
| MSL | `D:/第三篇论文/data/raw/msl` | 58,317 | 73,729 | 55 | CONFIRMED |

The two directories named in the execution order (`data/data/raw`, `data/data/processed`) **do
not exist** on this machine. The scanner records this and uses the actual root
`D:/第三篇论文/data`; see `docs/DATASET_INVENTORY.md` §1.

Version ambiguity: **none**. Exactly one raw copy of each dataset was found. All other
per-dataset files in the scanned tree are derived `.npy` arrays produced by a different,
pre-existing local pipeline (see `docs/DATASET_INVENTORY.md` §2); they are **not** used as
inputs by this project.

Version correction recorded at W1: a pre-existing local manifest in this workspace claimed
516,600 SWaT training rows. The distributed file contains **495,000** data rows (verified by two
independent counting methods). `495,000 − 21,600 = 473,400`, which matches the previously
produced processed arrays, so the old manifest conflated raw and warm-up-trimmed counts.

---

## 2. File manifest

SHA-256 of the nine authoritative raw files (full inventory of all 155 scanned files incl.
derived artefacts: `data/manifests/local_data_inventory.csv`).

| dataset | file | bytes | rows | SHA-256 |
|---|---|---:|---:|---|
| SWaT | `swat/train.csv` | 133,562,093 | 495,000 | `e7cc334f37517ed3a2fb27d82adc4249b67822383713bb8c261a97072070de09` |
| SWaT | `swat/test.csv` | 120,119,224 | 449,919 | `09cc018e19e8aa337fd9b8342cf5eca047d1e8725a052c41e6abf02083e94ea3` |
| SWaT | `swat/test_label.csv` | 1,349,767 | 449,919 | `7ad24bbfee32afe15151c68f373f493a1bf0561badbd2f4e5dac08d83d940b4b` |
| PSM | `psm/train.csv` | 38,672,877 | 132,481 | `cc871dc50ee23084a738d6f2b20d53302aa8285b7a6e904670412b7ac9b56011` |
| PSM | `psm/test.csv` | 25,755,905 | 87,841 | `728370ddd445d1053732129a191741a0e247ca67d502ad9d491a60b9a29018f7` |
| PSM | `psm/test_label.csv` | 263,530 | 87,841 | `5819acd0c617be30af32d5f45f9bec299a6aa8d9f51a3f3e07c064a8c75dd7d7` |
| MSL | `msl/train.csv` | 6,908,284 | 58,317 | `8ceba1249a40c90c4df71737146b4f34969fd743797a0f492758b110cbb73810` |
| MSL | `msl/test.csv` | 8,781,394 | 73,729 | `b28536ae0d1b0bca2b3f3d7ce7a5490d5c384cacb155a40edbc6bbf6ee3a26ff` |
| MSL | `msl/test_label.csv` | 221,197 | 73,729 | `1aa1e5187b6b7c40026b4f9e11e02a1fe76ca0de8bf9a3713a608ce7f61afba2` |

Normalisation applied at read time (no value is altered): column names are stripped of
surrounding whitespace and a UTF-8 BOM. SWaT `test.csv` contains headers with leading spaces;
without stripping, train/test column names would not match.

Hashes are cached in `data/manifests/raw_file_hashes.json` keyed by
`(path, size, mtime)`, and every prepared-data cache is keyed by these hashes plus the
preprocessing configuration — a protocol change therefore cannot silently reuse stale arrays.

---

## 3. Time partitioning

The distributed datasets provide only `train` and `test`. There is no labelled validation or
calibration set. Therefore the **official training split** is partitioned into three contiguous,
strictly time-ordered blocks, and the **official test split** is left untouched:

```
official train:  [ drop warm-up ] | Fit | Val | Calib |
official test :  |            Test (final evaluation only)            |
```

| dataset | warm-up dropped | Fit | Val | Calib | Test |
|---|---:|---:|---:|---:|---:|
| SWaT | 21,600 | 284,040 | 94,680 | 94,680 | 449,919 |
| PSM | 0 | 79,489 | 26,496 | 26,496 | 87,841 |
| MSL | 0 | 34,990 | 11,663 | 11,664 | 73,729 |

Fractions: `Fit 60% / Val 20% / Calib 20%` of the warm-up-trimmed official train, applied as
contiguous ranges `[0, a)`, `[a, b)`, `[b, end)`. No shuffling, no overlap, no reordering.
Implementation: `src/data/splits.py`; enforced by `tests/test_splits.py`.

Warm-up rule (SWaT only): drop the first 21,600 training rows (6 h at the documented 1 s
sampling). Justification is measured, not assumed: the head differs from the remainder with
35.3 % of columns shifted by more than 1 σ (see `docs/DATA_QUALITY_AUDIT.md`), consistent with
plant start-up. The rule trims only the head of the **training** split; the test boundary is
untouched. PSM and MSL have no warm-up trim.

> The execution order asks for a fallback plan if the official split does not allow sufficient
> Val/Calib intervals. It does: all three datasets provide enough training rows for the 60/20/20
> partition (smallest Calib block = 11,664 rows). No alternative split is needed, and none was
> invented.

---

## 4. Train / validation / calibration / test roles

| block | rows from | allowed uses | forbidden uses |
|---|---|---|---|
| **Fit** | first 60 % of trimmed official train | fitting transforms, parameters, relations, model weights | — |
| **Val** | next 20 % | model selection, early stopping, hyper-parameter choice | any role in test evaluation |
| **Calib** | last 20 % | normal-score calibration → operating thresholds | reported as final performance |
| **Test** | official test split | final evaluation only, one direction only | preprocessing statistics, feature screening, relation estimation, threshold choice, model selection |

Calibration assumption and its risk: the Calib block comes from the training split, which is
distributed as normal operation but **carries no labels**. It is therefore *assumed* normal.
This assumption is stated as a residual risk in `docs/W0_W1_ACCEPTANCE.md`; it is not verified
by test labels (doing so would be leakage). W2+ must report both the target FPR and the
**realised** FPR on test-normal steps.

Observed calibration transfer at the W1 smoke test (light AE, 3 epochs) — recorded as a
finding, **not** used to change this protocol:

| dataset | target FPR on Calib | realised alarm rate on test-normal steps |
|---|---:|---:|
| SWaT | 1.00 % | 63.7 % |
| PSM | 1.00 % | 9.7 % |
| MSL | 1.00 % | 1.0 % |

Conclusion recorded for W2: a threshold calibrated at a nominal FPR does not transfer on SWaT,
so every reported operating point must include the realised test FPR. This observation is
descriptive and uses **no** test labels for any selection decision.

---

## 5. Missing-value handling

Measured missingness (`docs/DATA_QUALITY_AUDIT.md`):

| dataset | train missing | test missing | Inf |
|---|---:|---:|---:|
| SWaT | 0 | 0 | 0 |
| PSM | 4,195 (0.127 %, 12 columns) | 0 | 0 |
| MSL | 0 | 0 | 0 |

Frozen rule (identical for all splits):

1. **Causal forward-fill** along time: a missing value takes the most recent previous valid
   value of the same variable. No future value may be used.
2. A variable with no valid value yet (leading gap) is filled with the **Fit-block median** of
   that variable.
3. `Inf` values are **never** silently imputed. If an `Inf` appears, the transform raises and
   the data audit must be revised first.
4. Missingness is never treated as an anomaly signal at W1 and is not encoded as an extra
   feature.

Causality is enforced by construction (`src/data/scaling.py`) and verified by
`tests/test_scaling.py` (`test_forward_fill_uses_past_only`,
`test_leading_nan_filled_with_train_median_not_future`).

Natural missing vs anomaly label: PSM's missing values occur only in the unlabelled training
split; the test split has none, so no missing value can be confused with an anomaly label.

---

## 6. Standardisation

* Column-wise z-score: `x' = (x − μ) / σ`, with `μ`, `σ` computed on the **Fit block only**.
* Scale floor: `σ` is replaced by 1.0 when `σ ≤ 1e-8` (constant or degenerate columns). Such
  columns then transform to exactly 0 and contribute nothing; the list of affected columns is
  stored with the transform.
* The same fitted `μ`, `σ` are applied unchanged to Val, Calib and Test.
* No min-max scaling, no whitening, no PCA, no per-window normalisation at W1.

Rationale: the datasets mix variables on very different scales (max/min non-zero σ ratios: SWaT
6,987; MSL 218.5; PSM 12.9), so unscaled distances would be dominated by a few channels.

Transform parameters are persisted next to the prepared arrays
(`data/processed/<dataset>_<key>.meta.json`).

---

## 7. Feature-screening rules

**At W1: none.** All variables are retained; nothing is dropped, ranked or selected.

Frozen rules for W2+ if screening becomes necessary:

* Screening statistics may be computed **only** on the Fit block.
* Permitted criteria must be fixed in advance in `docs/BASELINE_PROTOCOL.md`; no test-based or
  label-based criterion is permitted.
* Constant/degenerate variables are flagged (SWaT 11 constant in train, MSL 22, PSM 0) and may
  be excluded from *distance-like* scores; if excluded, the exact list is written into the
  experiment record.
* Any screening rule is applied identically to every competing method.

No label is used for screening under any circumstance.

---

## 8. Label handling

* Labels exist only for the official test split, as a separate one-column CSV (binary 0/1),
  row-aligned with `test.csv`.
* Alignment is verified by row count equality (449,919 / 87,841 / 73,729) and by asserting
  binary values; see `tests/test_metrics.py` and the version report.
* Labels are used **only** for evaluation metrics (point and event) and for audit accounting.
* Labels are never a model input, never a training target at W1, never a threshold source, and
  never a selection criterion.
* Test labels are not inspected to revise this protocol. Any change of protocol requires a new
  version and a documented reason that does not reference test performance.

Label statistics (audit only):

| dataset | positive steps | anomaly rate | events |
|---|---:|---:|---:|
| SWaT | 54,621 | 12.14 % | 35 |
| PSM | 24,381 | 27.76 % | 72 |
| MSL | 7,766 | 10.53 % | 36 |

---

## 9. Anomaly-event definition and evaluation rules

1. **Ground-truth event** = maximal run of consecutive `label == 1` steps `[start, end]`
   (inclusive). No gap merging; the provided labels define the events.
2. **Alarm event** = maximal run of consecutive predicted-positive steps, with runs separated by
   at most `merge_gap` normal steps merged (`merge_gap = 0` in the frozen configuration).
3. **Repeat-alarm rule**: alarms repeating inside an already-alarmed event do not create new
   detections and do not add false alarms.
4. **Event detected** iff at least one alarm step falls inside `[start, end]`. An alarm strictly
   before the event start is a false alarm, not a detection.
5. **First-detection delay** = `first alarm step inside the event − event start`, in steps.
   Undetected events are excluded from the delay summary and counted separately.
6. **Alarm merging / duplicate handling** is applied before all event metrics; point-level
   precision/recall/F1 and the false-alarm rate use the unmerged step-level alarms.
7. **False alarms per 10,000 normal steps** = `1e4 × #{alarm=1, label=0} / #{label=0}` on the
   final test split.

Implementation: `src/evaluation/events.py`; tests: `tests/test_events.py`.

---

## 10. Online-detection time constraint

Requirement: the anomaly score at step `t` may depend **only** on `x_{≤t}` (and on parameters
fitted on Fit).

Rules:

* Windowed models use a trailing window ending at `t` (or at `t−1` for one-step predictors) and
  causal left-padding (first row repeated) so that a score exists for every step without using
  future data.
* Imputation is causal (forward-fill only).
* Thresholds are constants calibrated on Calib; no future statistic may be used at test time.
* Any model that cannot satisfy this (e.g. non-overlapping window reconstruction that scores all
  steps of a window from the whole window) is declared `online_capable = False` and must not be
  used for online claims.

Verification (executed at W1, `results/audit/w1_baseline_interface.json`):

* **prefix invariance** — `score(X[:k]) == score(X)[:k]`;
* **future perturbation** — modifying `X[k:]` must not change `score(X)[:k]`.

Both probes pass for AE, LSTM predictor, VAR, EWMA/z-score and graph-residual. They fail, as
predicted, for the PyPOTS reconstruction adapter, which is therefore flagged
`online_capable = False` and excluded from online claims.

---

## 11. Reproducibility contract

| item | mechanism |
|---|---|
| raw version | SHA-256 per file + size + row count |
| prepared arrays | cache key = SHA-256(raw files) + preprocessing config + split fractions |
| transform parameters | persisted JSON next to the cache |
| code version | git commit recorded in every `run.json` |
| configuration | resolved config + config hash in every `run.json` |
| seeds | `src/common/seeding.py`; neural seeds 42–46; deterministic models have no seed variance |
| run identity | `RunContext` run id, `status.json`, per-step markers |
| crash recovery | runs left `running` are discoverable via `find_interrupted_runs` |
| independent recomputation | `scripts/w1_recompute_metrics.py` (scikit-learn + plain loops) |

---

## 12. Freeze record

| date | version | change | approved by |
|---|---|---|---|
| 2026-12-09 | `p1-data-v1.0` | initial freeze after W1.1–W1.3 audit | Lead (W0/W1 execution order) |

Any future edit must append a row here and bump the version. Edits made after observing test
metrics are prohibited and must be reported as protocol violations.
