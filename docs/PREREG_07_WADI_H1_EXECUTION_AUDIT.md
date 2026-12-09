# PREREG-07 WADI H1 执行记录审计（W3 终审子任务）

**阶段：** P1-NRS-PREREG-07 · W3 终审审计子任务
**分支：** `p1-nrs-prereg-07-final-audit`（HEAD `71b3359db2b69a4502271dd95fe1d556e20323bb`）
**审计对象：** `results/prereg06/h1/prereg07_h1_wadi__20261209T222633_927767_0000/h1.json`
**日期：** 2026-12-09
**性质：** 只读审计。**未读取任何 Test 数组或标签；未重跑任何计算；未修改 `h1.json`/`run.json`/`results/` 或 Git 状态。**
**结论：** **PASS（字段级）**；唯一 BLOCKED 项是"早前被丢弃尝试的执行方式"（无结果文件，不推断），不影响正式结果。

---

## 1. 审计对象与证据文件

| 文件 | 用途 | SHA-256 |
|---|---|---|
| `results/prereg06/h1/prereg07_h1_wadi__20261209T222633_927767_0000/h1.json` | **权威执行记录** | `51cbaf9720cecf9dfb3e80a3b7906207de9cec8df24f23691c063f3850ee8293` |
| `results/prereg06/h1/prereg07_h1_wadi__20261209T222633_927767_0000/status.json` | 运行状态 | `7a27f355a5d419ed5d29709b46f198314441df5a2869b065f46b5b3526aaa210` |
| `scripts/run_prereg07_h1_parallel.py` | 并行执行实现 | `c58079ccf0cbc4334ec5114b40654ae287c2b03b5aaff8c3aebadd43c14a97b8` |
| `src/training/h1.py`、`src/relationships/stability.py` | 冻结 H1 统计量与协议常量 | （定义性代码，逐行核对，见 §3） |
| `docs/PREREG_07_TRAINING_REPORT.md`（**本次修改前**） | 待统一文档（含错误表述） | `11be3fb4a2b230e18851d600efa4d90584a14496db71c9aec96d20abd274a7a2` |
| `docs/PREREG_07_TRAINING_REPORT.md`（**本次修改后**） | 已统一文档 | `d24e6228dcf1d4c4acf7fec848dc18087db5a47e1f6d1fab4e5a0c1be2e43162` |
| `docs/PREREG_07_ACCEPTANCE_REPORT.md` | 验收报告（表述原本正确，未改） | `227fd86b73a9fe2d8c6e1a21c805a6d6f28afae59a97a21deda4bacec57e2b2a` |
| `results/runs/_index.jsonl` | 运行索引（含早前尝试行） | `f88b0c3ad5c3de543115a45588086349c76516841aa1d869806d322085c2bf19` |
| `results/prereg07/training_summary.json` | 汇总交叉核验 | `79c28a361eb582aa53d27e0a9390159b84621f0bf3c40b30a2cf65ac817606f4` |

对比用四数据集串行记录（`prereg06_h1_*`，均无 `execution` 字段，属串行 `evaluate_stability` 路径）：

| 数据集 | h1.json SHA-256 | seconds |
|---|---|---:|
| SWaT | `19f91b1f28a55b22929d7e1ae4a69527913f1ef4ffad2d4a86fdc701ef5004f4` | 747.835 |
| PSM | `4f485af6c390d0d2917800c792595bc887d27f8be4bd57b9988b61bac0712d07` | 114.65 |
| MSL | `d6450d2e68e6c3b8da5f8789254f86f83c09ee4977931807a0e078c459b0ffe6` | 157.927 |
| SMAP | `fc9bd81a96e562eaab0d966f2b866acd877888ea2c738339968bdfeea1410e10` | 119.934 |

审计前后 `h1.json` 的 SHA-256 均为 `51cbaf97…ee8293`，确认结果文件未被改动。

---

## 2. 实际执行方式核查（线程 vs 进程）

### 2.1 权威记录

`h1.json` 的 `result.execution` 字段逐字为：

```json
"execution": {
  "mode": "thread_pool",
  "workers": 8,
  "shift_table_matches_serial": true
}
```

顶层 `warning` 字段同时记录：

> "Threaded execution computes the same frozen statistic (same shift table, blocks, estimator, seed); it is not a different test."

即记录明确声明为**线程（threaded）执行**，而非多进程。

### 2.2 代码实现证据

- `scripts/run_prereg07_h1_parallel.py:16` 从 `concurrent.futures` 导入 `ThreadPoolExecutor`；`--workers` 默认 8（`:70`）。
- `:94-103` 将 5000 个置换索引按 `indices[i::workers]` 切成 8 份，提交给 `ThreadPoolExecutor(max_workers=workers)`；各线程在同一进程内共享同一 `X` 与同一 shift 表，只并行计算互相独立的置换。
- 全仓库检索 `multiprocessing` 无任何命中；检索 `parallel_processes|process_pool|ProcessPool` 仅命中训练报告原文一处（即本次修正的笔误），**不存在进程池实现或进程池记录**。

结论：WADI H1 的执行方式是**单进程内的 8 线程线程池**（`execution.mode=thread_pool`，`workers=8`）。

### 2.3 文档比对

- 训练报告原 §5 第 58–61 段写"**多进程**并行执行同一置换表"与 "`execution.mode=parallel_processes`"——**错误**，无代码或记录支持。
- 验收报告第 39–41 行写"线程池并行执行…`execution.mode=thread_pool`"——**正确**。
- 判据以机器记录 `h1.json` 为准；训练报告已按 §6 最小修正。该错误是**文档笔误**，未改变任何结果字段。

---

## 3. 冻结检验定义一致性

### 3.1 统计量

- 统计量为 10 个连续 Fit 块的关系矩阵两两 Spearman 秩相关均值（undirected 上三角）：`stability.py` 的 `_mean_pairwise_stability` / `upper_tri_spearman`；观测 `n_pairs=45=C(10,2)`、`n_variables=127`，与记录一致。
- 并行脚本 `_compute`（`:54-64`）对每个置换逐变量 `np.roll` 循环移位后，调用与串行**完全相同**的 `_estimate_blocks` + `_mean_pairwise_stability(..., "undirected", None)`；观测值由同一 `stability_report` 计算。统计量定义与四数据集串行记录一致，不是新检验。

### 3.2 10 个 floor 公式块（n_fit = 470743）

`stability.py:19-29` 冻结 `edges_i = floor(i*n/k)`（`i=0..k`）。按该公式独立复算：

```
0, 47074, 94148, 141222, 188297, 235371, 282445, 329520, 376594, 423668, 470743
```

块长：`47074, 47074, 47074, 47075, 47074, 47074, 47075, 47074, 47074, 47075`；总和 470743；均值 47074.3。

- `h1.json` 的 `result.observed.blocks` 与 `result.slices` 与上述边界**逐项一致**（含 3 个 47075 行块；余数按 floor 公式分散，未全部压给末块）。
- `block_len = round(mean) = 47074`，与 `h1.json` 的 `block_len=47074` 一致。

### 3.3 5000 次置换、seed 2027、分母 5001、全置换有效

| 冻结项 | 协议定义 | h1.json 记录 | 判定 |
|---|---|---|---|
| 置换次数 | 5000（`PROTOCOL_H1_N_PERMUTATIONS`） | `n_permutations_requested=5000`、`n_permutations_effective=5000` | 一致 |
| seed | 2027（`PROTOCOL_H1_SEED`） | `seed=2027` | 一致 |
| shift 表生成 | `default_rng(2027)`，逐置换逐变量 `integers(lo, hi+1)` | 脚本 `build_shift_table` 用同一调用序列一次性生成 `(5000,127)` 表 | 一致 |
| shift 区间 | `[block_len, n_fit-block_len]` 闭区间 = `[47074, 423669]` | `shift_min=47074`、`shift_max=423669` | 一致 |
| p 值分母 | 5000+1 = 5001（固定） | `p_value_denominator=5001` | 一致 |
| 全置换必须有效 | 任一失败即 `NOT_IDENTIFIABLE`，分母不随有效数改变 | `n_permutations_failed=0` | 满足 |
| p 值 | `(1+#{null ≥ obs})/5001` | `empirical_p=0.0001999600079984003 = 1/5001` | 一致（零分布无 ≥ 观测值：零 q95=0.056011 ≪ 观测 0.546771） |

脚本 `:104-117` 在 `n_failed!=0` 时直接写出 `NOT_IDENTIFIABLE` 且不给 p 值；本次 `n_failed=0`、分母固定 5001，与 `stability.py:353-366` 的严格口径（`_assert_formal_h1_protocol` 要求 `p_value_denominator=5001`、`all_permutations_required=True`）一致。

### 3.4 与四数据集串行记录的字段级一致性

| 项目 | SWaT | PSM | MSL | SMAP | WADI（本次） |
|---|---:|---:|---:|---:|---:|
| status | OK | OK | OK | OK | OK |
| seed | 2027 | 2027 | 2027 | 2027 | 2027 |
| requested / effective / failed | 5000/5000/0 | 5000/5000/0 | 5000/5000/0 | 5000/5000/0 | 5000/5000/0 |
| p_value_denominator | 5001 | 5001 | 5001 | 5001 | 5001 |
| empirical_p | 2.0e-4 | 2.0e-4 | 2.0e-4 | 2.0e-4 | 2.0e-4 |
| block_len | 28404 | 7949 | 3499 | 8111 | 47074 |
| observed S_H1 | 0.5725 | 0.8172 | 0.4705 | 0.6333 | 0.5468 |
| null q95 | 0.1435 | 0.5857 | 0.2584 | 0.2237 | 0.0560 |
| seconds | 747.835 | 114.65 | 157.927 | 119.934 | 918.675 |

**记录 schema 差异（附注，非定义差异）：** WADI 记录由并行脚本自行组装 payload，未走 `evaluate_stability` 的返回结构，因此缺少 `strict_denominator`、`shift_distribution`、`permutation_failures`、`shifts_first_rep` 等容器字段；但上表所列冻结检验**实质字段全部存在且一致**，故记 PASS。

---

## 4. 有效性核查

| 核查项 | 记录值 | 结果 |
|---|---|---|
| 状态 | `status=OK`、`identifiable=true` | PASS |
| Test 隔离 | `test_accessed=false`、`run_scope=TRAINING_VALIDATION` | PASS |
| 有效置换 | `n_permutations_effective=5000` | PASS（5000/5000） |
| 失败置换 | `n_permutations_failed=0` | PASS（0 失败） |
| shift 表 vs 串行 RNG | `shift_table_matches_serial=true` | PASS（核查范围说明见下） |
| 运行状态文件 | `status.json`: `state=COMPLETED`、`test_accessed=false` | PASS |
| 运行索引 | `_index.jsonl` 第 10 行：`...222633...`、`seconds=918.675` | PASS（与 h1.json 一致） |
| 汇总交叉核对 | `training_summary.json` wadi h1：p / denominator / effective / failed / observed / null_q95 / block_len / seconds 全部一致 | PASS |
| Fit 规模 | `n_fit=470743` 与训练报告 WADI Fit 行 470743 一致；`n_features=127` 与变量数 127 一致 | PASS |
| 耗时/结束时间 | `seconds=918.675`、`end_time=2026-12-09T14:41:52.608211+00:00` | 记录完整 |

**`shift_table_matches_serial=true` 的核查范围说明：** 脚本 `verify_shift_sequence` 默认 `k=200`，即对**前 200 个置换**逐项复放串行 RNG 并与生成表比对；全表由其后的同一 `rng.integers(lo, hi+1, size=(5000,p))` 调用序列生成。由于"同一生成器 + 同一调用顺序 + 前 200 项实证一致"，全表与串行序列一致；该字段为可确认项（PASS），本条说明仅界定实证抽查范围，不构成 BLOCKED。

### 4.1 早前一次被丢弃的尝试（只记录可证据化部分）

`results/runs/_index.jsonl` 第 9 行存在更早的 WADI H1 索引：

```json
{"run_id": "prereg07_h1_wadi__20261209T215305_170422_0000", "dataset": "wadi", "run_scope": "TRAINING_VALIDATION", "test_accessed": false, "seconds": 1317.29}
```

但仓库内**不存在**该 run_id 的运行目录与 `h1.json`（`results/prereg06/h1/` 下仅有本次正式记录目录）。因此：

- 该次尝试的**执行方式（线程/进程）无法从文件确认 → 该项记 BLOCKED，不作推断**；
- 该次尝试不作为任何正式证据；正式结果仅为 `prereg07_h1_wadi__20261209T222633_927767_0000` 的 `h1.json`；
- 训练报告"多进程"表述与上述索引**无文件级关联**，其性质为文档笔误（已修正），不得解读为该次尝试的记录。

---

## 5. 为何不重跑

1. **证据自足**：`h1.json` 已逐字段记录执行方式、workers、shift 表核对、5000/5000、0 失败、seed、分母、block_len、shift 区间、观测/零分布与 p，足以完成执行方式与有效性核验；除"早前尝试执行方式"（与正式结果无关）外无未知项。
2. **交叉一致**：`training_summary.json`、`runs/_index.jsonl`、验收报告与 `h1.json` 的数值/口径一致，无冲突信号需要重算判定。
3. **只读审计约束**：本轮终审任务书要求只读审计，**禁止重跑、禁止改动 results 与 `h1.json`/`run.json`**；重跑会产生新 `run_id` 与不同哈希，破坏"结果—文档—审计"证据链。
4. **问题定位明确**：唯一缺陷是训练报告把"线程池"写成"多进程 / parallel_processes"，属文档笔误；修复只需改文档，不涉及任何统计计算。
5. **治理状态**：Test 未授权，训练阶段结果已定稿；重跑无科学增益且有违反冻结流程的风险。
6. 若未来因独立原因必须复核，应另立新的受控 run 并保留旧记录，不得覆盖本 run。

---

## 6. 已执行的文档统一

### 6.1 修改对象

仅改 `docs/PREREG_07_TRAINING_REPORT.md` 第 58–61 段的 WADI H1 说明段（2 处短语替换）；**其余文字、表格与数值未动**。

### 6.2 修改前（原文）

> WADI 的 H1 使用冻结统计量（10 块、5000 次置换、seed 2027、分母 5001、同 RNG shift 表），
> 因单进程 CPU 预计超过 2 小时，采用**多进程并行执行同一置换表**；shift 表在运行前与串行
> RNG 序列逐项核对，结果 JSON 记录 `execution.mode=parallel_processes` 与
> `shift_table_matches_serial=true`。这是实现并行化，不改变检验定义。

### 6.3 修改后（现行）

> WADI 的 H1 使用冻结统计量（10 块、5000 次置换、seed 2027、分母 5001、同 RNG shift 表），
> 因单进程 CPU 预计超过 2 小时，采用**线程池（8 workers）并行执行同一置换表**；shift 表在运行前与串行
> RNG 序列逐项核对，结果 JSON 记录 `execution.mode=thread_pool` 与
> `shift_table_matches_serial=true`。这是实现并行化，不改变检验定义。

逐处对照：

| # | 修改前 | 修改后 |
|---|---|---|
| 1 | 多进程 | 线程池（8 workers） |
| 2 | `execution.mode=parallel_processes` | `execution.mode=thread_pool` |

### 6.4 哈希

- 修改前 SHA-256：`11be3fb4a2b230e18851d600efa4d90584a14496db71c9aec96d20abd274a7a2`
- 修改后 SHA-256：`d24e6228dcf1d4c4acf7fec848dc18087db5a47e1f6d1fab4e5a0c1be2e43162`
- 验收报告表述原本正确，**未修改**，SHA-256：`227fd86b73a9fe2d8c6e1a21c805a6d6f28afae59a97a21deda4bacec57e2b2a`

### 6.5 未改动项

- `h1.json`、`status.json`、`results/` 下任何数据/汇总文件、`runs/_index.jsonl` 均未改动；审计前后 `h1.json` 哈希不变。
- 训练报告 §5 表格 WADI 行仍为"并行执行（见 `results/prereg06/h1/`）"：该行不含进程/线程表述、无错误内容，按最小改动原则未改。
- 未执行任何 `git add/commit/push/checkout`；提交由 Lead 统一执行。

---

## 7. 结论

**总体判定：PASS（字段级）。**

WADI H1 的正式记录确为**单进程内 8 线程的线程池**执行（`execution.mode=thread_pool`、`workers=8`、`shift_table_matches_serial=true`）；冻结检验定义（统计量、10 个 floor 边界块、5000 次置换、seed 2027、分母 5001、shift 区间闭区间、全置换有效）与四数据集一致；有效性满足（5000/5000 有效、0 失败）。训练报告"多进程 / execution.mode=parallel_processes"为文档笔误，已最小修正；**无需重跑**，不影响任何数值结论或 G78 状态。

逐项状态：

| # | 核查项 | 结果 | 依据 |
|---|---|---|---|
| 1 | 执行方式 = 线程池（single-process threads） | **PASS** | `h1.json` `execution.mode=thread_pool`；脚本 `ThreadPoolExecutor` |
| 2 | workers = 8 | **PASS** | `h1.json` `execution.workers=8`；脚本 `--workers` 默认 8 |
| 3 | shift 表与串行 RNG 一致 | **PASS** | `shift_table_matches_serial=true`；前 200 置换抽查 + 同一调用序列 |
| 4 | 置换 5000/5000 有效 | **PASS** | `n_permutations_requested=effective=5000` |
| 5 | 失败数 0 | **PASS** | `n_permutations_failed=0` |
| 6 | seed = 2027 | **PASS** | `seed=2027` |
| 7 | p 值分母 = 5001 | **PASS** | `p_value_denominator=5001` |
| 8 | block_len = 47074 | **PASS** | `block_len=47074` = round(mean=47074.3) |
| 9 | 10 个 floor 公式块 | **PASS** | `blocks`/`slices` 与 floor 复算逐项一致，覆盖 470743 行 |
| 10 | shift 区间 [47074, 423669] 闭区间 | **PASS** | `shift_min/shift_max` 与 `h1_shift_range` 一致 |
| 11 | p = 1/5001（零分布无 ≥ 观测值） | **PASS** | `empirical_p=0.0001999600079984003` |
| 12 | Test 未访问 | **PASS** | `test_accessed=false`；未读取任何 Test 数组/标签 |
| 13 | 与四数据集冻结定义一致 | **PASS** | 见 §3.4（schema 差异仅容器字段，非定义） |
| 14 | 早前被丢弃尝试的执行方式 | **BLOCKED** | 仅 `_index.jsonl` 索引行；无运行目录/h1.json，不推断 |

**审计者：** W3 子任务（h1-auditor）
**只读声明：** 未读 Test 数组/标签；未重跑；未改 `h1.json`/`run.json`/results/Git 状态；仅写本审计文件并完成 §6 的文档统一。
