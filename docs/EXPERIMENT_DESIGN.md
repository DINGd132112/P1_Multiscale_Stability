# Paper 1 实验设计（EXPERIMENT DESIGN）— 修订版 v1.3

**文档编号：** D2 · `docs/EXPERIMENT_DESIGN.md`
**阶段：** P1-NRS-PREREG-05（Acceptance Patch；正式实验 **NOT GRANTED**）
**协议真源：** `configs/protocol/paper1_prereg_v1.yaml`（`p1-nrs-prereg-v1.3.0`）
**研究问题与假设：** `docs/PAPER1_RESEARCH_OBJECTIVES.md`（三层定义、H1/H2-A/H2-D/H2-E/H2-CAP/H3/H4）
**修订基线：** `fdc78c67a5d6a844b933fce5c9d29561650f1431`
**状态：** REVISION_PENDING_CHATGPT_REVIEW

---

## English abstract

The experiment design now implements the three-layer decomposition exactly. Group A2 is the only
primary univariate comparator; B1 is conditional-response only; **B2 is the relational model** and
is compared against A2, A_cap (capacity-matched), D (relationship destruction) and E (random
relationship) in four separate test families. B2 is additionally subjected to five marginal-
contamination diagnostics. H1 freezes the 10-block partition, the circular-shift permutation and a
single primary metric. H3 and RQ4's intermediate-span question are separated and tested by paired
AP differences, never by CI overlap. Event-level evaluation is specified with point adjustment
disabled, one-to-one matching and a minimum-events rule. The quantile audit confirms all 430
historical thresholds were produced with the linear method.

---

## 1. 设计总览

| RQ | 实验 | 主要比较 | 门禁 |
|---|---|---|---|
| RQ1 | EXP-1 关系稳定性 | 观测 $S_{H1}$ vs 循环移位零分布 | H1 通过 → H2 |
| RQ2 | EXP-2 关系结构独立增量 | **B2 vs A2**、**B2 vs D**、**B2 vs E**、**B2 vs A_cap** | 四项全过 → H3/H4 |
| RQ3 | EXP-3 短期/长期互补 | $AP(32\cup512) - \max(AP(32),AP(512))$ | H2 通过 |
| RQ4 | EXP-4 中间跨度额外价值 | $AP(32\cup128\cup512) - AP(32\cup512)$ | H2 通过 |
| RQ5 | EXP-5 概率条件评分 | 条件 NLL / AP | 本轮不启动 |

**固定元素：** 5 个真实数据集；FB v1.1 90/10 切分；P-CAL 阈值（linear 分位）；主指标 AUPRC-AP；
主检验配对时间块 bootstrap（5000）；Holm 族内校正；时间分块 FPR/ESS/可识别性强制报告；溯源字段齐全。

---

## 2. 实验组与公平性

### 2.1 分组定义

| 组 | 层级 | 实现 | 参数量 | 比较对象 | 允许结论 |
|---|---|---|---|---|---|
| A1 | marginal | Fit 统计量 z-score | 0 | 描述性 | 仅基线 |
| **A2** | marginal | 单变量 ridge AR（L=16） | $p \times L + 1$ 每变量 | **B2 主要对照** | 单变量基线 |
| A_cap | marginal | A2 扩宽（加大 L / 加宽特征）至 B2 参数量 ±10% | 与 B2 匹配 | B2 | 排除容量解释 |
| B1 | conditional | Ridge/VAR 条件残差（其他变量 + 联合历史） | 单独报告 | A2、A_cap | **仅**条件信息有效 |
| **B2** | **relational** | 关系结构与 $G_{ref}$ 距离 | 关系估计器参数量 | **A2、D、E、A_cap** | 关系结构独立增量 |
| C1 | fusion | A2+B1 秩融合（Calibration ECDF 冻结） | 0 额外 | A2、B1 | 条件融合有效 |
| C2 | fusion | A2+B2 秩融合 | 0 额外 | A2、B2 | 关系融合有效（须附 B2 单独结果） |
| D | relational 对照 | 五种关系破坏（§4） | 与 B2 相同 | B2 | 关系内容重要性的负对照 |
| E | relational 对照 | 随机关系图（边数/容量匹配） | 与 B2 相同 | B2 | 随机结构负对照 |

### 2.2 公平性规则（冻结）

1. 相同数据划分、标签、评价区间、阈值规则（P-CAL）与评价脚本。
2. B2 与 A_cap 参数量差 ≤10%；B1 参数量单独报告；训练预算（epoch/早停/GPU 秒）记录并匹配。
3. 所有组可见全部变量；A2 只对目标变量建模（排除"输入信息量"混淆）。
4. 既有 26 种 Baseline 只作历史性能背景，不重跑、不用于选择 A 组。

### 2.3 历史 Baseline 构成（更正"26×5×5"表述）

从 430 条已保存评分实测：

| 项目 | 实测值 |
|---|---|
| 数据集 | 5（各 86 条运行） |
| 检测器 | 26 |
| (数据集, 检测器) 组合 | 130 |
| 完整 5-seed 组合 | **75 个**（15 个神经/深度检测器 × 5 数据集；每组合 5 seed = 375 条） |
| 单次运行组合 | **55 个**（11 个确定性统计检测器 × 5 数据集；仅 seed 42 = 55 条） |
| seed | 42–46 |
| 合计 | **430 = 55×1 + 75×5**（≠ 26×5×5=650） |

**因此禁止表述为"26 个检测器 × 5 数据集 × 5 seed 全部完成"。** 正确表述：
"26 个检测器在 5 个数据集上的 130 个组合中，75 个完成了 5 个 seed，55 个确定性方法各完成 1 次，
共 430 条完整评分。"

### 2.4 分位数口径审计（冻结）

| 方法 | 与 430 条存储阈值精确一致（1e-12） | 结论 |
|---|---|---|
| `np.quantile(..., method="linear")` | **430 / 430** | 历史 Baseline 使用 **linear** |
| `np.quantile(..., method="higher")` | 20 / 430 | 不采用 |

**规则：** Paper 1 唯一主校准规则为 `np.quantile(..., method="linear")`；旧 P1 60/20/20 模块的
`higher` 实现不得混用。审计记录：`results/preregistration/revision_baseline.json`。

---

## 3. 三层评分器实现

### 3.1 A1 — z-score（marginal）

$$
s^{A1}_t = \max_j \left| \frac{x_{t,j}-\mu_j(Fit)}{\sigma_j(Fit)} \right|
$$

### 3.2 A2 — 单变量 AR（marginal）

对每个变量 $j$：$x_{t,j} \approx \sum_{l=1}^{L} a_{j,l} x_{t-l,j}$（ridge，$L=16$）；
$s^{A2}_t = \max_j |r_{t,j}|/\hat\sigma_{r_j}(Fit)$。**不使用其他变量。**

### 3.3 B1 — 条件响应（conditional，非 relational）

$x_{t,j} \approx \sum_{l=1}^{L}\sum_{i} b_{j,l,i} x_{t-l,i}$（ridge/VAR）；残差标准化后取 max。
输入包含其他变量与联合历史；**B1 的增益只证明条件信息有效**。

### 3.4 B2 — 关系结构（relational，RQ2 核心）

1. 用 **Fit** 估计参考关系 $G_{ref}$（R-PC 主，R-RIDGE 有向辅；同时报告 R-S/R-WINS 稳健性）。
2. 在测试期用因果窗口 **W = 128 steps（RQ2 固定）** 滚动估计 $\hat G_t$。
3. 分数（主距离 = 归一化 Frobenius）：

$$
s^{B2}_t = \frac{\lVert \hat G_t - G_{ref}\rVert_F}{\sqrt{p(p-1)}} \quad\text{或}\quad
\frac{\lVert \hat G_t-G_{ref}\rVert_F}{\lVert G_{ref}\rVert_F+\epsilon}
$$

辅助距离：top-k 边权 L1（k = 参考结构非零边的 10%）；top-k Jaccard 距离。

4. **禁止：** B2 读取 A1/A2/B1 的分数或残差；B2 使用测试标签；RQ2 依据结果改窗口。

### 3.5 C1/C2 融合

秩融合（Calibration ECDF 冻结）：$s^{C} = 0.5\,\hat F_{A}(s_A) + 0.5\,\hat F_{B}(s_B)$。
禁止在测试集上学习权重；C2 的结论必须同时报告 B2 单独结果。

---

## 4. 负对照（D 与 E）

| 组 | 方法 | 保留 | 破坏 | 种子 |
|---|---|---|---|---|
| D1 | 块内列置换 | 各变量块内边际 | 块内时间顺序、跨变量对齐 | 2029 |
| D2 | 错误边参考结构（其他数据集） | 边数、权重分布 | 数据集特定关系 | — |
| D3 | 单变量时间错位 | 边际、自相关 | 该变量跨变量滞后对齐 | — |
| D4 | 边权随机重排（保留边数） | 边数、权重多重集 | 边位置 | 2031 |
| D4' | **固定边际、破坏关系** | 各变量边际与自相关 | 跨变量同步依赖 | 2028 |
| E | 随机关系图（Erdos–Rényi，边数=参考非零边数，权重抽样） | 边数、权重分布、输入维度、容量 | 关系拓扑 | 2030 |

**要求：** 每个对照必须记录"保留/破坏"元数据；D4' 使用循环移位而非 i.i.d. 打乱；E 与 B2
输入维度、估计次数、参数预算一致。实现见 `src/relationships/controls.py`。

---

## 5. B2 边际污染诊断（必须执行并报告）

| 诊断 | 操作 | 通过/不通过的判读 |
|---|---|---|
| D1 标准化前后 | 对变量做边际标准化后重算 $s^{rel}$ | 若增益仅来自尺度 → 关系证据不成立 |
| D2 稳健估计器 | R-PC/R-P vs R-S/R-WINS | 若仅非稳健估计器成立 → 标记方法依赖 |
| D3 控制边际评分 | 报告条件排序/残差化的 $AP(B2\mid s^{marg})$ | 若边际评分完全解释 B2 → H2 不支持 |
| D4 固定边际破坏关系 | 各变量独立循环移位（seed 2028） | 作为 H2-D 的一种实现 |
| D5 条件关系分析 | B2 与边际分数的 Pearson/Spearman/偏相关 | 仅诊断；不得用单一相关系数判定独立性 |

---

## 6. H1 实验（RQ1）

### 6.1 时间块（冻结）

* 10 个连续、非重叠、覆盖全部 Fit 行的块；边界 `edges_i = floor(i·n_fit/10)`。
* 块边界由 `edges_i = floor(i·n_fit/10)` 唯一确定，`block_i = [edges_i, edges_{i+1})`；
  n_fit mod 10 的余数行按公式分布在多个块中（**不是**全部归入最后一块；n_fit=103 时块长为
  [10,10,10,11,10,10,11,10,10,11]）；全部 Fit 行恰好被覆盖一次。
* 平均块长须在 **[500, 80000]**；否则该数据集判 **NOT_IDENTIFIABLE**（不得改块数/上限）。

各数据集实测平均块长：MSL 5 248、SMAP 12 166、PSM 11 923、SWaT 42 606、WADI 70 611（均在范围内）。

### 6.2 循环移位置换（冻结）

* 每个变量独立循环移位，移位量 $u \sim U[block\_len, n_{fit}-block\_len]$，wrap-around。
* 5 000 次；种子 2027；零分布统计量 = 移位数据上的块间平均 $S_{H1}$。
* p 值：$(1 + \#\{\text{null} \ge \text{obs}\})/(1+5000)$。
* 禁止 i.i.d. 打乱；禁止使用测试标签。

### 6.3 指标

* **唯一主指标：** $S_{H1}$ = 块间关系矩阵 Spearman（上三角/有向非对角）的均值。
* 次要：Top-k Jaccard、权重变异、估计器间一致性（不作主检验）。
* 分别在 R-PC 与 R-RIDGE 上报告；若只在一种估计器上成立 → "方法依赖"，不得泛化。

### 6.4 支持规则

≥3/5 数据集：置换 p < 0.05 且零分布 q95 < 观测值；置换效应量作为描述性指标报告。
同时报告效应量、bootstrap CI、零分布、NOT_IDENTIFIABLE 情况。

---

## 7. H2 实验（RQ2 核心）

### 7.1 四个必要比较（分别报告）

| 条件 | 比较 | 检验族 |
|---|---|---|
| H2-A | B2 vs A2 | F-H2A |
| H2-D | B2 vs D（关系破坏） | F-H2D |
| H2-E | B2 vs E（随机关系） | F-H2E |
| H2-CAP | B2 vs A_cap（容量匹配） | F-H2CAP |

### 7.2 统计协议（冻结）

* 指标：AUPRC-AP（无 point-adjust）；次指标 AUROC、event recall、时间分块 FPR。
* 单位：数据集 × seed 配对；每数据集内 5 个 seed 的配对 ΔAP → 数据集均值。
* 配对时间块 bootstrap：5 000 次；块长（steps）：**MSL/SMAP/PSM 10，SWaT 32，WADI 28**
  （来源：历史校准分数 ACF 首次 <1/e 的中位数，clamp [10,2000]）。
* 95% 百分位 CI，明确标注"**未调整**"；p 值来自中心化 bootstrap 零分布。
* Holm：每个比较族内对 5 数据集校正；族间不合并。
* 效应量：配对 ΔAP + 配对时间块 Bootstrap 95% CI；跨数据集 W/T/L 与方向一致性；数据集层 Cliff's δ 判为 NOT_ESTIMABLE。
* 禁止把 5 个数据集合并为伪独立样本；禁止只报合并显著性。

### 7.3 支持/非支持规则

**支持 H2（全部满足）**：四项条件各 ≥3/5 数据集（Holm 后 p<0.05 且未调整 CI 下界>0）；
无隐藏误报负担；无泄漏；可识别；5 seed 可重复。

**非支持/无法判定：**

| 观测 | 判定 |
|---|---|
| B2≈E | 随机结构可复现增益 → 关系内容不重要，H2 不支持 |
| B2≈A_cap | 容量混淆 → 无法判定 |
| 仅 B1 优于基线 | 条件信息有效；H2 不支持 |
| FPR 恶化且未报告 | 无法判定 |

---

## 8. H3 / H4 实验

### 8.1 H3（短期/长期互补）

* 组：short = 32 steps；long = 512 steps；joint = 32+512（秩融合，校准集冻结）。
* 主比较：$\Delta AP = AP(joint) - \max(AP(short), AP(long))$，配对时间块 bootstrap。
* 容量匹配：joint 的参数量/预算不得高于单尺度。
* 支持：≥3/5 数据集 ΔAP CI 下界 >0（Holm）；否则保留单尺度。

### 8.2 H4（中间跨度额外价值）

* 组：128 单独；32+512；32+128+512。
* 主比较：$\Delta AP = AP(32\cup128\cup512) - AP(32\cup512)$，**直接对配对差值做 bootstrap**。
* 同时报告 128 单独 vs 32+512。
* **禁止**以两个置信区间是否重叠判断差异；禁止事后挑选最优跨度。
* 支持：≥3/5 数据集 ΔAP CI 下界 >0；否则保留简单方案。

---

## 9. 事件级评价（正式实验前完成）

配置（冻结，写入 YAML `evaluation.event_evaluation`）：

| 项目 | 值 |
|---|---|
| 事件提取 | 标签 == 1 的极大连续段 |
| 报警合并 | 间隔 ≤ 5 steps 的报警段合并为一段 |
| 去重规则 | 同一事件最多匹配一个报警段（不重复计数） |
| 匹配规则 | 报警段与事件重叠，或起点在事件起点后 ≤ 100 steps |
| 检测延迟 | 匹配段的 `max(0, alarm_start - event_start)`；未命中截尾 |
| Event Recall / Precision | 命中事件/全部事件；命中报警段/全部报警段 |
| Event Bootstrap | 事件级重采样，5 000 次，种子 2026 |
| point-adjust | **false** |
| 最少事件数 | 5（不足仅描述性报告，不参与假设检验） |

**接口：** `src/evaluation/event_eval.py`（extract_events / merge_alarms / match_events /
event_metrics / event_bootstrap_recall / alarms_from_scores）。
**测试：** `tests/test_event_eval.py` 覆盖单事件单报警、单事件多报警、跨事件报警、事件前/后报警、
无报警、边界、间隔恰等阈值、空事件集合等。

---

## 10. Bootstrap 依赖结构审计

| 序列 | 中位去相关长度 | p90 |
|---|---|---|
| 校准分数（MSL） | 1 | 14 |
| 校准分数（SMAP） | 1 | 9.5 |
| 校准分数（PSM） | 1 | 183 |
| 校准分数（SWaT） | 32 | 110 |
| 校准分数（WADI） | 28 | 223.5 |
| 测试分数（PSM） | 1 010.5 | 5 000（上限） |
| 测试分数（SWaT / WADI） | 5 000（上限） | 5 000（上限） |

**主块长**按校准分数 ACF 中位数冻结（10/10/10/32/28），且只用校准分数（无标签）。
**限制（必须报告）：** 测试期分数相关长度远大于校准期（PSM/SWaT/WADI 达到上限），块 bootstrap
可能低估测试期不确定性；因此把测试 ACF 作为敏感性分析报告，并在论文 Limitations 中说明。
敏感性分析不得用于事后选择块长。

---

## 11. 低 FPR 可识别性

* 规则：`target_fpr × calibration_ESS ≥ 10`。
* 性质：这是**报告门槛**，不是实际 FPR 达标保证。
* 不可识别时：报告 `NOT_IDENTIFIABLE`；不宣称该工作点；不得用 AP 掩盖实际 FPR；
  必须报告时间分块 FPR、有效尾部点、阈值不确定性。
* 不得把 NOT_IDENTIFIABLE 写成"实验失败"或"模型性能差"。

---

## 12. 消融与敏感性（不得用于事后选方法）

ABL-1 A1/A2/A_cap；ABL-2 B1 vs B2；ABL-3 R-PC/R-RIDGE/R-S/R-WINS；ABL-4 B2 窗口敏感性
（RQ3/RQ4 之外不改变 RQ2 的 128）；ABL-5 融合规则；ABL-6 去掉 D/E 的"朴素结论"。
所有消融结果必须报告，不得只报有利项。

---

## 13. 计算预算（规划；正式实验须另行申请）

| 项目 | 上限 |
|---|---|
| 每组每 (数据集, seed) 训练 | ≤2 GPU 小时（RQ5 深度模型）；CPU 方法 ≤30 分钟 |
| 调参 | 仅预注册网格；禁止无限搜索 |
| 早停 | Fit 内留出，不使用 Calibration/Test |
| 总预算 | 预注册不承诺；启动申请列明 GPU 小时 |

---

## 14. 执行流程与协议守卫

```
validate_protocol.py  →  validate_data.py  →  运行（写 run record + ledger）
    →  评价（point/event/diagnostics）  →  统计（预注册脚本）  →  报告
```

* `governance.experiment_authorisation = NOT_GRANTED`；`assert_experiment_authorised` 必须保留。
* 每次运行写 `protocol_version/protocol_hash/git_commit/data_fingerprint/config_hash/seed` 等必需字段。
* 结果文件不可静默覆盖；重算用新 run_id。
* 偏离预注册 → 写入 D3 偏离记录（append-only），影响主检验时标注"探索性"。

---

## 15. 失败与停止条件

| 触发 | 判定 | 行动 |
|---|---|---|
| H1 不支持 | 稳定性不高于零分布 | 停止关系异常建模 |
| H2 不支持 | 任一必要条件失败或负对照复现 | 保留单变量；H3/H4 降级 |
| 容量无法匹配 | B2 与 A_cap 参数差 >10% 且无法调整 | 无法判定 |
| 低 FPR 不可识别 | flag=false | 报告 NOT_IDENTIFIABLE |
| 事件数 <5 | 事件级仅描述 | 不参与假设检验 |
| 测试标签泄漏 | 立即停止 | 结果作废 |

---

## 16. 本文件修订记录

| 项目 | 修订前 | 修订后 |
|---|---|---|
| 三层定义 | 文字描述 | 数学式 + B1/B2 边界 + 判别示例 |
| 组体系 | A/B/C/D/E | A1/A2/A_cap/B1/B2/C1/C2/D/E |
| RQ2 核心比较 | B vs A | **B2 vs A2 + D + E + A_cap（四族）** |
| H2 | 单假设 | H2-A/D/E/CAP 四必要条件 |
| H1 | 块划分/置换未完全冻结 | 整数边界、余数规则、移位分布、种子、p 值全部冻结 |
| 事件评价 | 列为待办 | **接口 + 配置 + 测试完成** |
| 分位数 | 已知差异 | **430/430 审计为 linear，规则冻结** |
| Bootstrap 块长 | 规则性描述 | **按数据集冻结 10/10/10/32/28 + 测试 ACF 限制说明** |
| Baseline 构成 | "26×5×5" 误述 | **55×1 + 75×5 = 430 实测更正** |

---

## 17. v1.2 执行修订（PREREG-03）

### 17.1 R1 — H1 分块公式（唯一实现）

`edges_i = floor(i·n_fit/10)`，`block_i = [edges_i, edges_{i+1})`，恰好 10 块，全覆盖、不重叠。
余数由公式分配，**不是**全部归入最后一块（n=103 → [10,10,10,11,10,10,11,10,10,11]）。
平均块长 ∈ [500, 80000] 且每块 ≥3 行，否则 `NOT_IDENTIFIABLE`。
代码：`h1_partition` / `h1_identifiability`；测试覆盖 100/101/103/107/999/1000。

### 17.2 R2 — Seed 与统计单位

| 组 | 随机性 | Seed | 进入统计的方式 |
|---|---|---|---|
| A1、A2、A_cap、B1、B2、C1、C2 | 确定性（闭式估计） | 42（单次） | 固定比较基准；不复制、不伪重复 |
| D（关系破坏） | 随机对照生成 | 42–46 | 每 seed 报告；均值仅作稳定性描述 |
| E（随机关系） | 随机图生成 | 42–46 | 同上 |

**主统计单位是数据集**；指标不确定性来自配对 non-overlapping block bootstrap（5000 目标次数）；
Holm 在数据集层执行（每族 5 个数据集）。Seed 不是独立样本量，不得进入检验的分母。
效应量以"数据集内配对 ΔAP"为主要单位；Cliff's δ 因每个数据集只有一个配对差而判为 NOT_ESTIMABLE（见 `docs/EFFECT_SIZE_AND_PAIRED_UNIT_AUDIT.md`）。

### 17.3 R3 — 事件匹配

命中窗口 `[event_start, event_start + delay_tolerance_steps]`（含端点）；事件开始前报警不计；
事件结束后报警单独报告为迟到/未匹配，不计命中。匹配 = 最大基数 + 最小总延迟（min-cost max-flow）。
Event Bootstrap 仅 Recall。必须报告 N2 的完整计数与明细。

### 17.4 R4 — FPR 非劣性

非劣界须由项目负责人预先冻结（当前 `BLOCKED_PENDING_OWNER_DECISION`）。
候选：绝对 ΔFPR、相对比值、每万正常步额外误报、时间块最大 FPR。
联合决策 A–E 见 D1 §12.4；AP 排序增益与"满足误报约束的检测增益"必须分开表述。
FPR 非劣性不得由"差异不显著"证明；不可识别时不得默认通过。

### 17.5 R5 — A_cap 容量匹配

四维分开：可训练参数量（闭式估计器 = 0）、有效自由度（相关类 p(p-1)/2；ridge-VAR 系数上界）、
计算预算（关系估计次数/窗口；wall-clock 待授权实验）、输入信息（变量/窗口/观测数）。
A_cap 在参数不可匹配时只能做自由度/计算/输入匹配，并明确"不能排除估计器族差异"；
无法建立合理匹配时 `H2-CAP = NOT_IDENTIFIABLE`。

### 17.6 N1 — Bootstrap 契约

类型：**paired non-overlapping block bootstrap**；末块可较短；有放回抽块；标签与两组分数使用
同一时间索引；单类标签样本作废；5000 为目标次数、有效次数单独报告；95% percentile CI（未调整）。

### 17.7 N2 — 事件报告完整性

必须报告：原始报警段数、gap=5 合并后段数、匹配段数、未匹配段数、事件数、匹配事件数、
漏检事件数、Recall、Precision、Mean/Median Delay、匹配明细（event_id/alarm_id/delay/match_type）。

---

## 18. v1.3 同步（PREREG-04）

### 18.1 H1 循环移位置换（与 YAML 完全一致）

* 边界 `edges_i = floor(i·n_fit/10)`，10 块全覆盖不重叠；
* 每次置换：每个变量独立抽取 `u_j ~ UniformInteger[block_len, n_fit-block_len]`（**两端包含**），
  `X'_j = roll(X_j, u_j)`；
* `n_permutations = 5000`，`seed = 2027`，`block_len` 为 H1 平均块长；
* `n_fit <= 2*block_len` → `NOT_IDENTIFIABLE`，不得改用其他移位范围；
* 运行记录必须写明请求/有效/失败置换次数、seed、block_len、shift_min、shift_max；
* 旧的 500 次默认与 `[1, n-1]` 范围已删除，不得作为回退。
* 实现：`src/relationships/stability.py`（`PROTOCOL_H1_N_PERMUTATIONS`、`PROTOCOL_H1_SEED`、
  `h1_shift_range`、`circular_shift_null`、`evaluate_stability`）。

### 18.2 FPR 非劣性（统计检验，不是点估计比较）

* 只在正常测试点计算 FPR；方法组与参照组的报警在相同时间索引上**配对**；
* 配对 non-overlapping block bootstrap（5000 目标次数，块数 10），每次重采样重新计算两组 FPR 及四种指标；
* 单侧 95% 置信上界（alpha=0.05）：`U_{0.95}(metric) <= margin` 才判 PASS；
* `block_max` 在每次重采样内重新计算（非线性统计量，不得用原始最大值替代）；
* `margin = null` → `BLOCKED_PENDING_OWNER_DECISION`；
* 低 FPR 不可识别 → `NOT_IDENTIFIABLE`；点估计低于界值不等于 PASS；
  非显著差异不能证明非劣性；未配对 bootstrap 禁用。
* 实现：`src/evaluation/noninferiority.py`。

### 18.3 D/E 五 Seed 的 AP 聚合与 Bootstrap 顺序

* **先计算每个 Seed 的 AP 差值，再对五个差值取平均**：
  `ΔAP_s = AP(B2) − AP(D_s)`，`ΔAP = (1/5)·Σ_s ΔAP_s`；
* 禁止先平均 D/E 原始分数再计算一个 AP；
* 每次 Bootstrap：同一组时间块索引同时作用于标签、B2 分数与全部五个 Seed 分数；
  每个 Seed 分别重算 AP 差值后取平均；
* 五个 Seed 只用于随机对照的平均性能，不增加独立统计样本量；
* 报告必须区分 `seed_stability` 与 `statistical_uncertainty`。
* 实现：`src/evaluation/statistics.py`（`aggregate_seed_ap_deltas`、
  `paired_block_bootstrap_seed_aggregated_delta`）。

### 18.4 效应量与配对单位

* 数据集层 Cliff's δ **NOT_ESTIMABLE**：每个数据集只有一个确定性配对差；bootstrap 重采样与
  Seed 都不是独立样本；
* 主要效应报告：每数据集配对 ΔAP + 配对 Bootstrap 95% CI（未调整）；
* 跨数据集：W/T/L（容差 1e-12 预先冻结）、ΔAP 中位数/范围、方向一致性；
* 不允许把 ±1 的 Cliff's δ 解释为强效应，也不允许用 bootstrap 次数计算 Cliff's δ。
* 审计：`docs/EFFECT_SIZE_AND_PAIRED_UNIT_AUDIT.md`；实现：`paired_effect_summary`。
