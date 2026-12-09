# PREREG-07 最终准入核验报告（FINAL ADMISSION AUDIT）

**任务：** P1-NRS-PREREG-07-FINAL-AUDIT（Final Admission Audit & Test Authorization Readiness）
**性质：** 预注册协议一致性审计、验收门补充、实验溯源修复与正式 Test 准入准备
**分支：** `p1-nrs-prereg-07-final-audit`（自 `p1-nrs-prereg-07` = `71b3359` 建立）
**日期：** 2026-12-09
**机器可读验收：** [`results/prereg07/final_audit_acceptance.json`](../results/prereg07/final_audit_acceptance.json)
**状态：** **`TRAINING_STAGE_BLOCKED_AUDIT_REQUIRED`**

---

## 0. 结论摘要

**本轮核验发现并固定了一个 P0 级预注册一致性缺陷：**

> **Paper 1 的冻结协议与预注册声明使用 FB v1.1 90/10 切分，但代码实现与 PREREG-06/07 全部
> 训练阶段运行实际使用 60/20/20。**

因此：

1. **G89（协议切分一致性门）= FAIL**；新增审计门 G90/G91/G92/G93 = PASS（其中 G92/G93 仅表示
   材料完整，不代表 G18 通过、更不代表 Test 授权）。
2. 原有 G71–G88（0 FAIL / 0 BLOCKED）**原样保留**，但它们没有检查切分，不能覆盖本发现。
3. 现有五数据集训练结果与五数据集 H1 结果是**协议不一致的训练阶段证据**，不是正式 Paper 1 结果；
   **保留、不删、不改、不重跑**。
4. 最终准入状态：**`TRAINING_STAGE_BLOCKED_AUDIT_REQUIRED`**。
5. 治理状态未变：`experiment_authorisation = NOT_GRANTED`、`seal_status = DEFERRED_PENDING_REVIEW`、
   `G18 = BLOCKED_PENDING_OWNER_DECISION`、`margin = null`、Test 未访问、H2–H4 未运行。
6. 本轮**未访问 Test、未重训、未重跑 H1、未修改协议/模型/负对照/比较族/历史记录**。

**本任务完成不代表 Test 自动获得授权。**

---

## 1. 最终状态判定（对应任务书 §十一）

| 情况 | 条件 | 是否适用 |
|---|---|---|
| A：切分问题解决、训练结果可接受 | 负责人确认 → 协议=运行 → G89 PASS → 其余门 PASS | **否**（G89 FAIL，切分未解决） |
| B：切分问题需要重新训练 | 审计证明 90/10 是正式定义、60/20/20 未获批准，现有结果协议不一致 | **是** → `TRAINING_STAGE_BLOCKED_AUDIT_REQUIRED` |
| C：负责人尚未决定 | 90/10 与 60/20/20 的历史来源无法唯一确定 | **否**（来源可唯一还原：五处声明一致为 90/10；60/20/20 属 3 数据集 P1 数据审计协议，协议原文标为 NOT used） |
| D：全部准入满足但 Test 未授权 | G89 PASS + 其余 PASS | **否**（G89 FAIL） |

**判定为 B 的依据：** 声明层五处独立一致（协议真源、预注册 §7、实验设计、溯源规范、五数据集指纹清单），
且 90/10 边界在 `results/preregistration/data_fingerprints.json` 中**早于任何 PREREG-06/07 运行**冻结；
60/20/20 仅出现在 W0–W1 的 3 数据集 P1 数据审计实现与 9 条 smoke 运行中，协议修订史中无任何批准记录。

**执行方没有自行决定 90/10 或 60/20/20**：本报告只记录“冻结文件声明什么、代码与运行实际做了什么”。
正式切分的最终确认权与是否重训的决定权在负责人，见
[`docs/PREREG_07_SPLIT_DECISION_REQUEST.md`](PREREG_07_SPLIT_DECISION_REQUEST.md)（`OWNER_DECISION = PENDING`）。

---

## 2. 核心发现：P0 数据切分冲突

| 层 | 证据 | 切分 |
|---|---|---|
| 协议真源 | `configs/protocol/paper1_prereg_v1.yaml#data.split_definition`（v1.3.0，`ea2a57f3…`） | **FB v1.1 90/10**（Fit 前 90%、Calib 后 10%、无 Val） |
| 预注册 | `docs/PAPER1_EXPERIMENT_PREREGISTRATION.md` §7 | FB v1.1 90/10；与 P1 60/20/20 严格分离 |
| 实验设计 | `docs/EXPERIMENT_DESIGN.md` | “FB v1.1 90/10 切分”为固定元素 |
| 溯源规范 | `docs/PROVENANCE_SPEC.md` | `split_id` 固定 `FB_v1.1_90_10` |
| 预注册指纹清单 | `results/preregistration/data_fingerprints.json` | 五数据集 90/10 边界 |
| 实现 | `src/data/splits.py`（默认 0.6/0.2）、`src/data/dataset.py`（默认 0.6/0.2） | **60/20/20**，且无法表达 90/10（强制 `0<val_frac<1`） |
| 调用 | `src/training/pipeline.py:163`、`src/training/h1.py:32` | `prepare_dataset(dataset, verbose=False)`，**不传切分参数** |
| 运行 | 五份 cache `.meta.json`、五份 `run.json`、五份 `h1.json` | **60/20/20** |
| 历史 | 430 条满基线运行（W1.7-A） | FB 90/10（另一实验协议，边界清晰） |

**逐数据集差异（协议 vs 实际）：**

| 数据集 | 协议 Fit | 实际 Fit | 协议 Calib | 实际 Calib | 实际 Val | 实际 Test（仅元数据） |
|---|---:|---:|---:|---:|---:|---:|
| SWaT | 426,060 | 284,040 | 47,340 | 94,680 | 94,680 | 449,919 |
| PSM | 119,233 | 79,489 | 13,248 | 26,496 | 26,496 | 87,841 |
| MSL | 52,485 | 34,990 | 5,832 | 11,664 | 11,663 | 73,729 |
| SMAP | 121,665 | 81,110 | 13,518 | 27,036 | 27,037 | 427,617 |
| WADI | 706,114 | 470,743 | 78,457 | 156,914 | 156,914 | 172,803 |

**根因：** W0–W1（`ded9b7c`）按 3 数据集 P1 数据审计协议（`p1-data-v1.0`，60/20/20）写了数据层；
PREREG-01（`fdc78c6`）起的协议真源声明 FB v1.1 90/10 并明确排除 60/20/20，但从未把协议切分接入
数据准备代码；PREREG-06/07 直接使用代码默认值；G71–G88 无切分检查 → 冲突未被发现。

**科学后果（如实披露）：**

* **H1**：协议要求 90% Fit 段上的 10 块稳定性检验，实际在 60% Fit 段完成 → H1 的 p 值/块长/观测统计量
  不能代表协议定义下的 H1；
* **参考关系 `G_ref` 与滚动评分**：仅用 60% 训练数据（协议 90%），Val 段在协议中不存在；
* **阈值校准**：实际 Calib = 官方 train 80%–100%，其中 80–90% 正是 FB v1.1 采用 90/10 时要规避的
  漂移段（父项目 `docs/PROTOCOL.md` v1.1 记录 PSM 80–90% 段 mean shift 1.41σ）→ 低 FPR 结论须先解决切分；
* **不变**：研究方向、三层异常定义、A1/A2/A_cap/B1/B2/C1/C2/D/E 定义、32/128/512 多尺度、
  H2 四必要族、H1 统计量定义、5000 次置换、seeds 42–46、事件匹配、FPR 非劣性框架。

详细审计：[`docs/PREREG_07_SPLIT_PROVENANCE_AUDIT.md`](PREREG_07_SPLIT_PROVENANCE_AUDIT.md)；
矩阵：[`results/prereg07/split_provenance_audit.csv`](../results/prereg07/split_provenance_audit.csv)。

---

## 3. 工作包执行结果

| 包 | 内容 | 结果 |
|---|---|---|
| W0 | 状态与历史证据快照（Git/远程/工作区/关键文件哈希/授权状态/已有验收/Test 隔离） | **完成**：[`docs/PREREG_07_FINAL_AUDIT_BASELINE.md`](PREREG_07_FINAL_AUDIT_BASELINE.md)、`results/prereg07/final_audit_baseline.json` |
| W1 | P0 切分来源只读审计（协议/文档/代码/运行/历史）+ 审计矩阵 + 决策路径 | **完成**：`FAIL`；审计文档、CSV（34 行）、决策请求 |
| W2 | 新增 G89 门 + 自动测试 | **完成**：`src/audit/split_consistency.py`、`scripts/verify_prereg07_g89.py`、`tests/test_protocol_split_consistency.py`（14 项全过）、`results/prereg07/g89_split_consistency.json` |
| W3 | WADI H1 执行方式审计与文档统一 | **完成**：[`docs/PREREG_07_WADI_H1_EXECUTION_AUDIT.md`](PREREG_07_WADI_H1_EXECUTION_AUDIT.md)；训练报告已改为 `thread_pool` |
| W4 | Git 证据链溯源 | **完成**：[`docs/PREREG_07_GIT_PROVENANCE_AUDIT.md`](PREREG_07_GIT_PROVENANCE_AUDIT.md) |
| W5 | FPR 非劣界负责人决策材料 | **完成**：[`docs/PREREG_07_FPR_OWNER_DECISION.md`](PREREG_07_FPR_OWNER_DECISION.md)；`margin = null`、`OWNER_DECISION = PENDING`；另报告 7 项协议/设计/代码表述差异（仅报告、未修改任何文件，见该文档 §6.3） |
| W6 | 正式 Test 授权申请（申请，不是授权） | **完成**：[`docs/PREREG_07_FINAL_TEST_AUTHORIZATION_REQUEST.md`](PREREG_07_FINAL_TEST_AUTHORIZATION_REQUEST.md) |
| W7 | 最终验收 G89–G93 + 验收 JSON + 本报告 | **完成**：G89 FAIL，G90/G91/G92/G93 PASS；`final_status = TRAINING_STAGE_BLOCKED_AUDIT_REQUIRED` |

### 3.1 WADI H1 审计结论（W3）

`results/prereg06/h1/prereg07_h1_wadi__20261209T222633_927767_0000/h1.json` 记录
`execution.mode = thread_pool`、`workers = 8`、`shift_table_matches_serial = true`、
5000/5000 有效、0 失败、seed 2027、分母 5001、10 个 floor 公式块（覆盖 470,743 行）。
实际实现为 `ThreadPoolExecutor` 单进程 8 线程；仓库内无 `multiprocessing`。
**结论：不重跑 H1。** 训练报告原“多进程 / `parallel_processes`”表述已更正为“线程池 / `thread_pool`”。
早期一次 H1 尝试仅存在于 `_index.jsonl`（无 run 目录/h1.json），其执行方式**记为 BLOCKED，未猜测**。

---

## 4. 验收门（G89–G93）

### 4.1 定义与结果

| Gate | 输入证据 | 检查逻辑 | PASS | FAIL | BLOCKED | 输出 | 结果 |
|---|---|---|---|---|---|---|---|
| **G89** | 协议 YAML、实现默认值与调用点（AST）、预注册指纹清单、五数据集 cache meta、五份 run.json、五份 h1.json、W1.7-A 历史审计 | 协议切分 == 实现默认值 == 缓存切分 == 运行记录（`split_id`/fit/calib/test 行数）== H1 Fit 段；缓存键区分切分；历史协议边界显式；run hash 匹配 | 全部一致且负责人已确认 | 任一具体冲突 / split_id 不一致 / 两套协议混入同一结果集 | 证据缺失，或负责人未确认 | `results/prereg07/g89_split_consistency.json` | **FAIL**（C2/C4/C8 FAIL；C5/C6 BLOCKED） |
| **G90** | WADI `h1.json`、训练报告、H1 审计文档 | 线程池、8 workers、shift 表=串行、5000/5000、0 失败、seed 2027、分母 5001、10 块覆盖 Fit、`test_accessed=false`、文档不再矛盾 | 全部字段一致 | 任一字段矛盾或文档矛盾 | h1.json 缺失 | 报告内 | **PASS**（13/13） |
| **G91** | `git` 只读、W0 快照 JSON、W4 文档 | 四个原始提交存在未改写、审计 HEAD 是 `71b3359` 后代、`master` 未动、W0/W4 文档存在、审计分支已推送 | 全部满足 | 提交被改写/丢失、master 移动、分支非后代 | 审计分支尚未推送 | 报告/JSON | **PASS** |
| **G92** | `docs/PREREG_07_FPR_OWNER_DECISION.md`、协议 margin/G18 | 四指标、统计方法、空白决策块齐全；`margin=null`；G18 未变 | 材料完整且 margin/G18 未变 | 材料缺失或 margin/G18 被改 | 不适用（缺失即 FAIL） | 报告/JSON | **PASS**（仅表示材料完整） |
| **G93** | `docs/PREREG_07_FINAL_TEST_AUTHORIZATION_REQUEST.md`、治理状态 | 已就绪/未就绪/授权边界/授权记录字段齐全；含 G89 FAIL；治理未变 | 申请完整且治理未变 | 申请缺失或治理被改 | 不适用（缺失即 FAIL） | 报告/JSON | **PASS**（仅表示申请完整，**不授权**） |

> **G92 PASS ≠ G18 PASS；G93 PASS ≠ Test 已授权；G89 FAIL 是唯一阻塞准入的门。**

### 4.2 原有 G71–G88

`results/prereg07/acceptance.json` 原样保留（18 个 gate、0 FAIL / 0 BLOCKED、
`final_status = TRAINING_STAGE_COMPLETE_PENDING_TEST_AUTHORIZATION`）。
该历史结论**只在其检查范围内成立**：G71–G88 没有“协议切分 vs 实际执行”的检查，因此不能覆盖 G89 的发现；
本审计不重写该 JSON（append-only）。

---

## 5. 科学风险（保留原有结论，不因审计而改变）

* **H1（RQ1）**：支持 Fit 正常关系的时间稳定性（五数据集 5/5，permutation p = 2.0e-4，5000/5000 有效）——
  但这是在 60% Fit 段上的结果，需在 90/10 下重算后才可作为协议结论。
* **B2 对跨变量时间对齐敏感**：D4′（固定边际破坏关系）在五数据集均近 0。
* **B2 对正确参考关系的独立检测价值尚未证明**：D2（错误参考图）/D3（时间错位）/E（随机图）与 B2 的相关在
  SWaT 0.995/0.961/0.738、PSM 0.982/0.844/0.246、MSL 0.851/0.521/0.781、SMAP **−0.644**/0.648/**−0.641**、
  WADI 0.996/0.995/0.945。
* **SMAP 反向相关不可忽略**；**H2-D/H2-E 允许在正式 Test 中失败**；**不得修改比较族或负对照标准**。
* 训练阶段诊断**不得**写成正式检测性能结论；H2–H4 未运行。

---

## 6. 治理状态（未改变）

| 项 | 值 |
|---|---|
| `experiment_authorisation` | `NOT_GRANTED` |
| `seal_status` | `DEFERRED_PENDING_REVIEW` |
| 协议版本 / hash | `p1-nrs-prereg-v1.3.0` / `ea2a57f397c72a48b46d0695a7439dd4524d1a175b8aeb5afe3c9628918bf701` |
| `G18` | `BLOCKED_PENDING_OWNER_DECISION` |
| FPR margin | `null` |
| 正式 Test 访问 | **未访问**（5 训练记录 + 5 H1 记录全部 `test_accessed=false`） |
| H2-A / H2-D / H2-E / H2-CAP | **NOT_RUN** |
| H3 / H4 | **NOT_RUN** |
| `final_freeze.json` | 未修改（保持外部历史记录） |
| `master` | 未合并（`314d060`） |

---

## 7. 交付物

### 7.1 审计文档

1. [`docs/PREREG_07_FINAL_AUDIT_BASELINE.md`](PREREG_07_FINAL_AUDIT_BASELINE.md)
2. [`docs/PREREG_07_SPLIT_PROVENANCE_AUDIT.md`](PREREG_07_SPLIT_PROVENANCE_AUDIT.md)
3. [`docs/PREREG_07_SPLIT_DECISION_REQUEST.md`](PREREG_07_SPLIT_DECISION_REQUEST.md)
4. [`docs/PREREG_07_WADI_H1_EXECUTION_AUDIT.md`](PREREG_07_WADI_H1_EXECUTION_AUDIT.md)
5. [`docs/PREREG_07_GIT_PROVENANCE_AUDIT.md`](PREREG_07_GIT_PROVENANCE_AUDIT.md)
6. [`docs/PREREG_07_FPR_OWNER_DECISION.md`](PREREG_07_FPR_OWNER_DECISION.md)
7. [`docs/PREREG_07_FINAL_TEST_AUTHORIZATION_REQUEST.md`](PREREG_07_FINAL_TEST_AUTHORIZATION_REQUEST.md)
8. `docs/PREREG_07_FINAL_AUDIT_REPORT.md`（本文件）

### 7.2 机器可读结果

1. [`results/prereg07/split_provenance_audit.csv`](../results/prereg07/split_provenance_audit.csv)（34 行）
2. [`results/prereg07/split_provenance_audit.json`](../results/prereg07/split_provenance_audit.json)
3. [`results/prereg07/g89_split_consistency.json`](../results/prereg07/g89_split_consistency.json)
4. [`results/prereg07/final_audit_acceptance.json`](../results/prereg07/final_audit_acceptance.json)
5. [`results/prereg07/final_audit_baseline.json`](../results/prereg07/final_audit_baseline.json)

### 7.3 代码与测试

1. [`scripts/prereg07_final_split_audit.py`](../scripts/prereg07_final_split_audit.py)（W1 审计，只读）
2. [`src/audit/split_consistency.py`](../src/audit/split_consistency.py)（G89 规则库）
3. [`scripts/verify_prereg07_g89.py`](../scripts/verify_prereg07_g89.py)
4. [`tests/test_protocol_split_consistency.py`](../tests/test_protocol_split_consistency.py)（14 项全过）
5. [`scripts/prereg07_final_audit_snapshot.py`](../scripts/prereg07_final_audit_snapshot.py)
6. [`scripts/verify_prereg07_final_audit.py`](../scripts/verify_prereg07_final_audit.py)（G89–G93）
7. 最小文档修订：`docs/PREREG_07_TRAINING_REPORT.md`（仅 WADI H1 表述）

**未创建任何新的模型训练模块；未修改协议 YAML、模型、负对照、比较族、历史结果。**

---

## 8. Git 交付

| 项 | 值 |
|---|---|
| 审计分支 | `p1-nrs-prereg-07-final-audit` |
| 分支起点 | `71b3359db2b69a4502271dd95fe1d556e20323bb`（= `origin/p1-nrs-prereg-07`，未变） |
| 审计起点工作区 | 干净 |
| `master` | `314d060eb3a71fd418f1655b3b6c264ae59e6324`（未合并、未移动） |
| 验收 JSON 生成时 HEAD / 远程 | `results/prereg07/final_audit_acceptance.json` 的 `head` / `gates[G91].evidence.remote_audit_head` 字段记录生成时的实际值（G91 校验时本地=远端审计分支） |
| 最终文档/证据提交 | `git log --oneline -1`（本报告与验收 JSON 之后的提交不改变任何 gate 状态，G91 只要求审计分支包含起点提交且原始提交未改写） |
| 本地与远程一致性 | 推送后核对：`origin/p1-nrs-prereg-07-final-audit` = 本地 HEAD（`git ls-remote --heads origin`） |
| 原始四个提交 | 未改写（G91 校验通过） |

**审计提交（append-only）：**

| 提交 | 内容 |
|---|---|
| `1f33a02` | W1 切分来源只读审计 |
| `7e14ac7` | W2 G89 门 + 14 项测试 |
| `516f357` | W3 WADI H1 审计与文档统一 |
| `0069366` | W5–W6 FPR 决策材料与 Test 授权申请 |
| `e647fd2` | W0–W4 快照与 Git 溯源 |
| 本提交 | W7 最终验收（G89–G93）、验收 JSON、本报告 |

---

## 9. 未完成 / 阻塞事项

| 事项 | 状态 | 原因 |
|---|---|---|
| 正式 Test 评价（AP/AUROC/F1/FPR/事件） | **NOT_RUN** | 未授权；Val 无标签 |
| H2-A / H2-D / H2-E / H2-CAP | **NOT_RUN** | 需 Test 标签与正式授权 |
| H3 / H4 | **NOT_RUN** | 条件于 H2 |
| FPR 非劣界冻结（G18） | **BLOCKED_PENDING_OWNER_DECISION** | `margin = null`，材料已完备 |
| **切分定义确认（G89）** | **FAIL / OWNER_DECISION = PENDING** | 协议 90/10 vs 实现与运行 60/20/20 |
| 协议封印 | `DEFERRED_PENDING_REVIEW` | 未执行 |
| 90/10 下的重训与 H1 重跑 | **未执行（等待负责人决定）** | 任务书禁止自行重跑 |

---

## 10. 对任务书 §15 五个问题的回答

**A. 协议一致性**
1. Paper 1 正式切分是 **FB v1.1 90/10**（Fit 前 90%、Calibration 后 10%、无 Val）。
2. 支持证据：协议真源 `data.split_definition`、预注册 §7、实验设计固定元素、溯源规范 `split_id`、
   五数据集指纹清单（90/10 边界），五处独立一致。
3. 430 条历史 Baseline 使用 **FB v1.1 90/10**（86×5，calibration 长度 5,832/13,518/13,248/47,340/78,457 全部精确匹配）。
4. 五数据集实际运行使用 **60/20/20**（训练与 H1 均如此）。
5. 差异原因：W0–W1 数据层按 3 数据集 P1 数据审计协议（60/20/20）实现，PREREG-01 起协议声明 90/10
   但未接入数据层，训练入口从不传切分参数，验收门禁不检查切分。
6. **需要重新训练**（若负责人确认 90/10）；最小清单见决策请求 §7。本轮不执行。
7. **不修订协议 hash**：协议文本与 90/10 一致，问题在实现与运行；若负责人改选 60/20/20，则必须走
   append-only 版本升级（v1.4.0 + 新 hash），不得就地改写。

**B. 验收结果**
1. G89：**FAIL**（C2/C4/C8 FAIL；C5/C6 BLOCKED）
2. G90：**PASS**
3. G91：**PASS**
4. G92：**材料完成 PASS**（≠ G18 PASS）
5. G93：**申请完成 PASS**（≠ Test 授权）
6. 是否存在 BLOCKED/FAIL：是——G89 FAIL；G89 的 C5/C6 为 BLOCKED（运行记录缺 `split_id/fit_rows/test_rows`）。

**C. 科学风险**（保留原始结论，未修改）
H1 支持 Fit 正常关系时间稳定性（60% Fit 段结果）；B2 对跨变量时间对齐敏感；B2 对正确参考关系的
独立检测价值尚未证明；D2/D3/E 高相关风险如实披露；SMAP 反向相关不可忽略；H2-D/H2-E 允许失败；
不得修改比较族或负对照标准。

**D. 治理状态**
`experiment_authorisation = NOT_GRANTED`；`seal_status = DEFERRED_PENDING_REVIEW`；
`G18 = BLOCKED_PENDING_OWNER_DECISION`；`margin = null`；Test 未访问；Test 未授权。

**E. 最终建议**（三选一，明确作答）
> **结论 3：现有训练结果需要重新执行。**
> 同时需要负责人先确认切分协议（见决策请求，`OWNER_DECISION = PENDING`）。
> 在切分确认与按 90/10 重训完成、G89 PASS 之前，**不得进入正式 Test 授权审批**。

---

## 11. 停止声明

PREREG-07 最终准入核验完成，**立即停止工程扩展**，等待负责人及 ChatGPT 复审。

* 未访问 Test；
* 未启动 H2–H4；
* 未将训练阶段诊断写成正式检测性能结论；
* 未修改协议、模型、负对照、比较族、历史记录、`master`、`final_freeze.json`；
* G89 = FAIL 保持原样，未被任何方式改写为 PASS。
