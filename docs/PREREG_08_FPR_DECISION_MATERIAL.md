# PREREG-08 FPR 决策材料（W5.6 / W6.1）

**任务：** P1-NRS-PREREG-08 · FPR 非劣性负责人决策材料（更新版）
**状态：** `G18 = BLOCKED_PENDING_OWNER_DECISION`，`margin = null`，`OWNER_DECISION = PENDING`
**日期：** 2026-12-10
**性质：** 决策材料。**不填写任何界值；不改变 G18；不授权 Test。**
**依据：** 协议 v1.3.0 `evaluation.fpr_non_inferiority`、[`PREREG_07_FPR_OWNER_DECISION.md`](PREREG_07_FPR_OWNER_DECISION.md)、
[`PREREG_08_MULTISCALE_FPR_DESIGN.md`](PREREG_08_MULTISCALE_FPR_DESIGN.md)、
[`results/prereg08/multiscale_fpr_summary.json`](../results/prereg08/multiscale_fpr_summary.json)

---

## 1. 四项强制指标（不变）

| 键 | 指标 | 单位 | 单侧 U95 判定 |
|---|---|---|---|
| `abs` | FPR_method − FPR_reference | FPR 比例 | `U_abs ≤ margin_abs` |
| `rel` | (FPR_method+ε)/(FPR_reference+ε) | 比值 | `U_rel ≤ margin_rel` |
| `burden` | 10000 × (FPR_method − FPR_reference) | 误报数 / 万正常步 | `U_burden ≤ margin_burden` |
| `block_max` | max 块 FPR 差（每 bootstrap 重采样内重算） | FPR 比例 | `U_bmax ≤ margin_block_max` |

* 四项**联合判定**：全部通过才 PASS；任一项越界即 FAIL；
* `margin_burden == 10000 × margin_abs`（同一统计量，两种单位，不是独立证据）；
* 非显著差异 ≠ 非劣性；
* 状态优先级：`BLOCKED_PENDING_OWNER_DECISION` > `NOT_IDENTIFIABLE` > `FAIL` > `PASS`。

## 2. 统计方法（不变）

单侧配对非重叠块 bootstrap：5000 次、10 个时间块、标签/方法/参照使用同一块索引、
最小有效次数 200、单侧 95% 上界、块最大 FPR 每次重采样内重算。

## 3. 多尺度研究新增的决策信息（正常数据，非 Test）

| 数据集 | 采样 | 选定评价尺度 | 点 FPR（Arm A） | 单侧 U95 | 该尺度事件数 | block max FPR |
|---|---:|---|---:|---:|---:|---:|
| SWaT | 1 s | 15 min | 0.0021 | 0.0027 | 7 | 0.094 |
| PSM | 60 s | 60 min | 0.0242 | 0.0275 | 9 | 0.833 |
| MSL | 60 s | 60 min | 0.0213 | 0.0262 | 5 | 0.417 |
| SMAP | 无 | **NOT_IDENTIFIABLE** | 0.0078 | 0.0098 | — | — |
| WADI | 1 s | 15 min | 0.0025 | 0.0030 | 3 | 0.136 |

**对决策的含义：**

1. 同样的点级 FPR 在不同数据集上对应 10–100 倍不同的事件率 → 单一 FPR margin 可能不足以表达
   运维代价，负责人可考虑 `burden` 与 `block_max` 的单位/时间尺度含义；
2. 当前协议的 `block_max` 使用“10 个等宽块”，**与物理时间无关**；若要按时间尺度条件化判定，
   必须另行修订预注册（版本升级 + 新 hash + 审核），不能用本轮研究结果直接修改判定；
3. SMAP 无文档采样间隔 → 任何“每小时误报”表述都不成立，只能报告样本级指标；
4. `rel` 在低 FPR 下对 ε 敏感（协议未冻结 ε，代码 `1e-9`），负责人需注意其可解释性。

## 4. 业务误报预算的负责人输入（必须由负责人给出）

负责人需基于**应用容忍度**（与任何 Test/训练结果无关）确定：

1. 可接受的 `margin_abs`（点级 FPR 绝对增量）；
2. 由单位一致性自动得到的 `margin_burden = 10000 × margin_abs`；
3. 可接受的 `margin_rel`（相对比值上限；对 ε 敏感）；
4. 可接受的 `margin_block_max`（最坏时间块 FPR 增量）；
5. 是否要求按物理时间尺度报告/判定（若要求，需先修订预注册，不能由执行方决定）。

**禁止：** 用本轮的 Calibration 诊断、任何历史/未来的 Test FPR、“哪个界值容易通过”、
或数据集吸引力反推 margin。

## 5. 本轮记录状态（执行方填写，不得更改）

| 项 | 值 |
|---|---|
| `G18` | `BLOCKED_PENDING_OWNER_DECISION` |
| `margin` | `null` |
| 四项指标是否齐备 | 是（协议已冻结） |
| 统计方法是否冻结 | 是（5000/10/0.05/200） |
| 多尺度研究是否改变 G18 | **否** |
| Test 是否访问 | **否** |
| 是否填写任何 margin | **否** |

**决定权在负责人；在执行方，本文件只能整理材料，不能给出数值。**
