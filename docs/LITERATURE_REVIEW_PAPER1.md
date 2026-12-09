# Paper 1 文献综述（LITERATURE REVIEW）

**文档编号：** D5 · `docs/LITERATURE_REVIEW_PAPER1.md`
**阶段：** P1-NRS-PREREG-01
**日期：** 2026-12-09
**核验方式：** 每条文献的题名、作者、年份、来源与 DOI 均通过 **Crossref DOI 解析**或 **OpenAlex 检索**
核验；摘要取自 OpenAlex 摘要索引重建。核验记录：`results/preregistration/literature_verified.json`
（24 条，24 条摘要可得）。**未虚构任何文献、DOI 或实验结论。**

**核验级别标记：**

* **V** — 摘要中可直接核对（方法/结论句来自摘要）；
* **S** — 该领域的常见实验设置（广泛熟知，但本轮**未**逐条核对原文表格）；
* **N** — 摘要未说明，标注"见原文"。

> 本综述用于支撑研究空缺与创新性判断（`docs/PAPER1_RESEARCH_OBJECTIVES.md` §5），不替代论文的
> Related Work 写作。引用格式：作者（年份），题名，来源，DOI。

---

## 1. 调研范围与质量

覆盖任务书要求的十个主题：MVTS 异常检测、关系异常检测、依赖感知异常检测、时变依赖建模、动态图
学习、条件异常检测、多尺度时间序列建模、分布漂移下的正常性建模、基于关系的异常评分、概率条件
密度估计。

文献质量：KDD（3）、AAAI（3）、ICLR（3）、NeurIPS（3）、ICDM（1）、VLDB（5）、TKDE（2）、
ACM CSUR（1）、JAIR（1）、ICML（1）。均为同行评审的顶级会议/期刊或领域内标准来源。

**调研结论先行：** 关系/依赖感知异常检测已有大量工作，但**没有**工作把"正常关系估计本身是否
稳定"作为检测的前提条件来检验，也**没有**工作用匹配容量的随机关系对照来证明"关系信息带来的是
独立于边际与容量的增益"。这正是本论文的科学空缺（§9 逐条对应）。

---

## 2. 主线一：多变量时间序列异常检测（MVTS-AD）

### 2.1 代表性工作

| # | 文献 | 核验级别 | 方法要点（V=摘要） | 与本研究的区别 |
|---|---|---|---|---|
| 1 | Su et al. (2019). *Robust Anomaly Detection for Multivariate Time Series through Stochastic Recurrent Neural Network*. KDD. DOI 10.1145/3292500.3330672 | V | 随机循环网络（VAE 类）建模多变量时序的复杂时间依赖与随机性 | 用重构概率作为异常分数；不检验关系稳定性，不分离边际/关系证据 |
| 2 | Audibert et al. (2020). *USAD: UnSupervised Anomaly Detection on Multivariate Time Series*. KDD. DOI 10.1145/3394486.3403392 | V | 自编码器 + 对抗训练，面向 IT 系统监控的无监督检测 | 无显式关系结构；增益来源不可分解 |
| 3 | Tuli et al. (2022). *TranAD: deep transformer networks for anomaly detection in multivariate time series data*. PVLDB. DOI 10.14778/3514061.3514067 | V | 基于 Transformer 的序列到序列重构/预测，强调快速定位异常 | 关系隐含在注意力中；不检验关系估计稳定性 |
| 4 | Xu et al. (2022). *Anomaly Transformer: Time Series Anomaly Detection with Association Discrepancy*. ICLR. DOI 10.48550/arxiv.2110.02642 | V | 用"关联差异"（association discrepancy）作为可区分准则，兼顾逐点表示与成对关联 | 关联差异是模型内部注意力统计，不是"参考关系结构的违例"；不能分离边际证据 |
| 5 | Yang et al. (2023). *DCdetector: Dual Attention Contrastive Representation Learning for Time Series Anomaly Detection*. KDD. DOI 10.1145/3580305.3599295 | V | 双注意力对比表示学习，避免重构类方法的偏差 | 表示学习层面的对比；无关系结构显式定义 |
| 6 | Darban et al. (2024). *Deep Learning for Time Series Anomaly Detection: A Survey*. ACM CSUR. DOI 10.1145/3691338 | V | 系统梳理深度 TSAD 的方法族、评价与挑战 | 综述指出评价问题，但未系统讨论"关系估计稳定性"前提 |

**评述：** 这一主线的方法大都以**重构误差或预测误差**作为异常分数，极端值由"单点数值偏离"驱动；
多变量关系通常只是模型的内部表示。因此它们**无法回答**"关系信息是否带来独立于边际异常的增益"，
因为分数本身把两者混合了。

---

## 3. 主线二：关系 / 依赖感知异常检测

### 3.1 代表性工作

| # | 文献 | 核验级别 | 方法要点（V） | 关键局限（相对本研究） |
|---|---|---|---|---|
| 7 | Deng & Hooi (2021). *Graph Neural Network-Based Anomaly Detection in Multivariate Time Series*. AAAI. DOI 10.1609/aaai.v35i5.16523 | V | 用图偏差网络学习传感器间关系并据此检测偏差；摘要明确指出目标是"捕获复杂传感器间关系并解释偏离这些关系的异常" | 关系结构由模型学习、随异常分数共同优化；**不检验**学习到的关系在正常区间内是否稳定，也无随机关系负对照 |
| 8 | Zhao et al. (2020). *Multivariate Time-Series Anomaly Detection via Graph Attention Network*. ICDM. DOI 10.1109/icdm50108.2020.00093 | V | 图注意力同时建模时间与变量关系；摘要指出先前方法"未捕获变量间关系" | 关系是模型内部结构；异常分数仍以预测误差为主，边际/关系不可分 |
| 9 | Ma et al. (2023). *A Comprehensive Survey on Graph Anomaly Detection With Deep Learning*. TKDE. DOI 10.1109/tkde.2021.3118815 | V | 综述图异常检测（节点/边/子图）的深度学习进展 | 处理静态图上的异常对象；与本研究的"时间序列中关系结构随时间的偏离"不同 |

### 3.2 关键观察（研究空缺 1 与 2）

1. 这些工作**把关系作为模型内部结构**（图、注意力、消息传递），检测的是"重构/预测/关联偏离"，
   **不是**"参考关系结构本身是否稳定、其变化是否独立于边际证据"。
2. 没有任何一篇（在本轮核验范围内）报告：Fit 内分块关系估计的稳定性、置换零分布对照、随机关系
   （同边数/同容量）负对照。
3. 因此它们的"关系异常"分数无法排除"增益来自更多输入/更大容量/训练流程"的替代解释。

---

## 4. 主线三：时变依赖与图学习

| # | 文献 | 核验级别 | 方法要点 | 与本研究的关系 |
|---|---|---|---|---|
| 10 | Wu et al. (2020). *Connecting the Dots: Multivariate Time Series Forecasting with Graph Neural Networks*. KDD. DOI 10.1145/3394486.3403118 | V | 端到端学习变量间有向图并用于预测 | 证明"学习到的关系图"对预测有用；但用于**预测**而非**关系稳定性/异常归因** |
| 11 | Assaad et al. (2022). *Survey and Evaluation of Causal Discovery Methods for Time Series*. JAIR. DOI 10.1613/jair.1.13428 | V | 综述时序因果发现的概念、模型与算法（含假设） | 提供"关系 ≠ 因果"的边界依据；本研究明确不宣称因果 |

**评述：** 图学习与因果发现文献都强调"估计出的关系依赖假设与样本量"。这与 RQ1 的动机一致：
若关系估计本身不稳定/不可识别，下游"关系异常"结论不可靠。但现有工作很少把这一点做成**前置检验**。

---

## 5. 主线四：条件异常检测

| # | 文献 | 核验级别 | 方法要点 | 与本研究的关系 |
|---|---|---|---|---|
| 12 | Song et al. (2007). *Conditional Anomaly Detection*. TKDE. DOI 10.1109/tkde.2007.1009 | V | 在给定其他属性（条件）下检测异常，解决"混合属性 + 高维"下的异常排序问题 | 是"条件响应异常"概念的经典来源；但它针对静态/混合属性数据，且不区分"关系结构变化"与"条件响应异常" |

**评述：** 条件异常检测提供了本研究"条件响应层"的理论依据，但经典定义没有把"关系结构"作为独立
对象。本研究的 §2 三层定义在此之上把"关系违例"分离出来，这是方法层面的差异点。

---

## 6. 主线五：多尺度建模

| # | 文献 | 核验级别 | 方法要点 | 与本研究的关系 |
|---|---|---|---|---|
| 13 | Wu et al. (2023). *TimesNet: Temporal 2D-Variation Modeling for General Time Series Analysis*. ICLR. DOI 10.48550/arxiv.2210.02186 | V | 把 1D 时序转成 2D 周期张量以建模多尺度时间变化 | 多尺度思想的代表；本研究把"尺度"用于**关系估计跨度**而非表示学习，且要求多跨度增益经容量匹配检验 |
| 14 | Nie et al. (2023). *A Time Series is Worth 64 Words: Long-term Forecasting with Transformers*. ICLR. DOI 10.48550/arxiv.2211.14730 | V | patch 化输入 token + 通道独立设计 | 长程建模的代表；不涉及关系结构 |
| 15 | Zhou et al. (2021). *Informer: Beyond Efficient Transformer for Long Sequence Time-Series Forecasting*. AAAI. DOI 10.1609/aaai.v35i12.17325 | V | 稀疏注意力 + 长序列预测高效化 | 长程依赖建模；不涉及关系估计稳定性 |
| 16 | Liu et al. (2022). *Non-stationary Transformers: Exploring the Stationarity in Time Series Forecasting*. NeurIPS. DOI 10.52202/068431-0718 | V | 用去平稳化 + 再平稳化处理分布随时间变化 | 直接支持"分布漂移是真实且普遍的"这一前提；本研究把它落到**关系结构**与**可识别性**上 |

**评述：** 多尺度/长程建模文献证明"不同时间跨度含不同信息"，但**没有**回答"关系估计的跨度是否
影响异常检测、是否多跨度必要"。这正是 RQ3/RQ4 的空缺。

---

## 7. 主线六：评价协议与基准

| # | 文献 | 核验级别 | 关键结论 | 对本研究的约束 |
|---|---|---|---|---|
| 17 | Paparrizos et al. (2022). *Volume under the Surface: A New Accuracy Evaluation Measure for Time-Series Anomaly Detection*. PVLDB. DOI 10.14778/3551793.3551830 | V | 提出 VUS 以缓解"单阈值/范围敏感"的评价问题 | 支持本研究报告多 FPR 工作点与诊断量，而非单一 AUROC |
| 18 | Kim et al. (2022). *Towards a Rigorous Evaluation of Time-Series Anomaly Detection*. AAAI. DOI 10.1609/aaai.v36i7.20680 | V | 证明 point adjustment 会显著夸大性能，并提出替代评估 | **禁止 point-adjust**（本预注册 §10/§6.3） |
| 19 | Wu & Keogh (2021). *Current Time Series Anomaly Detection Benchmarks are Flawed and are Creating the Illusion of Progress*. TKDE. DOI 10.1109/TKDE.2021.3112126 | V | 指出基准数据与评价存在缺陷，可能制造"进步假象" | 支持强制报告诊断（FPR 分块、ESS、可识别性），并把否定性结果视为可接受结论 |
| 20 | Wenig et al. (2022). *TimeEval: a benchmarking toolkit for time series anomaly detection algorithms*. PVLDB. DOI 10.14778/3554821.3554873 | V | 提供可复现的评测工具与流程 | 本研究的可复现/溯源规范与其精神一致（但自建轻量框架，不引入新依赖） |
| 21 | Qiu et al. (2025). *TAB: Unified Benchmarking of Time Series Anomaly Detection Methods*. PVLDB. DOI 10.14778/3746405.3746407 | V | 统一基准与多方法比较 | 说明基准研究已充分；本论文**不以"刷榜"为目标** |

**评述：** 评价文献一致表明：低 FPR、点调整、单一指标都会制造不可靠结论。这与 W1.7 的发现
（ESS 不足导致 1% 尾部不可识别）互相印证，构成本研究强制报告项的文献依据。

---

## 8. 主线七：概率条件密度建模

| # | 文献 | 核验级别 | 方法要点 | 与本研究的关系 |
|---|---|---|---|---|
| 22 | Rezende & Mohamed (2015). *Variational Inference with Normalizing Flows*. ICML. DOI 10.48550/arxiv.1505.05770 | V | 可逆变换构造灵活后验，精确密度评估 | 为 RQ5 的条件密度候选提供基础；**不作为默认方法** |
| 23 | Durkan et al. (2019). *Neural Spline Flows*. NeurIPS. no DOI | V | 样条耦合变换，提升表达力与可逆性 | 同上，作为 RQ5 候选之一 |
| 24 | Chen et al. (2023). *ImDiffusion: Imputed Diffusion Models for Multivariate Time Series Anomaly Detection*. PVLDB. DOI 10.14778/3632093.3632101 | V | 用扩散模型做插补式异常检测 | 扩散类方法已有；本预注册**不**把 Diffusion 作为默认，仅当 RQ5 证明其解决传统条件模型无法解决的问题时才作为独立方向 |

**评述：** 概率模型能给出条件 NLL/尾部概率，理论上适合"关系违例"的连续评分；但复杂模型也更容易
被容量/训练预算解释。因此 RQ5 被排在 H2 之后，且必须做容量匹配与负对照。

---

## 9. 综合：十个问题的回答（本综述的直接结论）

| 问题 | 结论 | 证据 |
|---|---|---|
| 1. 现有方法主要检测什么？ | 绝大多数检测**逐点/子序列的数值偏离**（重构或预测误差），少数检测**关联差异**（Anomaly Transformer） | §2、§3 |
| 2. 哪些方法真正利用了跨变量关系？ | GDN、MTAD-GAT、MTGNN 等显式建模关系；但关系是模型内部结构，而非被检验对象 | §3、§4 |
| 3. 关系结构是否被动态估计？ | 部分（图学习/动态图），但动态估计的**稳定性**未被检验 | §3、§4 |
| 4. 是否区分边际异常与条件关系异常？ | **基本没有**；分数把两者混合 | §2、§3、§5 |
| 5. 现有工作是否证明关系信息有增量价值？ | 没有以"匹配容量 + 随机关系对照"的方式证明；常见对照是其他检测器，而非随机关系 | §3 |
| 6. 现有研究的不足？ | 稳定性前提缺失、三层证据未分离、负对照不足、评价协议脆弱、漂移下可识别性未报告 | §3–§7 |
| 7. 本研究能形成什么贡献？ | 科学问题（稳定性前提）+ 三层分解与独立增益检验流程 + 可复现预注册框架 | §10 |
| 8. 是否有重复已有核心问题？ | 无：现有关系异常检测不检验关系稳定性，也不做随机关系容量对照 | §3、§4 |
| 9. 创新性是否成立？ | 成立但需收缩为"科学问题 + 评估框架"，不主张新架构 | §10 |
| 10. 若结果是否定的，是否仍有价值？ | 是：否定性结果 + 评估框架是可发表的科学结论，避免"关系=必然有用"的未验证假设 | §10 |

---

## 10. 研究空缺与贡献定位

### 10.1 五个空缺（逐条可检验）

1. **稳定性前提：** 关系异常检测未先检验"正常关系估计是否稳定"。
2. **三层分离：** 边际 / 条件响应 / 关系违例未被显式分离，无法归因。
3. **负对照：** 缺少随机关系（同边数、同容量）与关系破坏对照。
4. **评价：** 低 FPR 可识别性、ESS、时间分块 FPR 未成为强制报告项。
5. **分布漂移下的关系结论：** 漂移会同时改变边际与关系，现有工作很少区分。

### 10.2 贡献声明（与 `PAPER1_RESEARCH_OBJECTIVES.md` §5 一致）

* **科学贡献：** 把"正常关系稳定性"形式化为可检验前提（RQ1/H1），并在 5 个真实数据集上报告。
* **方法贡献：** 三层证据分解 + 独立增益检验（含 D/E 负对照、容量匹配）。
* **工程贡献（次要）：** 预注册协议真源 + 溯源规范 + 可复现框架。
* **创新边界：** 不以"图结构/注意力/多尺度融合/Diffusion"本身声称创新。

---

## 11. 文献卡（逐篇）

> 每卡字段：题名 / 作者（第一作者 et al.）/ 年份 / 来源 / DOI / 方法 / 数据集与基线（核验级别）/
> 主要结论（V=摘要）/ 与本研究关系 / 局限。

**L1 OmniAnomaly** — Su, Y. et al. (2019). *Robust Anomaly Detection for Multivariate Time Series through Stochastic Recurrent Neural Network*. KDD. DOI 10.1145/3292500.3330672.
方法：随机循环网络建模多变量时序的随机性与时间依赖（V）。数据集/基线：S（SMD/SMAP/MSL 等常见设置，未逐条核对）。结论：以重构概率作为异常分数可提升鲁棒性（V）。关系：MVTS-AD 基线来源。局限：分数混合边际与关系；无稳定性检验。

**L2 USAD** — Audibert, J. et al. (2020). *USAD: UnSupervised Anomaly Detection on Multivariate Time Series*. KDD. DOI 10.1145/3394486.3403392.
方法：自编码器对抗训练的无监督检测（V，面向 IT 监控）。数据集/基线：S。结论：对抗训练提升无监督检测（V）。关系：全量 Baseline 中的参考方法之一。局限：无显式关系；增益不可分解。

**L3 TranAD** — Tuli, S. et al. (2022). *TranAD: deep transformer networks for anomaly detection in multivariate time series data*. PVLDB. DOI 10.14778/3514061.3514067.
方法：Transformer 序列重构/预测（V）。数据集/基线：S。结论：在大规模多元时序上高效（V）。关系：基线。局限：关系隐含于注意力；无稳定性前提。

**L4 Anomaly Transformer** — Xu, J. et al. (2022). *Anomaly Transformer: Time Series Anomaly Detection with Association Discrepancy*. ICLR. DOI 10.48550/arxiv.2110.02642.
方法：关联差异（association discrepancy）作为准则（V）。数据集/基线：S。结论：同时利用逐点表示与成对关联可更好区分异常（V）。关系：最接近"关系"的工作之一。局限：关联差异是内部统计，不是参考结构违例；边际/关系不可分。

**L5 DCdetector** — Yang, Y. et al. (2023). *DCdetector: Dual Attention Contrastive Representation Learning for Time Series Anomaly Detection*. KDD. DOI 10.1145/3580305.3599295.
方法：双注意力对比表示（V）。数据集/基线：S。结论：对比表示规避重构偏差（V）。关系：基线。局限：无关系结构定义。

**L6 DL-TSAD Survey** — Darban, Z. Z. et al. (2024). *Deep Learning for Time Series Anomaly Detection: A Survey*. ACM CSUR. DOI 10.1145/3691338.
方法：综述（V）。结论：系统分类与评价问题（V）。关系：定位本研究。局限：未把"关系稳定性"作为独立议题。

**L7 GDN** — Deng, A. & Hooi, B. (2021). *Graph Neural Network-Based Anomaly Detection in Multivariate Time Series*. AAAI. DOI 10.1609/aaai.v35i5.16523.
方法：图偏差网络学习传感器关系并检测偏差（V）。数据集/基线：S（SWaT/WADI/SMAP/MSL 常见）。结论：捕捉传感器间关系并解释偏离关系的异常（V）。关系：最接近"关系异常"的工作。局限：不检验关系估计稳定性；无随机关系对照；关系与分数联合优化。

**L8 MTAD-GAT** — Zhao, H. et al. (2020). *Multivariate Time-Series Anomaly Detection via Graph Attention Network*. ICDM. DOI 10.1109/ICDM50108.2020.00093.
方法：图注意力建模时间+变量关系（V）。数据集/基线：S。结论：捕捉变量间关系有助检测（V）。关系：关系类基线。局限：同 L7。

**L9 Graph AD Survey** — Ma, X. et al. (2023). *A Comprehensive Survey on Graph Anomaly Detection With Deep Learning*. TKDE. DOI 10.1109/TKDE.2021.3118815.
方法：综述（V）。结论：图异常检测的分类与挑战（V）。关系：说明静态图异常与时间序列关系异常的区别。局限：非时序关系稳定性。

**L10 MTGNN** — Wu, Z. et al. (2020). *Connecting the Dots: Multivariate Time Series Forecasting with Graph Neural Networks*. KDD. DOI 10.1145/3394486.3403118.
方法：端到端学习变量图用于预测（V）。数据集/基线：S（交通/电力等）。结论：学习到的关系图提升预测（V）。关系：动态关系估计的依据。局限：面向预测，不涉及异常归因/稳定性。

**L11 Causal Discovery Survey** — Assaad, C. K. et al. (2022). *Survey and Evaluation of Causal Discovery Methods for Time Series*. JAIR. DOI 10.1613/jair.1.13428.
方法：综述（V）。结论：因果发现依赖假设与样本量（V）。关系：本研究"关系≠因果"的边界依据。局限：非异常检测。

**L12 Conditional AD** — Song, X. et al. (2007). *Conditional Anomaly Detection*. TKDE. DOI 10.1109/TKDE.2007.1009.
方法：条件下异常检测（V）。结论：条件化可提升异常排序的相关性（V）。关系：条件响应层的概念来源。局限：静态/混合属性；不区分结构变化。

**L13 TimesNet** — Wu, H. et al. (2023). *TimesNet: Temporal 2D-Variation Modeling for General Time Series Analysis*. ICLR. DOI 10.48550/arxiv.2210.02186.
方法：1D→2D 周期张量建模多尺度（V）。数据集/基线：S。结论：多尺度表示提升多项任务（V）。关系：多尺度思想来源。局限：非关系估计。

**L14 PatchTST** — Nie, Y. et al. (2023). *A Time Series is Worth 64 Words: Long-term Forecasting with Transformers*. ICLR. DOI 10.48550/arxiv.2211.14730.
方法：patch token + 通道独立（V）。结论：长程预测高效（V）。关系：长程建模参考。局限：非异常检测/关系。

**L15 Informer** — Zhou, H. et al. (2021). *Informer: Beyond Efficient Transformer for Long Sequence Time-Series Forecasting*. AAAI. DOI 10.1609/aaai.v35i12.17325.
方法：稀疏注意力长序列预测（V）。结论：长序列预测更高效（V）。关系：长程依赖参考。局限：非异常检测。

**L16 Non-stationary Transformer** — Liu, Y. et al. (2022). *Non-stationary Transformers: Exploring the Stationarity in Time Series Forecasting*. NeurIPS. DOI 10.52202/068431-0718.
方法：去平稳化/再平稳化（V）。结论：分布随时间变化是真实问题（V）。关系：支持漂移前提。局限：非关系稳定性。

**L17 VUS** — Paparrizos, J. et al. (2022). *Volume under the Surface: A New Accuracy Evaluation Measure for Time-Series Anomaly Detection*. PVLDB. DOI 10.14778/3551793.3551830.
方法：VUS 指标（V）。结论：缓解范围/阈值敏感（V）。关系：支持多工作点报告。局限：非关系检测。

**L18 Kim et al.** — Kim, S. et al. (2022). *Towards a Rigorous Evaluation of Time-Series Anomaly Detection*. AAAI. DOI 10.1609/aaai.v36i7.20680.
方法：理论分析 + 替代评估（V）。结论：point adjustment 夸大性能（V）。关系：**禁止 PA** 的依据。局限：非关系检测。

**L19 Wu & Keogh** — Wu, R. & Keogh, E. (2021). *Current Time Series Anomaly Detection Benchmarks are Flawed and are Creating the Illusion of Progress*. TKDE. DOI 10.1109/TKDE.2021.3112126.
方法：基准批判（V）。结论：基准缺陷制造进步假象（V）。关系：支持否定性结果的价值。局限：非关系检测。

**L20 TimeEval** — Wenig, P. et al. (2022). *TimeEval: a benchmarking toolkit for time series anomaly detection algorithms*. PVLDB. DOI 10.14778/3554821.3554873.
方法：评测工具（V）。结论：可复现评测流程（V）。关系：可复现规范参考。局限：非关系检测。

**L21 TAB** — Qiu, X. et al. (2025). *TAB: Unified Benchmarking of Time Series Anomaly Detection Methods*. PVLDB. DOI 10.14778/3746405.3746407.
方法：统一基准（V）。结论：多方法系统比较（V）。关系：说明基准已充分，本研究不刷榜。局限：非关系稳定性。

**L22 Normalizing Flows** — Rezende, D. J. & Mohamed, S. (2015). *Variational Inference with Normalizing Flows*. ICML. DOI 10.48550/arxiv.1505.05770.
方法：可逆变换后验（V）。结论：灵活后验 + 精确密度（V）。关系：RQ5 候选基础。局限：非异常检测。

**L23 Neural Spline Flows** — Durkan, C. et al. (2019). *Neural Spline Flows*. NeurIPS. no DOI（OpenReview）。
方法：样条耦合变换（V）。结论：表达力/可逆性提升（V）。关系：RQ5 候选。局限：同上。

**L24 ImDiffusion** — Chen, Y. et al. (2023). *ImDiffusion: Imputed Diffusion Models for Multivariate Time Series Anomaly Detection*. PVLDB. DOI 10.14778/3632093.3632101.
方法：扩散插补（V）。结论：插补式扩散可提升检测（V）。关系：Diffusion 已被研究；本研究不默认使用。局限：容量/训练成本高，难与轻量关系分数公平比较。

---

## 12. 参考文献（DOI 列表）

1. 10.1145/3292500.3330672 · 2. 10.1145/3394486.3403392 · 3. 10.14778/3514061.3514067 ·
4. 10.48550/arxiv.2110.02642 · 5. 10.1145/3580305.3599295 · 6. 10.1145/3691338 ·
7. 10.1609/aaai.v35i5.16523 · 8. 10.1109/ICDM50108.2020.00093 · 9. 10.1109/TKDE.2021.3118815 ·
10. 10.1145/3394486.3403118 · 11. 10.1613/jair.1.13428 · 12. 10.1109/TKDE.2007.1009 ·
13. 10.48550/arxiv.2210.02186 · 14. 10.48550/arxiv.2211.14730 · 15. 10.1609/aaai.v35i12.17325 ·
16. 10.52202/068431-0718 · 17. 10.14778/3551793.3551830 · 18. 10.1609/aaai.v36i7.20680 ·
19. 10.1109/TKDE.2021.3112126 · 20. 10.14778/3554821.3554873 · 21. 10.14778/3746405.3746407 ·
22. 10.48550/arxiv.1505.05770 · 23. Neural Spline Flows (NeurIPS 2019, no DOI) ·
24. 10.14778/3632093.3632101
