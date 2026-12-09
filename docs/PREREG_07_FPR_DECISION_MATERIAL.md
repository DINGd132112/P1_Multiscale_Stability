# PREREG-07 FPR 非劣界决策材料（FPR DECISION MATERIAL）

**阶段：** P1-NRS-PREREG-07 · W5
**状态：** `G18 = BLOCKED_PENDING_OWNER_DECISION`；`margin = null`
**性质：** 仅供负责人决策的材料；**不是**冻结协议的一部分

---

## 1. 判定规则（已冻结，不能修改）

FPR 非劣性通过四个指标全部满足才判 PASS：

1. **absolute**：`ΔFPR = FPR_method − FPR_reference`；
2. **relative**：`(FPR_method + ε) / (FPR_reference + ε)`；
3. **burden**：`10000 × ΔFPR`（每万正常步额外误报）；
4. **block_max**：`max_block_FPR_method − max_block_FPR_reference`（每个 Bootstrap 重采样内重算）。

统计检验：配对非重叠时间块 Bootstrap（5000 目标次数，块长 MSL/SMAP/PSM=10、SWaT=32、WADI=28），
单侧 95% 置信上界 `U_{0.95}(metric)`。**PASS 当且仅当四个指标的 U 全部 ≤ 各自的 margin。**

注：absolute 与 burden 是同一统计量的不同单位，必须满足 `margin_burden = 10000 × margin_abs`，
否则返回 `INVALID_CONFIGURATION`。

## 2. 四种指标的含义

| 指标 | 含义 | 单位 | 方向 |
|---|---|---|---|
| absolute | 新方法比参照方法高出的 FPR 绝对值 | FPR（0–1） | 越小越好 |
| relative | 新方法 FPR 相对参照的倍数（ε 平滑） | 比值 | 越小越好 |
| burden | 每 10,000 个正常点额外增加的误报数 | 个/万步 | 越小越好 |
| block_max | 最坏时间块上的额外误报 | FPR | 越小越好 |

## 3. 不同界值的数学后果（示意，不是协议值）

设未来 Test 的 Bootstrap 上界为 `U_abs, U_rel, U_burden, U_block`（当前**未知**，不能预先计算）。
给定负责人选择的不同界值，判定如下：

| 场景 | 条件 | 结果 |
|---|---|---|
| A | `U_abs ≤ m_abs` 且 `U_rel ≤ m_rel` 且 `U_burden ≤ m_burden` 且 `U_block ≤ m_block` | PASS |
| B | 任一项 `U > m` | FAIL（哪怕点估计或另外三项通过） |
| C | margin 缺失/空/含未知指标/含 NaN/含单位不一致 | `INVALID_CONFIGURATION`（非 PASS） |
| D | 低 FPR 不可识别或有效 Bootstrap 次数不足 | `NOT_IDENTIFIABLE`（非 PASS） |
| E | margin=null（当前状态） | `BLOCKED_PENDING_OWNER_DECISION` |

**重要：** 非显著差异不能证明非劣性；点估计低于界值也不算 PASS；不能只选择最容易通过的一项。
界值必须在查看本轮 Test 结果之前冻结，不得根据结果反推。

## 4. 决策所需信息（请负责人提供）

1. 应用的**可接受误报容忍度**（例如：每万正常步最多允许额外 X 个误报）；
2. 该容忍度对应的 **absolute FPR 差值** `m_abs`；
3. 是否同时配置 relative 与 block_max 界值（若配置，给出数值）；
4. 是否确认 `m_burden = 10000 × m_abs`（协议要求必须一致）。

## 5. 当前不能做什么

* 不得由 DeepSeek 填入 5%、10%、20% 或任何数值；
* 不得用历史 Test FPR 或本轮任何结果推导界值；
* 不得将 G18 改写为 PASS；
* 不得删除任一指标；
* 不得在未冻结界值前声称"满足误报预算"。

**结论：** 四个指标的定义、单位、联合判定与状态优先级均已明确；唯一未定的是负责人提供的
应用容忍度数值。负责人给出界值后，`margin` 才能从 `null` 改为四个数值，并在正式 Test 前冻结。
