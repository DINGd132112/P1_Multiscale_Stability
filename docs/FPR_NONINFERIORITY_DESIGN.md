# FPR 非劣性设计（FPR NON-INFERIORITY DESIGN）

**编号：** R4 交付物 · `docs/FPR_NONINFERIORITY_DESIGN.md`
**阶段：** P1-NRS-PREREG-05 Acceptance Patch（协议 v1.3.0）
**状态：** 框架完成；**非劣界 BLOCKED_PENDING_OWNER_DECISION**（不得由 DeepSeek 自行设定）
**日期：** 2026-12-09

---

## 1. 原始问题

AP 是主指标，但 AP 提升可能伴随实际 FPR 大幅上升（示例：A2 AP 0.70/FPR 1%，B2 AP 0.78/FPR 20%）。
若只看 AP，会把"排序能力提升"误写成"检测能力提升"。因此必须引入 FPR 非劣性作为 H2 的额外决策
约束，同时保持 AP 为主指标、保持 H2 四个必要条件不变。

---

## 2. 三种判断的区分（不得混为一谈）

| 判断 | 含义 | 证据 |
|---|---|---|
| 排序性能提升 | 同一评分下 AP/AUROC 提高 | 配对时间块 bootstrap + Holm |
| FPR 非劣性 | 在预先冻结的误报容忍界内，方法不比参照更差 | 明确的非劣性检验（界值+CI），不是"差异不显著" |
| 实际应用价值 | 在给定误报成本下值得部署 | 前两者 + 成本/收益定义（项目负责人） |

**AP 统计显著 ≠ FPR 可接受 ≠ 可部署。**

---

## 3. 候选非劣界方案

### 方案 A：绝对 FPR 非劣界（absolute delta）

`ΔFPR = FPR_method − FPR_reference ≤ margin_abs`。
优点：直接、与 FPR 单位一致；缺点：不反映基线 FPR 的相对严重性。

### 方案 B：相对误报负担（relative ratio）

`(FPR_method + ε)/(FPR_reference + ε) ≤ margin_rel`。
优点：体现"翻倍"等相对概念；缺点：**低基线 FPR 时极不稳定**（如 0.0001→0.0006 比值为 6，
但绝对增加仅 0.0005）。

### 方案 C：每万正常步额外误报（burden）

`(FPR_method − FPR_reference) × 10,000 ≤ margin_burden`。
优点：运维可解释（每万步多几次误报）；缺点：仍需绝对界值。

### 方案 D：时间块最大 FPR（block max）

`max_block_FPR_method − max_block_FPR_reference ≤ margin_block`。
优点：捕捉误报集中；缺点：块最大值的抽样波动大，需要与均值联合解读。

**结论：** 四种方案各有盲点，必须**同时报告**；主判定方案由项目负责人在冻结界值时指定。
不得只选一种"更容易通过"的方案。

---

## 4. 界值确定原则（必须执行）

允许依据：

* 研究目标与预期应用场景；
* 现有应用/运维容忍度（例如每班次可接受误报数）；
* 已存在的历史正常校准证据（W1.7/W1.7-R 的 FPR 诊断，不作为本轮 Test 结果）；
* 事先定义的误报成本。

禁止依据：

* 本轮 Test FPR；
* B2 与 A2 的实际性能差；
* 哪个界值更容易通过；
* 哪个数据集结果更漂亮；
* 事后修改界值。

**当前状态：** 项目负责人尚未提供应用容忍度，因此 `margin = null`，
`evaluation.fpr_non_inferiority.status = BLOCKED_PENDING_OWNER_DECISION`。
DeepSeek 不得编造百分比以获得 PASS；G18 记为 `BLOCKED_PENDING_OWNER_DECISION`。

---

## 5. 低 FPR 可识别性问题

* 规则：`target_fpr × calibration_ESS ≥ 10`；
* 若不可识别：该工作点 `NOT_IDENTIFIABLE`，不参与非劣性判定，也不得默认通过；
* 理由：低 FPR 下 FPR 估计的标准误极大，绝对/相对界值都可能被噪声主导；
* 必须同时报告：realised FPR、每万步误报、时间块 FPR 分布、ESS、有效尾部点、阈值 CI。

---

## 6. 校准迁移的影响

历史证据表明 PSM/SWaT/WADI 存在校准迁移，realised FPR 可显著高于目标。
因此非劣性比较必须在**同一阈值规则（P-CAL）与同一校准区间**下进行，
且必须报告 threshold gap/SE 与 q99 ratio；不得通过改变阈值规则改善 FPR 后比较。

---

## 7. 联合决策矩阵（冻结）

| 结果 | 判定 | 允许的表述 | 禁止的表述 |
|---|---|---|---|
| A. AP 提升 + FPR 非劣 | A | "在冻结误报约束下检测增益" | 不得声称因果 |
| B. AP 提升 + FPR 不非劣 | B | "排序性能提升，但存在误报代价" | "实际检测能力提升" |
| C. AP 未提升 + FPR 改善 | C | "误报控制改善" | "关系结构增量有效" |
| D. 两者均无改善 | D | "对应 H2 条件不支持" | — |
| E. 非劣性不可识别 | E | `NOT_IDENTIFIABLE` | 不得视为 PASS |

**禁止用"FPR 差异不显著"证明非劣性**：非劣性需要预先设定的界值与单侧/区间判定逻辑。

---

## 8. 与 H2 的关系

* H2-A/D/E/CAP 四个必要条件保持；
* H2 总体新增：FPR 非劣性 PASS（否则 H2 总体 = `BLOCKED_PENDING_OWNER_DECISION` 或
  仅保留"排序性能证据"）；
* 如果 AP 通过而 FPR 不通过：H2 的排序证据可保留，但不得升级为"满足误报约束的检测增益"；
* 如果 FPR 非劣性不可识别：不得默认通过。

---

## 9. 代码与测试

* 实现：`src/evaluation/noninferiority.py`（delta/ratio/burden/block-max、决策分类器）；
* 协议：`evaluation.fpr_non_inferiority`（status、margin=null、freeze_policy、candidate_schemes、
  decision_matrix、cannot_use_nonsignificance）；
* 测试：`tests/test_noninferiority_capacity.py`（无界值→BLOCKED、不可识别、绝对/相对/块最大、
  决策矩阵）；
* 正式实验前，项目负责人必须提供并冻结界值；在此之前不得进行任何 H2 判定。

## 10. v1.3 更新（PREREG-04）

* 非劣性判定改为**单侧配对时间块 Bootstrap 置信上界**：只在正常测试点计算 FPR，方法组与参照组
  的报警在相同时间索引上配对；每次重采样重新计算两组 FPR 与四种指标；
* 单侧 95% 上界（alpha=0.05）：`U_{0.95}(metric) <= margin` 才判 PASS；
* `block_max` 在每次重采样内重新计算（非线性统计量）；
* `margin = null` 保持 `BLOCKED_PENDING_OWNER_DECISION`；点估计低于界值不等于 PASS，
  非显著差异不能证明非劣性，未配对 bootstrap 禁用；
* 实现：`src/evaluation/noninferiority.py`；测试：`tests/test_noninferiority_bootstrap.py`。
