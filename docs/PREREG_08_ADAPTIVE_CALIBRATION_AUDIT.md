# PREREG-08 自适应校准审计（W5.4）

**任务：** P1-NRS-PREREG-08 · W5.4
**性质：** 探索性协议研究；只使用正常 Calibration 分数；**未读取 Test**；不修改模型/协议/阈值规则。
**日期：** 2026-12-10
**实现：** [`src/evaluation/multiscale_fpr.py`](../src/evaluation/multiscale_fpr.py) 的
`fixed_threshold` / `causal_rolling_threshold` / `rolling_alarm_flags` / `regime_aware_status`
**证据：** [`results/prereg08/multiscale_fpr_summary.json`](../results/prereg08/multiscale_fpr_summary.json)
的 `arms` 字段

---

## 1. 三个研究臂

| 臂 | 规则 | 是否使用未来 | 是否吸收异常 | 当前状态 |
|---|---|---|---|---|
| A 固定阈值 | Calibration 前一半定阈值，后一半正常段评价，此后不更新 | 否 | 不适用 | 已实现 |
| B 滚动正常校准 | `threshold(t)` = 仅 `scores[t-window:t]`（严格过去）的分位数；冷启动用前窗口冻结回退 | **否** | **否**（仅用已确认正常的分数；不把报警后数据回灌） | 已实现并审计 |
| C 工况感知校准 | 需要可靠工况标签建立条件校准 | — | — | **NOT_IDENTIFIABLE**（冻结数据无工况标签） |

## 2. 在线因果性审计（Arm B）

`causal_rolling_threshold(scores, alpha, window, min_history, fallback)` 的实现：

```
for t in range(n):
    history = scores[max(0, t-window) : t]      # 严格 t 之前
    threshold[t] = quantile(history, 1-alpha) if len(history) >= min_history else fallback
```

* 第 `t` 个阈值**不包含** `scores[t]`，也**不包含**任何 `t' > t` 的分数；
* 冷启动阶段（前 `window` 步）使用由**前一个窗口**估计的冻结回退阈值，并在评价时排除该段；
* 报警判定 `flag[t] = scores[t] > threshold[t]`；
* 无“报警后立即把该数据吸收为正常”的路径：更新只使用正常历史，且本研究中滚动窗口只读
  已冻结的正常分数序列；
* 研究脚本明确记录 `cold_start_steps_excluded` 与 `causality` 文本。

单元测试（`tests/test_prereg08_online_calibration.py`）覆盖：
① 修改未来分数不影响过去阈值；② 修改 `scores[t]` 不改变 `threshold[t]`；
③ 冷启动回退行为；④ 全序列阈值只依赖前缀。

## 3. 观测结果（正常数据，描述性）

| 数据集 | Arm A 点 FPR | Arm B 点 FPR | Arm A 事件数 | Arm B 事件数 | Arm B 窗口（步） |
|---|---:|---:|---:|---:|---:|
| SWaT | 0.0021 | 0.0097 | 3 | 19 | 9,468 |
| PSM | 0.0242 | 0.0129 | 5 | 6 | 2,649 |
| MSL | 0.0213 | 0.0583 | 3 | 11 | 1,166 |
| SMAP | 0.0078 | 0.0117 | 2 | 3 | 2,703 |
| WADI | 0.0025 | 0.0289 | 5 | 55 | 15,691 |

* Arm B 在 SWaT/WADI/MSL 上事件数明显高于 Arm A：滚动窗口更短，分位阈值波动更大，
  在正常数据上产生更多独立事件——**滚动校准不是免费的**，需要以告警预算约束；
* PSM 方向相反（Arm B 略低），说明该效应是数据依赖的，不能宣称滚动校准普遍更优；
* 两个臂都在正常 Calibration 段评价，不涉及任何异常或 Test 数据。

## 4. 工况感知臂（Arm C）

* 五数据集冻结数组中**没有**经审计的工况标签，也没有可靠的工况识别器；
* 按任务书要求：“如果当前项目没有可靠的工况标签，则不得假定存在真实工况分类”；
* 因此 Arm C 记录为 `NOT_IDENTIFIABLE`，**不得**用聚类/阈值自造的“工况”冒充；
* 若未来要研究工况感知校准，必须先新增可审计的工况定义与标签来源，并修订预注册。

## 5. 回退与冻结机制

* 冷启动回退阈值必须来自已确认正常的窗口，并记录于研究输出；
* 任何在线更新必须可回退：本研究只保存阈值序列与事件序列，原始分数只读；
* 未实现在线更新到正式运行：正式训练/评分仍使用冻结的 P-CAL Calibration 阈值，
  本工作包不改变正式阈值规则。

## 6. 结论

1. 固定阈值与滚动校准在正常数据上给出不同的事件率；**固定 FPR 不能代表事件负担**；
2. 滚动校准的在线因果性可通过实现审计与单元测试保证，没有任何未来信息泄漏；
3. 工况感知校准在当前数据下不可识别，必须如实标注，不得虚构；
4. 本审计不改变 G18、不改变正式阈值、不产生 Test 结论。
