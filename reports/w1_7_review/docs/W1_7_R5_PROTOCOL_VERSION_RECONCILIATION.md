# W1.7-R5 — Protocol-version reconciliation (declared v1.0/v1.1 vs executed)

**Question.** `configs/protocol/eval.yaml` says `version: "1.0"`, the project reports
protocol v1.1, and the 90/10 split is documented. Is this a stale label or an execution
mismatch?

**Answer: A. METADATA_ONLY_MISMATCH.** The label is stale; every stored run was executed under the
v1.1 definition. But the label defect is worse than a typo: **eval.yaml is never read by any
code**, so it cannot serve as the provenance source it claims to be.

## 1. Version diff table (all values from git / code / stored artefacts)

| field | v1.0 | v1.1 | executed | read by code? |
|---|---|---|---|---|
| eval.yaml version string | "1.0" | "1.0" | not recordable (no run field) | False |
| Fit split | first 80% of official train | first 90% of official train | calibration fraction [0.099998, 0.099999, 0.1, 0.100005] of the canonical train rows | True |
| Calibration split | last 20% of official train | last 10% of official train | observed calibration arrays: [5832, 13248, 13518, 47340, 78457] rows | True |
| Test split | official test | official test | official test (label length == test length in all runs) | True |
| standardisation | fit-only mean/std | fit-only mean/std | 430/430 runs report standardisation_fit_only=True | True |
| threshold calculation | empirical (1-alpha) quantile | same | np.quantile linear; 430/430 runs threshold_from_calibration_only=True | True |
| target FPRs | [0.001, 0.005, 0.01, 0.02, 0.05] | [0.001, 0.005, 0.01, 0.02, 0.05] | identical threshold keys in every run: ['0.001|0.005|0.01|0.02|0.05'] | True |
| primary FPR | 1% | 1% | 1% (stored primary operating point) | True |
| alert-budget protocol (P-BUDGET) | absent | present (secondary, transductive) | 430/430 runs carry budget_thresholds | True |
| event evaluation | event metrics present | event metrics + affiliation range metrics | event metrics stored in every run metrics.json | True |
| window construction | causal trailing window | same | 405/430 runs carry a window causality record | True |
| score direction | higher = more anomalous | same | convention preserved (no run uses a sign flip; see W1.7-B) | True |
| protocol version recorded per run | claimed via eval.yaml hash | claimed via eval.yaml hash | 0/430 runs record a protocol version or hash | False |

## 2. The decisive execution evidence

- executed calibration fraction, all 430 runs: **[0.099998, 0.099999, 0.1, 0.100005]** of the canonical official
  train (v1.1 = 10 %; v1.0 would be 20 %)
- runs carrying alert-budget thresholds: **430/430**
- runs with `threshold_from_calibration_only = true`: **430/430**
- runs with `standardisation_fit_only = true`: **430/430**
- runs carrying a window-causality record: **405/430**
- runs recording a protocol version or protocol hash: **0/430**

## 3. Code path (the actual protocol definition)

| protocol element | where it is actually defined | value |
|---|---|---|
| fit ratio | src/datasets/loader.py::SPLITS (hardcoded per dataset) | {'msl': 0.9, 'smap': 0.9, 'psm': 0.9, 'swat': 0.9, 'wadi': 0.9} |
| target FPRs | src/calibration/thresholds.py::TARGET_FPRS | [0.001, 0.005, 0.01, 0.02, 0.05] |
| quantile method | src/calibration/thresholds.py | linear |
| primary FPR | src/scoring/runner.py::PRIMARY_FPR | 0.01 |

## 4. Findings

| id | severity | finding | impact |
|---|---|---|---|
| R5-F1 | major | configs/protocol/eval.yaml is documentation-only: no module in src/ or scripts/ reads it, and no run records a protocol hash | the declared protocol version cannot be verified from a run record; it must be reconstructed from the stored array lengths and code constants |
| R5-F2 | minor | the version string was not bumped when the split changed (v1.0 -> v1.1) | documentation ambiguity only; execution is v1.1 on all 430 runs |
| R5-F3 | minor | PROTOCOL.md is titled v1.0 while its body defines v1.1 | documentation ambiguity only |

## 5. What cannot be verified

- The declared protocol version is **not** recorded per run. The reconstruction above relies
  on the stored calibration-array lengths and the current code constants, which is strong but
  indirect evidence.
- There is no git commit recorded per run either, so the exact code revision that produced a
  given run cannot be proven. The gap is structural (the run record schema has no such
  field), not a one-off omission.

## 6. Recommendation (no change made to the audited project)

1. Either make `eval.yaml` the real single source of truth (have `loader.py`,
   `calibration/thresholds.py` and `runner.py` read it), or delete the version claim and
   record the protocol constants inside every run record.
2. Record `protocol_version`, `protocol_hash` and `git_commit` in every run record.
3. Bump the version label to v1.1 (or v1.2 after the W1.7 reporting additions).

This audit does **not** modify `eval.yaml` or any other file of the audited project.
