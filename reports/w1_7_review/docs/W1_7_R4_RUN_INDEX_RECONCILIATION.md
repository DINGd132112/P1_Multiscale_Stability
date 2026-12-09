# W1.7-R4 — Reconciliation of 572 run-index records against 430 completed runs

Matching uses the **config hash stored inside each completed run's metrics JSON**, compared
with the `config_hash` field of the index record. File names are never used as identity.

## 1. Headline reconciliation

| item | count |
|---|---|
| index records (`runs_index.jsonl`) | 572 |
| completed runs with stored scores | 430 |
| 450 → COMPLETED_SCORED (record that produced the stored artefact) | 430 |
| difference records | 142 |
| identity: 430 + 142 = 572 | True |

## 2. Classification of all 572 records (mutually exclusive, exhaustive)

| class | count | meaning |
|---|---|---|
| COMPLETED_SCORED | 430 | status ok and config hash identical to the hash stored in a completed run |
| COMPLETED_SUPERSEDED_RERUN | 71 | status ok, same (dataset, detector, seed) as a stored run, different config hash: a completed earlier attempt replaced by the stored one |
| COMPLETED_NO_SCORE | 0 | status ok but no stored artefact for this key or hash |
| TRAIN_FAILED | 23 | failed while building training windows (memory allocation) |
| SCORE_FAILED | 47 | failed while allocating/materialising the score array (memory allocation) |
| INTERRUPTED | 0 | interrupted |
| CANCELLED | 0 | cancelled |
| DUPLICATE_RECORD | 1 | duplicate registration |
| CONFIG_ONLY | 0 | config registered, never executed |
| PARTIAL | 0 | partially completed |
| UNKNOWN | 0 | cannot be classified |

**All 70 failed records are memory-allocation failures** and **every one of their keys has a
later successful record**, i.e. the runs were retried and succeeded. None of the 142
difference records is a silently dropped failure.

**One exact duplicate registration was found** (index lines 142 and 143): identical config
hash `56aa3cf78897ee54`, identical detector/dataset/seed, identical headline block, differing
only in the wall-clock `seconds` field. It is classified `DUPLICATE_RECORD` and the earlier
line is the `COMPLETED_SCORED` record for that run.

## 3. Traceability of the 430 completed runs

| check | result |
|---|---|
| stored runs | 430 |
| each stored run matched by config hash to exactly one scored index record | True |
| stored runs whose hash matches more than one index record | 0 |
| duplicate config hashes among the 430 stored runs | 0 |
| unique (dataset, detector, seed) keys among the 430 | 430 |
| index headline AP equals stored metrics AP | True |
| data fingerprint recorded in the run record | NOT_AVAILABLE (no such field) |

The AP cross-check is a genuine provenance test: the index's `headline.ap` is compared with
the AP stored inside the run's own `metrics.json`. Agreement means the index record and the
artefact describe the same execution.

## 4. The 142 difference records

- completed but superseded re-runs: **71**
- exact duplicate registrations: **1**
- memory-allocation failures: **70**
- other: **0**

They are listed line by line in `w17_r4_142_difference_classification.csv`.

## 5. Answers to the R4 questions

**Are all 430 completed runs present in the index with a unique record?** Yes — every stored
run's config hash maps to exactly one `COMPLETED_SCORED` record. The single shared hash is a
duplicated registration of the same execution, not two different runs.

**Is any run counted twice in the 430?** No: the 430 stored runs have 430 distinct
(dataset, detector, seed) keys and 430 distinct config hashes.

**Was any partially completed experiment counted in the 430?** No: every one of the 430
has a score file with calibration scores, thresholds, labels and a metrics JSON.

**Are the 142 extra records lost failures?** No: 72 are completed-but-superseded attempts and
70 are memory-allocation failures whose key was subsequently completed successfully.

**Is the provenance complete?** At the level the project records: yes (config hash + AP
match). Data fingerprints and git commit are **not** stored per run — that is a genuine gap
and is reported as such.

## 6. R4 verdict

**PASS.** 572 = 430 + 142 with every record classified and every stored run traceable.
