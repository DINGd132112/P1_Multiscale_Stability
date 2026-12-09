# 效应量与配对单位审计（EFFECT SIZE AND PAIRED UNIT AUDIT）

**编号：** W4 交付物 · `docs/EFFECT_SIZE_AND_PAIRED_UNIT_AUDIT.md`
**阶段：** P1-NRS-PREREG-04（协议 v1.3.0）
**状态：** 完成；Cliff's δ 在 H2 数据集层判为 **NOT_ESTIMABLE**
**日期：** 2026-12-09

---

## 1. 问题

PREREG-03 的 YAML 把 `cliff_delta_unit` 写成 "per-dataset paired metric differences"，并在
`effect_size` 中写 "Cliffs delta over seed-level paired differences"。这会导致三个错误：

1. 每个数据集只有一个确定性配对差 $\Delta AP_d$，对其计算 Cliff's δ 只能得到 −1/0/+1，
   无法区分效应大小；
2. 把 Bootstrap 重采样次数当作样本量计算 Cliff's δ，是把相关重采样当成独立观测；
3. 把 D/E 的五个随机 Seed 当成五个独立数据集，是伪重复。

---

## 2. 原始统计定义与本文的处理

Cliff's δ 的定义要求**两组独立观测**：$\delta = P(X>Y)-P(X<Y)$。其抽样分布需要两组样本量，
不是单个配对差。H2 中：

* 每个数据集只有一个确定性 ΔAP（A2/B2 等均为闭式方法，单 seed）；
* 时间块 Bootstrap 产生的是**相关**重采样，不是独立样本；
* D/E 的五个 seed 只衡量对照生成稳定性，不是独立实验重复。

因此**数据集层的 Cliff's δ 判为 `NOT_ESTIMABLE`**，不得强行计算一个 ±1 的数值并解释为强效应。
（H1 的置换零分布效应量是另一回事：它是"观测统计量 vs 5000 个置换统计量"的描述性比较，
不是配对样本 Cliff's δ，报告中单独标注。）

---

## 3. 冻结的效应量报告方案

| 层级 | 指标 | 用途 |
|---|---|---|
| 数据集 | 配对 ΔAP + 配对时间块 Bootstrap 95% CI（未调整） | 主要效应证据 |
| 数据集 | 每个 D/E seed 的单独 AP、AP 差值 | 随机对照稳定性（不是样本） |
| 跨数据集 | W/T/L（5 个数据集的 ΔAP 符号，容差 1e-12 预先冻结） | 方向一致性 |
| 跨数据集 | ΔAP 中位数、最小值、最大值、正值比例 | 效应范围与一致性 |
| 推断 | Holm 校正后的族内 p 值 | 多重比较 |
| ~~Cliff's δ~~ | **NOT_ESTIMABLE** | 不使用 |

**禁止：**

* 用 bootstrap 重采样计算 Cliff's δ；
* 用五个 seed 计算 Cliff's δ；
* 把单配对差产生的 ±1 解释为"强效应"；
* 报告 Cliff's δ 却不说明其统计单位。

---

## 4. 代码与协议

* YAML `research.seed_and_statistical_unit.effect_size_policy`：
  `cliffs_delta: NOT_ESTIMABLE`，`primary_effect`、`cross_dataset`、`tie_tolerance: 1e-12`；
* `src/evaluation/statistics.py::paired_effect_summary`：
  返回 `cliffs_delta=None`、`cliffs_delta_status=NOT_ESTIMABLE`、W/T/L、median/min/max、
  direction consistency；
* `tests/test_effect_size_statistics.py`：单数据集 NOT_ESTIMABLE、五数据集 W/T/L 与方向一致性、
  禁止 bootstrap 样本参数、独立样本 Cliff's δ 仍可用；
* YAML `research.statistics.effect_size_fields` 与 `effect_size` 同步更新。

---

## 5. 论文报告方式

论文中效应大小按以下顺序报告（示例）：

1. 每个数据集：`ΔAP = +0.032 (95% CI [0.011, 0.052], unadjusted)`；
2. 五个数据集：`W/T/L = 4/1/0`，`median ΔAP = 0.021`，`range [0.008, 0.045]`；
3. 每个 H2 族：Holm 校正后的支持数据集数量；
4. 明确声明：Cliff's δ 不适用（每个数据集只有一个确定性配对差；bootstrap 重采样与 seed
   都不是独立样本）；
5. 若未来引入多 seed 神经模型，必须重新预注册其效应量单位，不得沿用本规则自动扩展。

---

## 6. 未解决限制

1. 数据集层只有一个配对差，无法在单个数据集内估计效应量分布；
2. 跨数据集 W/T/L 的统计推断依赖数据集数量（5 个），只能做描述性方向一致性，不能当作大样本；
3. 若未来协议改为多次独立运行，可重新评估 Cliff's δ 的可用性，但必须另行预注册。
