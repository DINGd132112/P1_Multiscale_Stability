# Paper 1 实验设计（EXPERIMENT DESIGN）

**文档编号：** D6 · `docs/EXPERIMENT_DESIGN.md`
**阶段：** P1-NRS-PREREG-01（未授权正式实验；本文件只做设计冻结）
**协议真源：** `configs/protocol/paper1_prereg_v1.yaml`（`p1-nrs-prereg-v1.0.0`）
**研究问题与假设：** `docs/PAPER1_RESEARCH_OBJECTIVES.md`（H1–H4 候选）
**状态：** 候选冻结，等待 ChatGPT 审核
**日期：** 2026-12-09

---

## English abstract

This document specifies the experiments for RQ1–RQ5 under a single frozen protocol: the
full-baseline 90/10 split (Fit 90 % / Calibration 10 % / official test), P-CAL thresholding,
AUPRC-AP as the primary metric, and a fixed statistical plan (paired block bootstrap, Holm
correction, Cliff's delta). Five comparison groups are defined: A (marginal-only baseline),
B (relational / conditional-response), C (fusion), D (relationship-destruction negative control),
E (random-relationship control with matched edge count and capacity). RQ1 tests relationship
stability against a circular-shift permutation null; RQ2 tests B-vs-A incremental value with
matched capacity and controls; RQ3/RQ4 are gated on RQ2 support; RQ5 is sequenced last.
No training is performed in this phase.

---

## 1. 设计总览

### 1.1 RQ → 实验映射

| RQ | 实验 | 对照 | 主要输出 | 门禁 |
|---|---|---|---|---|
| RQ1 | EXP-1 稳定性 | 置换零分布（循环移位/标签置换） | 稳定度指标 + CI | 通过 → RQ2 |
| RQ2 | EXP-2 A/B/C/D/E | 单变量基线 + 负对照 | AP 增量 + CI + 事件指标 | 通过 → RQ3/RQ4 |
| RQ3 | EXP-3 short/long/fusion | 单尺度 | AP 交互 + 分事件 | H2 成立 |
| RQ4 | EXP-4 跨度网格 | 单跨度 | 跨度效应 + 多跨度增益 | H2 成立 |
| RQ5 | EXP-5 概率条件 | 确定性关系分数 | NLL/AP/校准 | H2 成立，最后执行 |

### 1.2 固定不变的元素（所有实验共享）

* 数据：5 个真实公开数据集（MSL、SMAP、PSM、SWaT、WADI），canonical 数组。
* 切分：**FB v1.1 90/10**（Fit 前 90% 官方训练集；Calibration 后 10%；官方测试集）。
  与 P1 项目 60/20/20 严格分离，不混用。
* 阈值：**P-CAL**，`np.quantile(calibration_scores, 1-alpha, method="linear")`。
* 主指标：**AUPRC-AP**；次指标：AUROC、event recall、mean detection delay、时间分块 FPR、
  realised FPR、ESS、effective tail points、可识别性标志。
* 主检验：**B vs A 的配对比较**（同数据集/划分/seed），Holm 校正跨数据集。
* 随机种子：{42,43,44,45,46}（神经模型）；确定性方法 42。
* 确定性设置：torch/cudnn deterministic、`CUBLAS_WORKSPACE_CONFIG=:4096:8`。
* 溯源：每次运行写入 `results/runs/<run_id>.json` 并 append 到 ledger；协议哈希 + 数据指纹 +
  git commit 必须存在（见 `docs/PROVENANCE_SPEC.md`）。

---

## 2. 数据与切分

| 数据集 | 训练行 | Fit 行 | Calib 行 | 测试行 | 异常率 |
|---|---|---|---|---|---|
| MSL | 58 317 | 52 485 | 5 832 | 87 841→见指纹 | （见指纹文件） |
| SMAP | 135 183 | 121 665 | 13 518 | 427 617 | 见指纹 |
| PSM | 132 481 | 119 233 | 13 248 | 87 841 | 见指纹 |
| SWaT | 473 400 | 426 060 | 47 340 | 449 919 | 见指纹 |
| WADI | 784 571 | 706 114 | 78 457 | 172 803 | 见指纹 |

> 精确数值以 `results/preregistration/data_fingerprints.json` 为准（由
> `scripts/build_data_fingerprints.py` 生成并经 `scripts/validate_data.py` 校验）。

**用途约束：**

| 段 | 允许用途 | 禁止用途 |
|---|---|---|
| Fit | 关系估计、模型拟合、scaler 统计 | — |
| Calibration | **仅**正常分数阈值校准 | 拟合/选择任何关系、模型、特征、超参 |
| Test | 最终评价，冻结配置后**只评一次** | 任何选择/调参/阈值 |

**切分边界必须是 `Fit.stop == Calibration.start`，且 `Fit.rows + Calib.rows == 训练行数`**
（`validate_protocol.py` 强制执行）。

---

## 3. 关系估计器（RQ1 与 B 组共用）

所有估计器必须在 **Fit 区间**上拟合、在 **10 个非重叠块**上分别估计（RQ1），或在**滚动因果窗口**
上估计（检测阶段）。禁止使用未来信息。

### 3.1 注册候选（全部报告，不事后选择）

| 编号 | 估计器 | 输出 | 说明 |
|---|---|---|---|
| R-P | Pearson 相关矩阵 | 无向同时刻边权 | 基线 |
| R-S | Spearman 相关矩阵 | 秩相关边权 | 稳健 |
| R-PC | 偏相关（精度矩阵标准化） | 条件依赖边权 | 去除间接关系 |
| R-RIDGE | Ridge 滞后依赖：以 `x_{t-L..t-1}` 全部变量预测 `x_t`，系数块 | 有向滞后依赖 | 稀疏化用 Group Lasso 作为变体 |
| R-SPARSE | 稀疏 VAR / Group Lasso（预注册 λ 网格） | 稀疏边集 | 边集用于 Jaccard |

**规则：** RQ1 的结论必须对 ≥2 个估计器同时成立；若只在单一估计器上成立，判为"方法依赖"。
禁止因为某方法使 H1 更易成立而把它选为主方法；主方法在预注册中固定为 **R-PC（条件关系）** 与
**R-RIDGE（有向滞后）** 两类，其余为稳健性检验。

### 3.2 关系稳定性指标（RQ1）

| 指标 | 定义 |
|---|---|
| 结构一致性 | 两两时间块的边权矩阵 Spearman 秩相关（上三角） |
| Top-k 重合 | 每块取 \|边权\| 前 k 条边（k = 参考结构的 10% 非零边数，固定规则），跨块 Jaccard 均值 |
| 权重变异 | 跨块边权标准差 / 跨块均值绝对值（相对变异） |
| 有向/无向分组 | R-S/R-P 为无向；R-RIDGE 为有向（按目标变量分组报告） |

**置换零分布（必须）：** 将时间块**循环移位**（保留自相关结构）后重算上述指标，重复 5 000 次；
H1 的 p 值为观测值相对零分布的经验分位。禁止用 i.i.d. 打乱（会低估块间相关性、夸大稳定性）。

---

## 4. 评分器设计（A/B/C 组）

### 4.1 A 组 — 单变量边际基线

| 编号 | 方法 | 公式/说明 |
|---|---|---|
| A1 | z-score（Fit 统计量） | `s = (x_t - mu_j(Fit)) / sigma_j(Fit)`，取 max 或 top-k 均值 |
| A2 | 单变量 AR 残差 | 仅用 `x_{t-L..t-1,j}` 预测 `x_{t,j}`（Ridge），残差标准化 |
| A3 | A2 + 滑动窗口统计（可选） | 作为容量匹配对照 A_cap（见 §5.3） |

### 4.2 B 组 — 关系 / 条件响应

| 编号 | 方法 | 层 | 说明 |
|---|---|---|---|
| B1 | 条件响应残差 | Conditional-response | Ridge/VAR 用**其他变量 + 自身历史**预测 `x_{t,j}`，标准化残差；score = max_j 或 top-k 均值 |
| B2 | 关系结构距离 | **Relational** | 在每个滚动窗口 `W` 内重估关系矩阵，计算与 Fit 参考矩阵的距离：`d = ||R_t - R_ref||_F / sqrt(p(p-1))`（或 top-k 边权 L1、Jaccard 距离）；score 为距离的时间聚合 |
| B3 | B1+B2 组合 | 混合 | 仅在 B1、B2 单独结果都报告后作为二次分析 |

**硬性要求：** B2 的分数**不得**读取 `s_marg` 或 B1 的残差数值；它只能由关系结构估计计算。

### 4.3 C 组 — 融合

* 预注册融合规则：**秩平均**（`0.5 * rank(s_A) + 0.5 * rank(s_B)`），秩在 Calibration 分数上计算
  并冻结映射；**禁止**在测试集上学习融合权重。
* 敏感性：等权 vs 校准集上按"正常数据分离度"选权（仍然不用标签，用 Calibration 内的分块稳定性），
  作为二次分析报告。

### 4.4 关系算子与参数（冻结）

| 参数 | 值 | 依据 |
|---|---|---|
| 关系窗口 W（检测阶段） | 128 steps（span grid 中位） | 预注册 |
| 滞后 L | `min(16, span//8)` | 协议 |
| 正则化 λ（Ridge） | 网格 {0.01,0.1,1.0}，在 Fit 内用**块间稳定性**选择，不使用测试 | 预注册规则 |
| 参考结构 | Fit 全段估计一次（+ 10 块稳定性报告） | — |
| 变量子集 | 全变量（主）；子集分析（RQ1 第 4 项）用固定规则：按 Fit 方差取 top-50% + 主成分前 10 | 预注册 |

---

## 5. 对照组与负对照（核心设计）

### 5.1 D 组 — 关系破坏负对照

| 编号 | 破坏方式 | 目的 |
|---|---|---|
| D1 | 变量列置换（时间对齐打乱） | 保留边际分布、破坏关系 |
| D2 | 错误边图（用另一数据集的参考结构） | 关系结构错配 |
| D3 | 时间错位（将某变量滞后 Δ 步） | 破坏同期关系，保留单变量结构 |
| D4 | 边权随机重排（保留边数） | 保留结构规模、破坏结构内容 |

**预期：** 若 B 的增益来自"关系"，D1–D4 的增益应显著低于 B；若 D 组增益与 B 相当，说明增益
来自方法容量/评分流程，而非关系内容 → H2 不支持。

### 5.2 E 组 — 随机关系对照（容量匹配）

* 用随机图（Erdős–Rényi，边数 = B 的参考结构边数）替代参考结构，其他流程完全相同。
* 容量匹配：参数预算、窗口、估计器、融合规则与 B 一致。
* 若 E 复现 B 的增益 → H2 不支持（增益来自流程/容量而非关系）。

### 5.3 容量匹配（A vs B 公平性）

| 维度 | 匹配方式 |
|---|---|
| 输入信息 | A 组允许看到全部变量（但只对自身建模），保证"信息量"不是 B 的优势 |
| 参数量 | 记录参数量；若 B 参数量 > A 的 1.5×，增加 A_cap（加宽 MLP/更多滞后）使其参数量落在 ±10% |
| 训练预算 | 相同 epoch/早停规则/优化器；记录 GPU 秒数 |
| 后处理 | 相同阈值规则、相同评价脚本 |

**报告要求：** 每个 B 结果必须附 A 与 A_cap 的结果；若只有 A 能匹配容量而 A_cap 不能，判定为
"无法分离容量与关系"（H2 无法判定）。

---

## 6. 评价协议

### 6.1 指标（全部必报）

| 指标 | 定义 | 用途 |
|---|---|---|
| **AUPRC-AP** | 平均精度（point-wise，无 point-adjust） | **主指标** |
| AUROC | — | 次指标 |
| Event recall / precision | 事件级：预测为正的片段与标签事件有交集即命中；报告平均检测延迟 | 次指标 |
| Realised test FPR | 测试正常点上的报警率 | 诊断（必报） |
| 时间分块 FPR | 测试集按行序 10 等分，每块正常点 FPR | 诊断（必报） |
| Calibration ESS | 校准分数序列的有效样本量（ACF 积分法） | 诊断（必报） |
| Effective tail points | `alpha × ESS`（1% 目标下的有效尾部样本） | 诊断（必报） |
| Threshold bootstrap CI | 校准分数 bootstrap 的阈值区间 | 诊断（必报） |
| Threshold gap / SE | 测试正常分数 q99 与校准阈值之差 / bootstrap SE | 诊断（必报） |
| Score q99 ratio | 测试正常 q99 / 校准 q99 | 诊断（必报） |
| Identifiability flag | `alpha × ESS >= 10` | 诊断（必报） |

### 6.2 阈值与 FPR 政策（继承 W1.7 勘误）

* 主协议 P-CAL 固定；不得因 FPR 偏高更换协议。
* 低 FPR 目标（0.1%）在 ESS 不足时报告 **NOT_IDENTIFIABLE**，不得宣称性能优势。
* 时间分块 FPR 必须报告全部 10 块，禁止只报平均。

### 6.3 事件指标口径

* **不使用 point-adjust**（文献指出其夸大性能；见文献综述）。
* 事件命中：预测连续为 1 的片段与真实事件区间有交集；或预注册的"容忍延迟"规则（延迟 = 首个
  报警与事件起点之差）。
* 事件级指标在测试集事件数 < 5 的数据集上只作描述性报告。

---

## 7. 统计检验计划（预注册冻结）

| 项目 | 规定 |
|---|---|
| 主比较 | B vs A（及 A_cap）在 5 数据集上的配对 AP 差 |
| 重采样单位 | **时间块**（块长由校准分数 ACF 首次 < 1/e 的滞后决定，clamp [10, 2000]）；事件指标按事件重采样 |
| Bootstrap | 5 000 次，配对（同一重采样索引同时作用于 A 与 B） |
| 区间 | 95% 百分位 CI；同时报告 BCa 作为稳健性（若可实现） |
| 多重比较 | 每个假设族内 Holm 校正（5 数据集 × 1 主比较） |
| 效应量 | Cliff's δ；报告 win/tie/loss |
| p 值 | 仅次要报告；不得以 p 值替代效应量与 CI |
| 依赖处理 | 禁止把高度相关的窗口当独立样本；块/事件级重采样为准 |
| 预注册主检验 | **每个 RQ 只有一个主检验**；其余为二次分析并标注 |

---

## 8. 消融实验（固定清单）

| 编号 | 消融 | 目的 |
|---|---|---|
| ABL-1 | A1 vs A2 vs A_cap | 单变量基线强度 |
| ABL-2 | B1 vs B2 | 条件响应 vs 关系结构，哪个贡献增益 |
| ABL-3 | R-PC vs R-RIDGE vs R-S | 关系估计器敏感性（RQ1 必需） |
| ABL-4 | 关系窗口 W ∈ {64,128,256} | 窗口敏感性（不作为选择依据） |
| ABL-5 | 融合权重（等权/秩平均/校准集权重） | 融合稳健性 |
| ABL-6 | 去掉 D/E 对照后的"朴素结论" | 证明对照的必要性（用于论文讨论） |

**规则：** 消融结果不得用于事后选择主方法；主方法已由 §3.1 固定。

---

## 9. 计算预算（规划用，不执行）

| 项目 | 估计 |
|---|---|
| 每个 (数据集, 方法, seed) 的关系估计 | CPU 秒级（R-PC/R-RIDGE 在 5–50 变量上） |
| 评分 | CPU 分钟级（无深度模型时） |
| 深度概率模型（RQ5） | GPU 分钟–小时级，仅在 H2 成立后 |
| 总预算上限 | 预注册阶段不承诺；正式实验前提交启动申请并给出 GPU 小时清单 |

---

## 10. 执行流程与溯源

```
validate_protocol.py  →  validate_data.py  →  训练/评分（写入 run record + ledger）
      →  评价（冻结指标脚本）  →  结果表（不可覆盖）  →  统计（预注册脚本）
```

* 每次运行必须通过 `src.provenance.write_record`（缺字段拒绝）。
* 结果文件一旦写入不得静默覆盖；重算使用新 `run_id`。
* 所有正式运行必须 `protocol_hash`、`data_fingerprint`、`git_commit` 齐全。
* 任何偏离：写入 `docs/PAPER1_EXPERIMENT_PREREGISTRATION.md` 的"偏离记录"，说明原因与影响。

---

## 11. 失败与停止条件（与 H 对应）

| 触发 | 判定 | 行动 |
|---|---|---|
| H1 不支持 | 稳定性不高于置换零分布 | 停止关系异常建模，转否定性研究 |
| H2 不支持 | B 相对 A 无 CI 下界 >0，或 E/D 复现增益 | 保留单变量模型；RQ3/RQ4 降级 |
| 容量无法匹配 | B 参数量无法与 A 对齐 | H2 判为无法判定，补 A_cap |
| 低 FPR 不可识别 | identifiability flag = false | 报告 NOT_IDENTIFIABLE，不宣称 |
| 事件过少 | 事件数 < 5 | 事件级仅描述 |

---

## 12. 交付物（正式实验阶段，尚未启动）

* `results/runs/`（运行记录 + ledger）
* `results/tables/`（每数据集 × 方法 × seed 的指标表）
* `results/analysis/`（统计检验输出）
* 论文表格与图（后续阶段）

**本文件不授权任何训练。** `src.protocol.assert_experiment_authorised` 在本阶段会拒绝正式实验调用。
