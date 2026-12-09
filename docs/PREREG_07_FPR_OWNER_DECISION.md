# PREREG-07 FPR 非劣界负责人决策文档（OWNER DECISION）

**编号：** P1-NRS-PREREG-07 · W5（最终准入审计版本）
**性质：** 供项目负责人决策使用；**不是冻结协议的一部分**；**本文件不填写、不推荐任何界值**
**协议真源：** `configs/protocol/paper1_prereg_v1.yaml`（`p1-nrs-prereg-v1.3.0`，协议 hash
`ea2a57f397c72a48b46d0695a7439dd4524d1a175b8aeb5afe3c9628918bf701`）
**机器证据：** `results/prereg07/acceptance.json`、`results/prereg07/b2_diagnostic_summary.json`
**实现：** `src/evaluation/noninferiority.py`（正式入口 `evaluate_non_inferiority_from_protocol`）
**日期：** 2026-12-09

---

## 0. 当前状态（任何人不得由 AI 代改）

```text
OWNER_DECISION = PENDING
G18 = BLOCKED_PENDING_OWNER_DECISION
margin = null
experiment_authorisation = NOT_GRANTED
seal_status = DEFERRED_PENDING_REVIEW
test_accessed = false
```

**最终准入审计背景（与本决策并列但独立）：** 本次最终准入审计的 W1 发现
**G89 = FAIL**：冻结协议声明切分 `FB_v1.1_90_10`（Fit = 官方 train 前 90%，Calibration =
其余 10%，无 Val），但 `src/data/splits.py::build_splits` 与 `src/data/dataset.py::prepare_dataset`
默认 `fit_frac=0.6, val_frac=0.2`，且五个 PREREG-07 训练运行与五个 H1 运行实际使用的都是
60/20/20。因此最终准入状态为 **`TRAINING_STAGE_BLOCKED_AUDIT_REQUIRED`**，现有 PREREG-07
训练/H1 结果只是**协议不一致的训练阶段证据**，不是正式 Paper 1 结果。上述训练结果**同样不能**
用来反推本文件的任何界值。W1 审计文档与机器可读证据见
`docs/PREREG_07_SPLIT_PROVENANCE_AUDIT.md`、`results/prereg07/g89_split_consistency.json`、
`results/prereg07/split_provenance_audit.json`。

---

## 1. 四个强制指标（定义、单位、单侧 U95 判定规则）

FPR 只在**官方 Test 切分的正常点**（`label == 0`）上计算；标签只用于遮蔽正常点，不用于选阈值。
记方法组为 method、参照组为 reference；`U_{0.95}(x)` 为单侧 95% 置信上界。
四个指标**同等强制**：任何一个缺失、为空、含未知指标、非有限或为负，一律返回
`INVALID_CONFIGURATION`，**绝不返回 PASS**。

| 键 | 指标 | 定义 | 单位 | 方向 | 单侧 U95 判定规则 |
|---|---|---|---|---|---|
| `abs` | 绝对 FPR 差（absolute FPR difference） | `ΔFPR = FPR_method − FPR_reference`（正常点上） | FPR（0–1 比例） | 越小越好 | 非劣当且仅当 `U_{0.95}(abs) ≤ margin_abs` |
| `rel` | 相对 FPR 比值（relative FPR ratio） | `(FPR_method + ε) / (FPR_reference + ε)`，ε 为平滑常数（当前代码 `EPS = 1e-9`） | 比值（无量纲） | 越小越好 | 非劣当且仅当 `U_{0.95}(rel) ≤ margin_rel` |
| `burden` | 每万正常步额外误报（false alarms per 10,000 normal steps） | `10000 × ΔFPR` | 误报数 / 10,000 正常步 | 越小越好 | 非劣当且仅当 `U_{0.95}(burden) ≤ margin_burden` |
| `block_max` | 最大时间块 FPR 差（maximum time-block FPR difference） | `max_b FPR_method,b − max_b FPR_reference,b`，b 为官方 Test 按行序等宽切出的 10 个连续时间块；**每个 bootstrap 重采样内重新计算** | FPR（0–1 比例） | 越小越好 | 非劣当且仅当 `U_{0.95}(block_max) ≤ margin_block_max` |

**判定逻辑的性质：** 这是"上界 ≤ 界值"的单侧非劣性检验，不是点估计比较。点估计低于界值不构成
PASS；四个指标中任一项上界越界即 FAIL，即使其余三项通过。`abs` 与 `burden` 是**同一统计量的
不同单位**，必须满足 `margin_burden = 10000 × margin_abs`（否则 `INVALID_CONFIGURATION`）。

---

## 2. 冻结的统计方法（不得修改）

来源：协议 `evaluation.fpr_non_inferiority.statistical_test`，实现 `src/evaluation/noninferiority.py`。

| 项目 | 冻结值 / 规则 |
|---|---|
| 方法 | 单侧配对非重叠时间块 Bootstrap（`one-sided paired non-overlapping block bootstrap`） |
| 配对方式 | 标签、方法报警序列、参照报警序列使用**同一组时间块索引**（`identical block indices`） |
| 重复次数 | 目标 5000 次；有效次数单独报告（`n_reps_effective`） |
| 时间块数 | 10 个等宽、连续、不重叠的时间块，覆盖官方 Test 切分（按行序，label-free 边界） |
| 单侧水平 | `alpha_one_sided = 0.05`，即取每个重采样指标分布的 `U_{0.95}` 作为置信上界 |
| 最小有效次数 | `minimum_valid_reps = 200`；有效次数不足 → `NOT_IDENTIFIABLE`（绝不当 PASS） |
| 无效样本处理 | 重采样后没有正常点、或块最大值不可估计的 replicate 丢弃，并报告有效次数 |
| 联合判定 | **PASS 当且仅当四个指标各自的 `U_{0.95}` 全部 ≤ 对应 margin**（all four must pass） |
| `block_max` 规则 | 每次重采样内重新计算，不能使用原始序列的块最大值 |
| 单位一致性 | `margin_burden == 10000 × margin_abs`；不一致 → `INVALID_CONFIGURATION` |
| 状态优先级 | `BLOCKED_PENDING_OWNER_DECISION` > `NOT_IDENTIFIABLE` > `FAIL` > `PASS`（详见 §6 差异 4） |
| 正式入口 | `src/evaluation/noninferiority.py::evaluate_non_inferiority_from_protocol`（从已校验协议读取 5000/10/0.05/metric_keys/margin，不允许覆盖） |

**明确禁止（协议 `forbidden` 与 `cannot_use_nonsignificance`）：**

1. **非显著差异不是非劣性**：`FPR 差异不显著` 不能作为 PASS 证据，也不能作为"证据不足"的默认通过；
2. 禁止用点估计比较（`delta ≤ margin`）代替单侧上界检验；
3. 禁止使用非配对 bootstrap；
4. 禁止从本轮 Test FPR、B2 与 A2 的实际性能差、哪个界值更容易通过、或哪个数据集结果更好中
   选择界值；
5. 禁止因结果不理想而事后修改界值、删除指标、只选最容易通过的一项，或把 G18 改写为 PASS；
6. 禁止在低 FPR 不可识别（`target_fpr × calibration_ESS < 10`）时报告该工作点的性能结论；
7. 禁止混用 P-CAL 之外的阈值规则（如 P-ADAPT/P-BUDGET）来改善 FPR 后再比较。

界值必须在**查看本轮任何 Test 结果之前**冻结；冻结后不得再改。上述方法在界值冻结时
**一并确认不变**（这四个指标、5000/10/0.05/200 的定义不随界值数值变化）。

---

## 3. 候选界值量级的定性后果（**不含任何数值，不含推荐**）

本节只描述"界值相对应用容忍度落在不同量级时的判定与应用含义"，**不给出任何示例数值，也不
推荐任何量级或数值**。真实数值只能由项目负责人依据其应用容忍度/误报成本定义给出。

| 量级（相对应用容忍度） | 对判定的定性后果 | 应用含义 | 对论文表述的约束 |
|---|---|---|---|
| **小**（接近"几乎不接受额外误报"） | 只有方法 FPR 与参照几乎相同时上界才可能 ≤ 界值；任何可观测的 FPR 增加都会使 FAIL；抽样噪声/上界宽度可能主导判定 | 误报成本被视为极高，检测增益必须"误报代价近乎为零"才可接受 | 若 PASS，只能表述为"在严格误报约束下不劣"；若 FAIL，不得改述为"差异不显著" |
| **中**（允许可解释的少量额外误报） | 判定取决于真实差异大小与 bootstrap 上界宽度；可能 PASS、FAIL，也可能因低 FPR 不可识别/有效重采样不足而 `NOT_IDENTIFIABLE` | 在误报成本与检测收益之间做显式权衡；是本类研究最常见的决策区间（描述性，不是推荐） | 必须同时报告四项指标与 realised FPR/burden；不得只报告有利的一项 |
| **大**（非劣性约束趋于宽松） | 几乎任何小幅 FPR 增加都可能 PASS；该约束对 H2 总体判定接近失效 | FPR 不再是有效约束，H2 总体实质上只由 AP 决定 | 必须在论文中声明"所设误报约束未构成实际限制"，否则属于夸大结论 |

**重要限制：** 界值不得由本文件、任何历史 Test FPR 或本轮任何运行结果推导；不得先看结果再选量级。
若负责人无法给出应用容忍度，则维持 `margin = null`，状态保持
`BLOCKED_PENDING_OWNER_DECISION`，不得默认通过。

---

## 4. 负责人决策区块（**留空，仅项目负责人可填写**）

> 以下表格**只能由项目负责人填写**。在本轮正式 Test 结果被查看之前完成并冻结；
> AI/DeepSeek 不得代填任何界值。

| 项目 | 内容（待负责人填写） |
|---|---|
| 决策日期（UTC 与本地时间） |  |
| 决策人（姓名 / 角色） |  |
| 决策依据（应用容忍度来源、误报成本定义、历史正常校准证据等，需书面说明编号/日期） |  |
| `margin_abs`（绝对 FPR 容忍度，单位 FPR） |  |
| `margin_rel`（相对比值容忍度，无量纲） |  |
| `margin_burden`（每万正常步额外误报容忍度；**必须 = 10000 × margin_abs**） |  |
| `margin_block_max`（最大时间块 FPR 差容忍度，单位 FPR） |  |
| 确认四个指标均为必填、联合判定与状态优先级不变 |  |
| 确认界值在本轮 Test 结果查看前冻结、此后不再修改 |  |
| 签名 / 确认（书面或可审计电子确认记录） |  |

填写完成后，`margin` 才会从 `null` 变为上述四个数值的映射；在此之前协议与代码必须保持
`margin = null`。本决策区块**不包含** G89 训练切分处理决定（批准 90/10 并重训，或批准
append-only 协议修订）；那是一项**独立**的负责人决定。

---

## 5. 状态行（重申，本文件不改变任何状态）

```text
OWNER_DECISION = PENDING
G18 = BLOCKED_PENDING_OWNER_DECISION
margin = null
experiment_authorisation = NOT_GRANTED
seal_status = DEFERRED_PENDING_REVIEW
```

即使负责人完成 §4 的界值冻结，在 G89 切分冲突处理完毕、且存在**单独的正式 Test 授权**之前，
`experiment_authorisation` 仍为 `NOT_GRANTED`，Test 仍不得访问。冻结界值 ≠ 授权实验。

---

## 6. 定义核对记录（只报告，不修改任何文件）

### 6.1 核对对象

* `configs/protocol/paper1_prereg_v1.yaml`：`evaluation.fpr_non_inferiority`（`status`、`margin`、
  `freeze_policy`、`statistical_test`、`status_priority`、`candidate_schemes`、`decision_matrix`、
  `cannot_use_nonsignificance`）与 `evaluation.identifiability`；
* `docs/PREREG_07_FPR_DECISION_MATERIAL.md`（PREREG-07 W5 早期决策材料）；
* `docs/FPR_NONINFERIORITY_DESIGN.md`（R4 设计文档，含 §10 v1.3 更新）；
* `src/evaluation/noninferiority.py`（指标、bootstrap、margin 校验、决策分类）；
* 测试：`tests/test_noninferiority_bootstrap.py`、`tests/test_noninferiority_capacity.py`（仅确认存在，
  未运行、未修改）。

### 6.2 已核对一致

四个指标定义与单位；`n_bootstrap_reps=5000`；`block_count=10`；`alpha_one_sided=0.05`；
`minimum_valid_reps=200`；`margin = null → BLOCKED_PENDING_OWNER_DECISION`；`margin_burden ==
10000 × margin_abs`；联合判定"四项 U95 全部 ≤ margin 才 PASS"；`block_max` 每次重采样重算；
配对使用同一组块索引；禁止项（点估计、非显著、非配对、结果反推界值、只选一项）；
`identifiability.rule = target_fpr × calibration_ESS >= 10`。另外对分块边界公式做了数值核对：
`src/evaluation/noninferiority.py::_block_edges` 用 `np.linspace(0, n, 11).astype(int)`，在
本项目各数据集 Test 规模及 `n = 2..300000` 范围内与协议的"等宽连续块"规则（floor 边界）一致。

### 6.3 发现的差异（**报告，不修复；本文件不改代码/协议**）

1. **协议声明的实现路径不存在。** 协议 `data.split_definition.source` 写"enforced by
   `src/datasets/loader.py` SPLITS"，但该模块/目录不存在；实际切分实现在 `src/data/splits.py`
   （`build_splits` 默认 `fit_frac=0.6, val_frac=0.2`）与 `src/data/dataset.py`
   （`prepare_dataset` 默认 0.6/0.2）。这是 G89 冲突的来源之一。
2. **设计文档 §3 与 v1.3 协议不一致。** `docs/FPR_NONINFERIORITY_DESIGN.md` §3 仍写"主判定方案由
   项目负责人在冻结界值时指定"，而协议 v1.3 `required_metrics_rule` 要求四个指标**全部配置且全部
   通过**；该文档 §10 的 v1.3 更新段才给出"U95 ≤ margin"规则，§3 未同步。
3. **决策材料混淆了两个不同的 block 参数。** `docs/PREREG_07_FPR_DECISION_MATERIAL.md` §1 写
   FPR 非劣性 bootstrap"块长 MSL/SMAP/PSM=10、SWaT=32、WADI=28"，这是
   `research.statistics.block_lengths_steps`（用于 AP 的配对 block bootstrap，按 ACF 选择）；
   而 FPR 非劣性用的是协议 `block_count=10` 的**等宽 10 块**（`_block_edges` 均分），二者不是
   同一参数。代码不读取 `block_lengths_steps`。
4. **状态优先级表未覆盖 `INVALID_CONFIGURATION`。** 协议 `status_priority` 只列
   `BLOCKED_PENDING_OWNER_DECISION, NOT_IDENTIFIABLE, FAIL, PASS`；代码在 margin 为空/不完整/
   含未知或非有限/负值/单位不一致时返回 `INVALID_CONFIGURATION`（且先于 bootstrap）。该状态在
   优先级表中缺位（不影响"绝不 PASS"的语义）。
5. **FPR 非劣性 bootstrap 的随机种子未在协议中冻结。** 代码 `DEFAULT_SEED = 2026` 硬编码并由
   `evaluate_non_inferiority_from_protocol` 使用；协议只冻结了 H1 的 seed=2027 与事件 bootstrap
   的 seed=2026，未冻结本检验的种子。
6. **正式入口不传可识别性标志。** `evaluate_non_inferiority_from_protocol` 未向
   `evaluate_non_inferiority` 传 `identifiability_ok`（默认 True），即正式入口不会自动应用
   `target_fpr × calibration_ESS >= 10` 的 `NOT_IDENTIFIABLE` 门；需调用方另行传入。
7. **ε 平滑常数只存在于代码。** `EPS = 1e-9` 仅在 `src/evaluation/noninferiority.py`，协议与
   决策材料只写"ε 平滑"未记录数值。

以上 7 项均**仅记录**。在负责人冻结界值前，任何代码/协议修改都不得进行（本审计为只读审计）。

### 6.4 与 FPR 证据资格相关的审计事实

由于 G89 = FAIL，**现有五个 PREREG-07 训练运行是在 60/20/20 下产生的**（如
`results/prereg07/training_summary.json` 记录 SWaT fit/val/calib = 284040/94680/94680、MSL =
34990/11663/11664、PSM = 79489/26496/26496、SMAP = 81110/27037/27036、WADI =
470743/156914/156914；`results/prereg07/data_recovery.json` 亦记录 `split_definition:
fit_frac=0.6, val_frac=0.2`）。因此现有运行不能为 FPR 非劣性提供任何正式证据，也**不得**
被用来选择或校准本文件的 margin。负责人还必须先对 G89 作出处理决定（批准 90/10 并重训，或
批准 append-only 协议修订），FPR 检验才有合法的数据基础。

---

## 7. 本文件不能做什么

* **不能**由 AI/DeepSeek 填入任何 margin 数值（包括"示例"数值）；
* **不能**把 G18 改写为 PASS，或删除/合并任一指标；
* **不能**用任何历史 Test FPR 或本轮运行结果反推界值；
* **不能**替代项目负责人决定，**不是**冻结协议的一部分；
* **不能**作为 Test 授权文件；本文件不开启 Test、不授权任何实验。

**结论：** 四个指标、单位、单侧 U95 联合判定、统计方法、状态优先级与单位一致性规则均已明确，
且已与协议/设计文档/代码逐项核对（差异见 §6.3，仅报告）。当前唯一未定的是负责人依据应用
容忍度给出的四个界值数值；在负责人填写 §4 并冻结之前，`margin = null`、
`OWNER_DECISION = PENDING`、`G18 = BLOCKED_PENDING_OWNER_DECISION`。
