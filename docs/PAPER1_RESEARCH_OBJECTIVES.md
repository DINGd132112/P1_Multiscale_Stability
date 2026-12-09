# Paper 1 研究目标与科学问题（RESEARCH OBJECTIVES）— 修订版 v1.3

**文档编号：** D1 · `docs/PAPER1_RESEARCH_OBJECTIVES.md`
**阶段：** P1-NRS-PREREG-05（Acceptance Patch；正式实验 **NOT GRANTED**）
**协议真源：** `configs/protocol/paper1_prereg_v1.yaml`（`p1-nrs-prereg-v1.3.0`，Acceptance Patch，revision hash 见 YAML）
**修订基线：** `fdc78c67a5d6a844b933fce5c9d29561650f1431`
**状态：** REVISION_PENDING_CHATGPT_REVIEW（科学预注册：修改后通过；封印暂缓）
**日期：** 2026-12-09
**证据引用规则：** 引用 W1.7 数值必须同时引用 `docs/W1_7_ERRATA.md`。

---

## English abstract

This revision fixes a P0 inconsistency between the scientific definition of a *relational*
anomaly and the B1/B2 implementations. Three anomaly layers are now formally defined and never
conflated: **marginal** (own history), **conditional-response** (other variables + joint history),
and **relational** (change of the dependency structure against a Fit-only reference). A
conditional-response score is explicitly **not** evidence about relationship structure: a level
shift with an unchanged slope is conditional but not relational. The experiment groups become
A1/A2/A_cap/B1/B2/C1/C2/D/E, and the core RQ2 comparison is **B2 vs A2**, together with B2 vs
A_cap, B2 vs D (relationship destruction) and B2 vs E (random relationship). H2 is split into
four necessary conditions (H2-A, H2-D, H2-E, H2-CAP), each with its own test family. B2 must be
robust to marginal contamination and is diagnosed five ways. If only B1 wins, the conclusion is
"conditional information helps", never "relationship structure helps". No experiment has been
authorised.

---

## 1. 研究主线（本次修订不改方向）

> 多变量时间序列中的正常跨变量关系是否具有**可估计、可重复的稳定性**？当系统发生异常时，
> 正常跨变量关系是否能够提供**区别于单变量数值异常和条件响应异常**的额外检测证据？

两个核心问题：

1. **RQ1（前置）**：正常跨变量关系能否稳定估计？
2. **RQ2（核心）**：关系**结构**变化能否提供独立于单变量异常的检测增量？

研究边界：不预设 Diffusion/Flow/MDN/图网络为必选；不把统计关系称为物理因果；不以 AUROC
排名为唯一目标；不以模型复杂度作为创新依据；不使用合成数据证明真实场景有效性；允许否定性结果。

创新性定位（不得扩大）：

> **正常关系稳定性前提 + 边际/条件响应/关系结构三层证据分解 + 严格负对照与容量匹配的独立增益
> 评估框架。**

---

## 2. 三层异常定义（正式冻结）

本节定义是所有实验组、评分器、消融、论文表述的**唯一**依据。三层只能分别定义，禁止合并为一个
笼统的"关系异常分数"。

### 2.1 边际异常（Marginal anomaly）

只使用目标变量自身历史：

$$
s^{\text{marg}}_{t,j} \;=\; -\log p\!\left(x_{t,j} \mid H_{t,j}\right)
\quad\text{或}\quad
s^{\text{marg}}_{t,j} \;=\; \left| x_{t,j}-\hat\mu_j(H_{t,j}) \right| / \hat\sigma_j(H_{t,j})
$$

其中 $H_{t,j}$ 只含变量 $j$ 的历史。回答：**该变量是否偏离自己的正常行为？**
实现：A1（z-score，Fit 统计量）、A2（单变量 ridge AR 残差，$L=16$）。

### 2.2 条件响应异常（Conditional-response anomaly）

给定其他变量当前值与联合历史：

$$
s^{\text{cond}}_{t,j} \;=\; -\log p\!\left(x_{t,j}\mid x_{t,-j},H_t\right)
\quad\text{或}\quad
s^{\text{cond}}_{t,j} \;=\; \frac{\left|x_{t,j}-\hat\mu_{j\mid -j,t}\right|}{\hat\sigma_{j\mid -j,t}}
$$

回答：**在其他变量当前状态已知时，目标变量的响应是否异常？**
实现：B1（Ridge/VAR 条件残差，输入其他变量 + 联合历史）。

**硬性边界：条件响应异常 ≠ 关系结构异常。** B1 只能称为 Conditional-response，**禁止**称为
Relational anomaly，其增益**禁止**作为关系结构有效的证据。

### 2.3 关系异常（Relational anomaly）

关系**结构**本身相对正常参考结构发生变化：

$$
s^{\text{rel}}_{t} \;=\; d\!\left(\hat G_t,\; G_{\text{ref}}\right)
$$

其中 $G_{\text{ref}}$ 只用 Fit 正常数据建立一次；$\hat G_t$ 用当前因果窗口（RQ2 固定 128 steps）
估计；$d$ 为预注册距离（主：归一化 Frobenius；辅：top-k L1、Jaccard）。回答：**跨变量依赖结构
本身是否变化？**

实现：B2。**B2 不得读取 B1 的残差，也不得读取边际分数**；它只能使用关系结构估计与 $G_{\text{ref}}$
的距离。

### 2.4 三层判别示例（必须写入论文）

以 $X_2 = 2X_1 + \varepsilon$ 为例：

| 异常形式 | 边际异常 | 条件响应异常 | 关系异常 |
|---|---|---|---|
| $X_2 = 2X_1 + 10 + \varepsilon$（平移，斜率不变） | 可能出现 | **明显**（条件残差大） | **不应明显**（结构未变） |
| $X_2 = 5X_1 + \varepsilon$（斜率改变） | 可能不明显 | 可能出现 | **明显**（结构变化） |
| $X_2$ 单点大幅离群 | **明显** | 明显 | 可能明显（污染估计）→ 须由 §5 诊断控制 |

**由此得到实验要求**：B1 与 B2 必须分别报告；RQ2 的结论只能由 B2 的相对表现支持。

---

## 3. 五个研究问题（本次修订后的优先级与分工）

| 编号 | 研究问题 | 优先级 | 允许进入的条件 |
|---|---|---|---|
| **RQ1** | 正常工况下跨变量关系是否稳定、可估计、可重复？ | **核心前置** | 立即（H1） |
| **RQ2** | 关系**结构**是否具有独立于边际异常（及条件响应、容量、随机结构）的增量检测价值？ | **核心** | H1 支持后 |
| RQ3 | 短期与长期关系是否具有互补信息？ | 条件性 | H2 支持后 |
| RQ4 | 中间时间跨度（128）是否提供两端跨度（32/512）无法提供的信息？ | 条件性 | H2 支持后 |
| RQ5 | 概率条件建模是否优于确定性关系违例评分？ | 后续 | 本轮不启动，另行申请 |

**RQ3/RQ4 分工（禁止重叠）：**

* **RQ3 只研究"互补性"**：short(32) / long(512) / short+long；主比较为
  $\Delta AP = AP(32+512) - \max(AP(32), AP(512))$，配对检验、容量匹配。
* **RQ4 只研究"中间跨度的额外价值"**：128 单独、32+512、32+128+512；主比较为
  $\Delta AP = AP(32+128+512) - AP(32+512)$，并对配对 AP 差值直接做 bootstrap 推断，
  **禁止**用两个置信区间是否重叠来判断差异。

---

## 4. 可证伪假设（H1、H2-A/D/E/CAP、H3、H4）

> 编号冻结为候选，须 ChatGPT 复审后最终冻结；不得在看到结果后调整编号、门槛或比较对象。

### H1 — 正常关系估计具有可测稳定性

| 项目 | 内容 |
|---|---|
| 陈述 | ≥3/5 数据集的 Fit 区间 10 个连续块之间，关系矩阵块间一致性显著高于"独立循环移位"零分布 |
| 唯一主指标 | $S_{H1} = \operatorname{Spearman}(\hat G_a, \hat G_b)$（对上三角/有向非对角元）块间均值 |
| 支持 | ≥3/5 数据集：置换 p < 0.05、零分布 q95 < 观测值；置换效应量作描述性报告 |
| 不支持 | ≤2 数据集满足；或仅单一估计器成立（标记"方法依赖"） |
| 无法判定 | 块划分或关系估计不可识别（NOT_IDENTIFIABLE） |
| 负对照 | 循环移位置换（保留各变量自相关，破坏跨变量对齐） |
| 次要指标 | Top-k Jaccard、权重变异、估计器一致性（不得作为主检验） |

**块划分（冻结）**：`edges_i = floor(i * n_fit / 10)`，i=0..10；10 个连续、非重叠、覆盖全部 Fit
行；块边界由 floor 公式唯一确定，n_fit mod 10 的余数行按公式分布在多个块中（**不是**全部归入最后一块，例如 n_fit=103 时块长为 [10,10,10,11,10,10,11,10,10,11]）；平均块长必须落在 [500, 80000]，否则判定
NOT_IDENTIFIABLE（不得事后改块数）。

**循环移位置换（冻结）**：各变量独立循环移位，移位量均匀取 `[block_len, n_fit-block_len]`，
wrap-around；5000 次；种子 2027；p 值 `(1 + #{null ≥ obs}) / (1 + 5000)`；禁止 i.i.d. 打乱。

### H2 — 关系结构具有独立增量检测价值（四个必要条件）

H2 拆为四个**分别报告、不得互相替代**的比较：

| 条件 | 比较 | 检验族 | 作用 |
|---|---|---|---|
| **H2-A** | $B2 > A2$ | F-H2A | 关系结构相对单变量基线的增量 |
| **H2-D** | $B2 > D$ | F-H2D | 真实关系优于**被破坏的**关系结构 |
| **H2-E** | $B2 > E$ | F-H2E | 真实关系优于**随机**关系结构 |
| **H2-CAP** | $B2 > A_{cap}$ | F-H2CAP | 增益不能被模型容量解释 |

**统计口径（冻结）**：

* 主指标：AUPRC-AP（point-wise，无 point-adjust）。
* 统计单位：数据集（5 个），seed 配对（42–46）；每数据集内先算 seed 级配对 ΔAP，再取数据集均值。
* 配对时间块 bootstrap：5000 次；块长按数据集冻结（msl/smap/psm 10，swat 32，wadi 28；来源：
  历史校准分数 ACF 首次 <1/e 的中位数，clamp [10,2000]）。
* 95% 百分位 CI，明确标注"未调整"；p 值来自中心化 bootstrap 零分布。
* 多重比较：每个检验族内对 5 个数据集做 Holm；族间不合并。
* 效应量：**配对 ΔAP + 配对时间块 Bootstrap 95% CI**；跨数据集报告 W/T/L 与方向一致性；数据集层 Cliff's δ 判为 **NOT_ESTIMABLE**（见 `docs/EFFECT_SIZE_AND_PAIRED_UNIT_AUDIT.md`）。
* **不得**把 5 个数据集合并成伪独立大样本；不得只报告合并显著性。

**H2 总体支持规则（全部满足）**：

1. H2-A、H2-D、H2-E、H2-CAP 四项各自达到 ≥3/5 数据集支持门槛；
2. 误报负担未被隐藏（时间分块 FPR、realised FPR 全部报告）；
3. 无测试标签泄漏；
4. 关系估计与比较在该数据集上可识别（identifiability 通过）；
5. 结果在 5 个 seed 上可重复。

**禁止的解释：**

| 观测 | 允许结论 | 禁止结论 |
|---|---|---|
| B2>A2 但 B2≈E | 随机结构可得同等增益 | "关系结构具有独立价值" |
| B2>A2 但 B2≈A_cap | 容量混淆/无法判定 | "关系结构有效" |
| 只有 B1 有增益 | **条件响应信息有效（独立结论）** | "关系结构有效" |
| B2 提升但 FPR 恶化未报告 | 无法判定 | "检测增益" |

### H3 — 短期与长期关系互补

| 项目 | 内容 |
|---|---|
| 陈述 | 在 H2 成立的数据集上，short+long 联合评分的 AP 高于两端中最佳单尺度 |
| 主比较 | $\Delta AP = AP(32\cup512) - \max(AP(32), AP(512))$，配对 bootstrap |
| 支持 | ≥3/5 数据集 ΔAP 的 95% CI 下界 > 0（族内 Holm）且容量匹配 |
| 不支持 | 联合不优于最佳单尺度，或增益可被容量解释 → 保留单尺度 |
| 门禁 | H2 不支持时 H3 降级为探索性分析，不进入正式假设检验 |

### H4 — 中间跨度的额外价值

| 项目 | 内容 |
|---|---|
| 陈述 | 32+128+512 的 AP 高于 32+512；且 128 单独提供两端无法提供的信息 |
| 主比较 | $\Delta AP = AP(32\cup128\cup512) - AP(32\cup512)$，配对 bootstrap（直接对差值推断） |
| 支持 | ≥3/5 数据集 ΔAP CI 下界 > 0；同时报告 128 单独 vs 32+512 |
| 不支持 | 无额外增益 → 保留简单方案，不得以"多尺度更先进"保留 |
| 禁止 | 以置信区间重叠与否判断差异；事后选择最优跨度 |

---

## 5. B2 的边际污染诊断（新增，必须全部执行并报告）

关系矩阵距离可能被边际方差变化、极端点、估计噪声污染。以下五项诊断**写入预注册**，不用于事后
选择方法：

| 诊断 | 内容 | 允许结论 |
|---|---|---|
| D1 标准化前后比较 | 原始变量 vs 边际标准化后的 $s^{rel}$ | 若 B2 增益主要来自尺度变化 → 关系证据不成立 |
| D2 稳健估计器 | R-PC/R-P 与 R-S/R-WINS（winsorized Pearson）对比 | 若仅非稳健估计器成立 → 标记方法依赖 |
| D3 控制边际评分 | 报告 $AP(B2 \mid s^{marg})$（条件排序/残差化分数） | 若 B2 增益可被边际评分完全解释 → H2 不支持 |
| D4 固定边际、破坏关系 | 各变量独立循环移位（保留边际与自相关、破坏跨变量同步） | 作为 H2-D 的一种实现 |
| D5 条件关系分析 | B2 与边际分数的 Pearson/Spearman、偏相关 | 仅作诊断，**不得**用单一相关系数判定独立性 |

**判断原则：** 需要证明的是"关系信息具有不能被边际异常证据完全解释的额外检测价值"，而不是
"B2 与边际分数相关系数为零"。

---

## 6. 实验组体系（A1/A2/A_cap/B1/B2/C1/C2/D/E）

| 组 | 层级 | 定义 | 科学目的 | 允许支持的结论 |
|---|---|---|---|---|
| A1 | marginal | z-score（Fit 统计量） | 简单统计基线 | 仅作描述性对照 |
| **A2** | marginal | 单变量 ridge AR（L=16） | **唯一主要单变量比较对象** | 单变量基线 |
| A_cap | marginal | A2 扩宽至与 B2 参数量匹配（±10%） | 容量匹配 | 排除容量解释 |
| B1 | conditional | 条件响应残差 | 条件信息增量 | **仅**"条件信息有效" |
| **B2** | **relational** | 关系结构与 $G_{ref}$ 距离 | **RQ2 核心** | 关系结构独立增量 |
| C1 | fusion | A2+B1 秩融合（校准集冻结） | 条件信息的融合价值 | 条件融合有效 |
| C2 | fusion | A2+B2 秩融合 | 关系信息的融合价值 | 关系融合有效（须附 B2 单独结果） |
| D | relational 对照 | 关系破坏（列置换/错误边/时间错位/边重排/固定边际破坏） | 排除与关系内容无关的增益 | D 不优于 B2 才可谈关系 |
| E | relational 对照 | 随机关系图，边数与容量匹配 | 排除随机结构与容量 | E 不优于 B2 才可谈关系 |

**公平性规则：**

1. 所有组使用相同数据划分、标签、评价区间、阈值规则（P-CAL）与评价脚本。
2. A2 与 A_cap 记录参数量；B2 与 A_cap 参数量差 ≤10%；B1 单独报告参数量。
3. 所有组都可见全部变量；A2 只对目标变量建模（避免"输入信息量"混淆）。
4. 既有 26 种 Baseline 只作历史性能背景，**不**参与 A 组选择，也不重跑。

---

## 7. RQ2 的核心比较（唯一允许的主结论路径）

$$
\underbrace{B2 \;\text{vs}\; A2}_{\text{H2-A}}
\qquad
\underbrace{B2 \;\text{vs}\; D}_{\text{H2-D}}
\qquad
\underbrace{B2 \;\text{vs}\; E}_{\text{H2-E}}
\qquad
\underbrace{B2 \;\text{vs}\; A_{cap}}_{\text{H2-CAP}}
$$

四项全部通过 + 无隐藏误报负担 + 无泄漏 + 可识别 + seed 可重复，才允许支持 H2。
**仅凭 B2>A2 不得宣称关系结构具有独立价值。**

---

## 8. 门禁与停止条件（冻结）

```
H1 不支持 → 停止关系异常建模；分析不稳定原因；不进入 H2 正式实验
H1 支持   → 允许进入 H2
H2 不支持 → 保留单变量检测；关系结构独立价值不成立；H3/H4 仅探索性；不进入 RQ5
H2 支持   → 允许提交 H3/H4 正式研究申请
H3/H4 不支持 → 保留简单单尺度方案；不叠加无证据支持的模块
RQ5       → 本轮不启动；须另行提交方案
```

**全局停止条件：** 发现测试标签泄漏 → 立即停止并作废结果；协议/数据指纹不一致 → 拒绝运行；
负对照复现主结果 → 停止并复核设计；未获授权 → 不启动训练。

---

## 9. 证据等级与表述纪律（继承勘误 E3）

* E0 无证据 / E1 初步观察 / E2 多项独立证据 / E3 独立复算或多方法验证。
* 四类断言必须分开：**计算正确性 / 统计证据 / 机制解释 / 科学假设验证**。
* 不得因数值被复算就认为科学假设成立。
* 关系异常结论只能来自 B2 的比较链；B1 与边际证据不得替代。

---

## 10. 本轮修订记录（append-only 摘要）

| 项目 | v1.0（PREREG-01） | v1.1（本轮修订） |
|---|---|---|
| 三层定义 | 有文字定义，未冻结数学式与边界 | **数学式冻结 + B1/B2 边界 + 判别示例表** |
| 实验组 | A/B/C/D/E 粗粒度 | **A1/A2/A_cap/B1/B2/C1/C2/D/E** |
| RQ2 核心比较 | B vs A | **B2 vs A2，且必须同时对比 D/E/A_cap** |
| H2 | 单假设 | **拆为 H2-A/D/E/CAP 四个必要条件、四个检验族** |
| RQ3 | 长短期互补 | 保留，主比较显式化 |
| RQ4 | 多跨度比较 | **改为"中间跨度额外价值"，禁止 CI 重叠判定** |
| B2 污染诊断 | 未定义 | **五项诊断冻结** |
| 结论边界 | 未逐项列出 | **允许/禁止结论表** |

## 11. 待 ChatGPT 复审事项

1. 三层数学定义与 B1/B2 边界是否接受。
2. H2 四条件检验族与支持门槛（≥3/5、Holm、CI 下界>0）是否接受。
3. H1 的块划分/置换/唯一主指标是否接受。
4. RQ3/RQ4 分工与"禁止 CI 重叠判定"是否接受。
5. 创新性定位（科学问题 + 评估框架，不主张新架构）是否接受。

---

## 12. v1.2 执行定义修订（PREREG-03，不改变研究方向）

本轮不改变研究问题、三层定义、H2 四条件或 H3/H4 分工，只修正执行定义。

### 12.1 H1 块划分（R1）

`edges_i = floor(i · n_fit / 10), i = 0..10`，`block_i = [edges_i, edges_{i+1})`。
块长度由公式唯一确定；n_fit mod 10 的余数行按公式分布在多个块中，**不是**全部归入最后一块。
例：n_fit = 103 → 块长 [10,10,10,11,10,10,11,10,10,11]，合计 103。
平均块长须在 [500, 80000] 且每块 ≥3 行，否则 H1 判 `NOT_IDENTIFIABLE`。
实现：`src/relationships/stability.py::h1_partition / h1_identifiability`。

### 12.2 Seed 与统计单位（R2）

四类单位严格区分，禁止混用：

| 单位 | 作用 | 本研究中是什么 |
|---|---|---|
| 时间块 | 估计指标差异的不确定性 | 配对 non-overlapping block bootstrap（5000 次目标重采样） |
| Seed | 训练/对照生成随机性 | 确定性组（A1/A2/A_cap/B1/B2/C1/C2）单 seed 42；随机对照（D/E）42–46，取均值并逐 seed 报告 |
| 数据集 | 跨场景验证单位 | 5 个真实数据集；Holm 在数据集层执行 |
| 比较组 | 检验对象 | B2 分别 vs A2 / A_cap / D / E |

**Seed 不是独立统计样本**：确定性结果不得复制成五份"重复"；D/E 的多 seed 只用于稳定性报告，
不进入主检验的样本量。统计单位明确为 dataset；不确定性来自时间块 bootstrap。

### 12.3 事件匹配语义（R3）

命中定义：`event_start <= alarm_start <= event_start + delay_tolerance_steps`（含端点）。
事件开始前的报警不计命中；事件结束后的迟到报警只单独报告，**不计**为成功检出。
匹配算法：最大基数二分匹配，基数相同时最小化总检测延迟；一对一、可追溯。
Event Bootstrap 仅覆盖 Recall，不得宣称 Precision/Delay 区间。
必须报告原始/合并/匹配/未匹配报警段数量与匹配明细（N2）。

### 12.4 FPR 非劣性与联合决策（R4）

AP 仍为主指标；FPR 非劣性是 H2 的额外决策约束，不是替代主指标。
非劣界必须由项目负责人依据应用容忍度在**查看本轮 Test 结果之前**冻结；当前状态
`BLOCKED_PENDING_OWNER_DECISION`。禁止用"差异不显著"证明非劣性。
联合决策：AP 提升且 FPR 非劣 → A（可报告检测增益）；AP 提升但 FPR 不满足 → B（仅排序增益）；
AP 无提升而 FPR 改善 → C（不支持 H2）；两者均无 → D；不可识别 → E（不得视为 PASS）。

### 12.5 A_cap 容量匹配（R5）

容量分四维分别报告：可训练参数量、有效自由度、计算预算、输入信息。
闭式关系估计器（Pearson/Spearman/Partial/Winsorized）**没有可训练参数**，只能做有效自由度、
计算预算与输入信息的匹配；若某 B2 估计器无法建立合理匹配，则 `H2-CAP = NOT_IDENTIFIABLE`。
不得为凑参数量而虚构模型参数。审计：`docs/CAPACITY_MATCHING_AUDIT.md`。

### 12.6 Bootstrap 类型（N1）

明确定义为 **paired non-overlapping block bootstrap**：连续非重叠分块（末块可较短）、
有放回抽取块、标签与两个比较组使用完全相同的时间索引、单类标签的重采样样本作废、
5000 为**目标**重采样次数、有效次数单独报告。实现：`src/evaluation/statistics.py`。

### 12.7 效应量与配对单位（v1.3）

* 数据集层 Cliff's δ **NOT_ESTIMABLE**：每个数据集只有一个确定性配对差；bootstrap 重采样与
  Seed 都不是独立样本，不能用于计算 Cliff's δ；
* 主效应证据：每数据集配对 ΔAP + 配对 Bootstrap 95% CI（未调整）；
* 跨数据集：W/T/L（容差 1e-12 预先冻结）、ΔAP 中位数/范围、方向一致性；
* 不得把 ±1 的 Cliff's δ 解释为强效应。审计：`docs/EFFECT_SIZE_AND_PAIRED_UNIT_AUDIT.md`。
