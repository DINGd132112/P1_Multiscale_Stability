# W1.7-R2 / R4 运行索引匹配口径说明

**文件性质：** 口径澄清（append-only）。不修改任何 W1.7-R 原始审查文件。
**问题：** 同一批 430 条运行，R2 报告"429 条唯一匹配 + 1 条匹配到多条"，R4 报告"430 条均唯一匹配 scored record、0 条多重匹配"。二者是否矛盾？
**结论：** **不矛盾。** 它们是**两种不同的匹配范围（scope）**，且 R4 的 CSV 列名存在一处**命名缺陷**，导致读起来像冲突。两种口径下都是 **430 条唯一运行、无重复计数**。
**独立复算：** `scripts/audit_run_matching_scope.py` → `results/preregistration/matching_scope.json`（本次新写，未改动任何历史文件）。
**日期：** 2026-12-09
**状态：** 已解释（G0 通过条件之一）。

---

## 1. 两种口径的精确定义

| 口径 | 出现在 | 定义 | 统计对象 |
|---|---|---|---|
| **RAW scope** | R2 `w17_r2_run_hierarchy.csv::index_records_matching_config_hash` | `runs_index.jsonl` 中 **config_hash 等于该运行 metrics 记录内 config_hash** 的记录条数，**不区分 status 与后续分类** | 索引**记录** |
| **CLASSIFIED scope** | R4 `w17_r4_430_completed_crosscheck.csv::n_index_records_with_same_hash`（列名有误导） | 在上述记录中，被分类为 **`COMPLETED_SCORED`**（即"产出该存量 artefact 的那一条"）的记录条数 | 索引记录中被**采纳**的那一条 |

R4 的该列名不应叫 `n_index_records_with_same_hash`——它实际统计的是**分类为 COMPLETED_SCORED 的条数**。这是 R1/R4 代码中的命名缺陷（不影响数值，只影响可读性），已在 §5 记录，下一阶段元数据规范中必须改用无歧义字段名。

---

## 2. 唯一差异条目的逐项证据

涉及运行：`M_USAD / msl / seed42`。

| 证据 | 值 | 来源 |
|---|---|---|
| 该运行 metrics 内记录的 `config_hash` | `56aa3cf78897ee54` | `results/metrics/M_USAD/msl/seed42.json` |
| 该 hash 在 `runs_index.jsonl` 中出现的行号 | **142 与 143**（两行） | `results/metrics/runs_index.jsonl` |
| 两行内容是否完全相同 | 除 `seconds`（7.94 vs 7.47）外**完全一致**：dataset/detector/seed/status/config_hash/headline/error/experiment/tag 均相同 | 逐字段比对 |
| 两行的 `headline.ap` | 均为 `0.09992235191274074`，且等于该运行 metrics 中存储的 AP | 索引行 + metrics JSON |
| R2 该行的计数 | `index_records_matching_config_hash = 2` | `w17_r2_run_hierarchy.csv` |
| R4 该行的取值 | `matched_index_line = 142`，`n_index_records_with_same_key = 3`，`n_index_records_with_same_hash = 1` | `w17_r4_430_completed_crosscheck.csv` |
| R4 对该 hash 两条记录的最终分类 | 第 142 行 = `COMPLETED_SCORED`；第 143 行 = `DUPLICATE_RECORD` | `w17_r4_all_572_runs.csv` |
| R4 汇总中的多重匹配计数 | `n_stored_runs_with_ambiguous_hash = 0` | `w17_r4_reconciliation_summary.json` |

**解释：** 同一次执行被登记了两次（第 142、143 行）。R2 如实报告"有 2 条索引记录携带该 hash"；R4 进一步判定其中一条是真实产出记录、另一条是重复登记，因此"被采纳的 scored record"只有 1 条。两个数字分别为 2 与 1，对应同一事实。

---

## 3. 独立复算结果（本次新证据）

`scripts/audit_run_matching_scope.py` 直接从 `runs_index.jsonl` 与 430 个 `*.npz` + `metrics.json` 重建两种口径：

```json
{
  "n_index_records": 572,
  "n_stored_runs": 430,
  "n_unique_stored_config_hashes": 430,
  "raw_scope_distribution": {"1": 429, "2": 1},
  "classified_scope_distribution": {"1": 430},
  "runs_with_raw_count_gt_1": ["M_USAD/msl/seed42"],
  "duplicate_registrations": [{"line": 143, "config_hash": "56aa3cf78897ee54", "first_scored_line": 142}],
  "all_runs_have_one_classified_scored_record": true,
  "no_run_counted_twice": true
}
```

与两份历史审查文件完全一致：**RAW = 429×1 + 1×2；CLASSIFIED = 430×1。**

---

## 4. 一致性核对清单

| 核对项 | 结果 |
|---|---|
| 430 条完成运行是否有唯一运行记录（CLASSIFIED 口径） | **是**，430/430 各恰有 1 条 `COMPLETED_SCORED` |
| 是否存在同一运行被不同 run_id 重复登记 | **否**；430 个 `(dataset, detector, seed)` 互不相同，430 个 `config_hash` 互不相同 |
| 是否存在同一次执行被重复计数 | **否**；重复登记的第 143 行被分类为 `DUPLICATE_RECORD`，不计入 430 |
| 第 142/143 行如何处理 | 保留原始两行，不删除；第 142 行为产出记录，第 143 行标注为重复登记（`w17_r4_all_572_runs.csv`） |
| 430 条与 572 条的关系 | 572 = 430 `COMPLETED_SCORED` + 142 差异记录（71 条已完成但被替代的重跑 + 1 条重复登记 + 47 条评分阶段 OOM + 23 条训练阶段 OOM） |
| 索引 headline AP 与运行 metrics AP 是否一致 | **430/430 完全相等**（溯源检验通过） |

---

## 5. 已发现的命名缺陷（下一阶段修正，不回改历史文件）

| 位置 | 缺陷 | 影响 | 下一阶段做法 |
|---|---|---|---|
| R4 crosscheck CSV 列 `n_index_records_with_same_hash` | 名称暗示 RAW 口径，实际为 CLASSIFIED 口径 | 造成"430/0 vs 429/1"的读解冲突 | 新元数据规范使用 `raw_hash_record_count` 与 `scored_record_count` 两个无歧义字段（见 `docs/PROVENANCE_SPEC.md`） |
| R2 hierarchy CSV 缺少 `config_hash` 列 | 无法仅凭该文件定位具体是哪个 hash 有多重匹配 | 需回查 R4 CSV 或 metrics | 新规范要求运行索引必须携带 `config_hash` |
| R2 与 R4 对同一事实使用不同名称 | 跨文件对读成本高 | — | 新规范统一术语：`raw_matches` / `scored_matches` / `duplicate_registrations` |

以上三处**只记录、不修改**：`reports/w1_7_review/**` 属 W1.7-R 原始审查证据，受保护。

---

## 6. 结论

1. R2 的 "429/1" 与 R4 的 "430/0" **不是矛盾**，是 RAW 与 CLASSIFIED 两种口径的正常结果。
2. 两种口径都支持同一结论：**430 条完成运行唯一、可追溯、无重复计数**。
3. 唯一差异条目（`M_USAD/msl/seed42`，索引 142/143 行）是**同一次执行被登记两次**，不构成新的运行。
4. 无需修改任何历史文件，无需重新运行模型；本说明与独立复算脚本共同构成该口径的正式记录。
5. **不标记 BLOCKED。**
