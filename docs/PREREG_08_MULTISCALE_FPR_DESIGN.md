# PREREG-08 多尺度误报预算设计（W5，探索性协议研究）

**任务：** P1-NRS-PREREG-08 · W5
**性质：** 探索性协议研究；只使用 PREREG-08 90/10 运行的 **Calibration 正常分数**；
**未读取任何 Test 数组或 Test 标签**；**不修改 G18、不填写 margin、不改变 H2–H4 判定规则**。
**日期：** 2026-12-10
**机器可读：** [`results/prereg08/multiscale_fpr_summary.json`](../results/prereg08/multiscale_fpr_summary.json)、
[`multiscale_fpr_summary.csv`](../results/prereg08/multiscale_fpr_summary.csv)、
[`timescale_identifiability.json`](../results/prereg08/timescale_identifiability.json)
**实现：** [`src/evaluation/multiscale_fpr.py`](../src/evaluation/multiscale_fpr.py)、
[`scripts/prereg08_multiscale_fpr_study.py`](../scripts/prereg08_multiscale_fpr_study.py)

---

## 1. 研究问题

固定 FPR 是否足以描述实际运维的误报负担？在不同工业时间序列、不同采样周期下，
能否用正常历史数据建立**可识别**的告警评价时间尺度与误报预算评价机制？

必须区分：

* **FPR** = FP / (FP + TN)：采样点层面的误报比例；
* **FAR(Δ)** = 时间尺度 Δ 上的独立误报告警**事件**数 / 单位时间：
  连续报警点按冻结的合并规则（`merge_gap = 5` 步）合并为一个事件，**不得把连续点计为多次报警**。

两者不可互相替代：同样的点级 FPR 在 1 s 与 60 s 采样下对应完全不同的运维负担。

## 2. 数据与时间尺度

* 数据：五个数据集 PREREG-08 90/10 运行的 Calibration 分数（纯正常段；B2 组，窗口 128）。
* 采样间隔：来自 `src/data/specs.py` 的 `documented_sampling_seconds`——
  SWaT 1 s、PSM 60 s、MSL 60 s、**SMAP 无文档采样间隔**、WADI 1 s。
* 规范数组**不含时间戳**（`timestamps_present=False`），因此时间尺度换算只能使用文档采样间隔；
  没有采样间隔的数据集不得把“固定采样点数”当作固定时间。
* 14 个候选尺度 T1–T14：1 min、15 min、30 min、60 min、4 h、12 h、24 h、48 h、72 h、1 周、
  2 周、1 个月、3 个月、6 个月（秒数见 `TIMESCALES_SECONDS`）。

### 2.1 可识别性结果

| 数据集 | 采样 | Calib 步数 | 正常时长 | 可识别尺度 | 选定尺度（研究规则） |
|---|---:|---:|---:|---|---|
| SWaT | 1 s | 47,340 | 13.2 h | 4/14 | **T2 15 min** |
| PSM | 60 s | 13,248 | 9.2 天 | 8/14 | **T4 60 min** |
| MSL | 60 s | 5,832 | 4.1 天 | 7/14 | **T4 60 min** |
| SMAP | **无** | 13,518 | 不可换算 | **0/14** | **NOT_IDENTIFIABLE** |
| WADI | 1 s | 78,457 | 21.8 h | 5/14 | **T2 15 min** |

* 可识别性条件：该尺度至少有 4 个独立块，且尺度不短于一个采样间隔；否则 `NOT_IDENTIFIABLE`，
  记录可用时长与原因，**不外推到更长尺度、不补造样本**。
* SMAP 的所有物理尺度均为 `NOT_IDENTIFIABLE`（采样间隔无文档证据）；SMAP 的样本级指标仍可报告，
  但不能表述为“每小时/每天误报”。

## 3. 多尺度指标（每个数据集 × 每个可识别尺度）

实现于 `src/evaluation/multiscale_fpr.py`，研究脚本对每个数据集、每个尺度计算：

1. point-level FPR；2. block-level FPR（每块 FPR 的均值/最大值）；3. 每小时 FAR；
4. 每日 FAR；5. 每周 FAR；6. 独立误报事件数（按尺度块聚合后再合并，尺度相关）；
7. 告警持续时间（事件长度分布）；8. 告警聚集程度（事件覆盖的报警点比例）；
9. Effective Sample Size（二值序列 lag-1 自相关修正）；10. Effective Tail Points
（目标 FPR 下期望/实际尾部点数，`expected >= 10` 才算可识别）；11. 阈值 block-bootstrap CI；
12. FPR 单侧 95% 上界（Clopper–Pearson）；13. Threshold drift（10 块分位阈值范围/斜率）；
14. Block maximum FPR。

### 3.1 关键观察（正常数据，描述性）

| 数据集 | Arm A 点 FPR | 单侧 U95 | 事件数 | 选定尺度 | 该尺度事件数 | 该尺度 block max FPR |
|---|---:|---:|---:|---|---:|---:|
| SWaT | 0.0021 | 0.0027 | 3 | 15 min | 7 | 0.094 |
| PSM | 0.0242 | 0.0275 | 5 | 60 min | 9 | 0.833 |
| MSL | 0.0213 | 0.0262 | 3 | 60 min | 5 | 0.417 |
| SMAP | 0.0078 | 0.0098 | 2 | 不可识别 | — | — |
| WADI | 0.0025 | 0.0030 | 5 | 15 min | 3 | 0.136 |

* 相同点级 FPR 下，**不同数据集的单位时间事件数相差约 10–100 倍**（PSM/MSL 60 min 尺度事件数
  9/5，SWaT/WADI 15 min 尺度 7/3）——固定 FPR 不能单独描述运维误报负担；
* 短尺度（如 1 min）的 block FPR 经常为 0/1（单点即决定整块），**不能**作为告警预算依据；
* 因此时间尺度选择必须同时满足：可识别、块不短于 10 个采样点、块数 ≥ 10、
  期望尾部点 ≥ 10、期望每块报警数 ≥ 1；**绝不选择“FPR 最低”的尺度**。

## 4. 三个校准臂（在线因果性）

| 臂 | 定义 | 状态 |
|---|---|---|
| **A 固定阈值** | Fit 估计参数、Calibration 前一半定阈值，后一半正常段评价 | 已实现 |
| **B 滚动正常校准** | `threshold(t)` 只使用 `t` 之前、窗口内的正常分数；冷启动用前窗口冻结回退；**不使用未来、不吸收异常** | 已实现并审计 |
| **C 工况感知校准** | 需要可靠工况标签；当前冻结数据**没有**工况标签 | **NOT_IDENTIFIABLE**（不得伪造工况分类） |

Arm B 的在线因果性由 `causal_rolling_threshold` 保证：第 `t` 个阈值只由 `scores[:t]` 估计；
冷启动阶段使用冻结回退阈值，不读取 `scores[t:]`。详细审计见
[`docs/PREREG_08_ADAPTIVE_CALIBRATION_AUDIT.md`](PREREG_08_ADAPTIVE_CALIBRATION_AUDIT.md)。

## 5. 动态非劣性分析（不填 margin）

现有四项 FPR 非劣性指标：`abs`、`rel`、`burden`、`block_max`。

* `burden = 10000 × abs`：**同一统计量的两种单位**，不是两项独立证据；
* `block_max` 依赖时间块定义（当前协议固定 10 个等宽块，**与采样时间无关**）：
  若引入时间尺度条件化判定，必须另行修订预注册（版本升级 + 新 hash + 审核），本轮只作研究；
* `rel` 在 FPR≈0 时不稳定（依赖平滑常数 ε，当前代码 `EPS=1e-9`，协议未冻结该数值）；
* **业务容忍度不能由模型训练结果自动推断**：负责人仍需确定实际可接受的误报预算；
  本轮不填写、不推荐任何 margin；G18 保持 `BLOCKED_PENDING_OWNER_DECISION`、`margin = null`。

## 6. 结论边界

* 本工作包只提供**决策材料**，不改变 H2–H4 的正式判定方式；
* 所有结论来自正常 Calibration 数据，**不含 Test**，不能作为检测性能或 H2 证据；
* Arm C 在当前数据下不可识别，不得声称已实现工况感知校准；
* 固定 FPR 不足以描述误报负担：应同时报告点级 FPR、单位时间事件数（FAR）与时间尺度，
  并注明采样间隔来源与可识别性。
