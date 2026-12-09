# Paper 1 实验预注册（EXPERIMENT PREREGISTRATION）— 修订版 v1.3

**文件编号：** D3 · `docs/PAPER1_EXPERIMENT_PREREGISTRATION.md`
**协议真源：** `configs/protocol/paper1_prereg_v1.yaml`
**协议版本：** `p1-nrs-prereg-v1.3.0`（revision hash：见 YAML `protocol.protocol_hash`）
**前置版本：** `p1-nrs-prereg-v1.2.0`（已被本版取代）
**修订基线：** `314d060`（PREREG-04）
**阶段：** P1-NRS-PREREG-05（Acceptance Patch；修订基线 PREREG-04）
**状态：** **REVISION_PENDING_CHATGPT_REVIEW**（科学预注册修改后通过；**封印暂缓**）
**日期：** 2026-12-09

> 本文件是正式实验的唯一预注册依据。任何偏离按 §19 登记。
> **本文件不授权任何训练或实验。** `governance.experiment_authorisation = NOT_GRANTED`。

---

## 0. 本次修订记录（相对 v1.0.0）

| 编号 | 修订 | 原因 |
|---|---|---|
| RV-1 | 三层异常定义数学化并冻结；B1 明确为 conditional，B2 为 relational | ChatGPT 审查指出研究目标与 B1/B2 实现不一致（P0） |
| RV-2 | 实验组改为 A1/A2/A_cap/B1/B2/C1/C2/D/E；RQ2 核心比较改为 B2 vs A2 + D + E + A_cap | 防止用条件响应证据声称关系结构有效 |
| RV-3 | H2 拆为 H2-A/H2-D/H2-E/H2-CAP 四个必要条件与四个检验族 | 独立增量必须同时排除关系破坏、随机结构与容量 |
| RV-4 | H1 块划分、循环移位置换、唯一主指标、不可识别条件全部冻结 | 原表述留有事后调整空间 |
| RV-5 | RQ3 只研究长短互补；RQ4 改为中间跨度额外价值，禁止 CI 重叠判定 | 研究问题分工重叠 |
| RV-6 | 事件级评价接口、配置与测试在正式实验前完成 | 原验收报告将其列为待办，与预注册冲突 |
| RV-7 | 分位数口径审计（430/430 linear）与 B2 窗口固定 128 写入协议 | 执行定义唯一化 |
| RV-8 | Bootstrap 块长按数据集冻结；测试期 ACF 限制写入 | 依赖结构必须预先冻结并披露 |
| RV-9 | 更正"26×5×5"表述为 55×1 + 75×5 = 430 | 历史运行构成审计 |

---

## 1. 研究背景

1. 已完成 W0/W1、全量 Baseline（430 条完整评分）、W1.7（校准迁移诊断）、W1.7-R（五项独立审查，
   状态 B — PASS_WITH_LIMITATIONS）、P1-NRS-PREREG-01（研究目标、文献、设计、预注册、协议真源、
   溯源规范、代码框架）。
2. 已确认（证据等级见 `docs/W1_7_ERRATA.md` E3）：校准迁移失败在 SWaT/PSM/WADI 真实存在（E3）；
   实现错误已排除（E3）；主因是正常分数分布漂移（E2，C+D）；13 条前缀差异为数值容差（E2/E3）；
   430 条运行可追溯（E3）；实际执行协议为 v1.1（E3），但原 eval.yaml 未被代码读取（R5-F1）。
3. 由此得到的硬约束：评价层必须报告时间分块 FPR/ESS/有效尾部点/阈值不确定性/可识别性；溯源层必须
   由代码读取协议并记录协议哈希、数据指纹与 git commit。
4. 本轮修订不改变研究主线，只解决"关系异常定义与 B1/B2 实现不一致"的 P0 问题，并统一协议口径。

---

## 2. 核心研究问题

| RQ | 问题 | 优先级 |
|---|---|---|
| RQ1 | 正常工况下跨变量关系是否稳定、可估计、可重复？ | 核心前置 |
| RQ2 | 关系**结构**是否具有独立于边际异常（及条件响应、容量、随机结构）的增量检测价值？ | **核心** |
| RQ3 | 短期与长期关系是否具有互补信息？ | H2 通过后 |
| RQ4 | 中间跨度（128）是否提供两端（32/512）无法提供的信息？ | H2 通过后 |
| RQ5 | 概率条件建模是否优于确定性关系违例评分？ | 本轮不启动 |

三层定义（marginal / conditional-response / relational）见 §3 与
`docs/PAPER1_RESEARCH_OBJECTIVES.md` §2；本文件不再重复文字定义，只写执行口径。

---

## 3. 三层定义与 B1/B2 边界（执行口径）

| 层 | 评分器 | 输入 | 禁止 |
|---|---|---|---|
| marginal | A1（z-score）、A2（单变量 AR） | 目标变量自身历史 | 读取其他变量 |
| conditional | B1（Ridge/VAR 条件残差） | 其他变量当前值 + 联合历史 | 被称为"关系异常" |
| **relational** | **B2（关系结构与 $G_{ref}$ 距离）** | 仅关系结构估计与参考结构 | 读取 A1/A2/B1 分数或残差 |

**判别规则：** 平移型异常（$X_2=2X_1+10+\varepsilon$）可以是条件响应异常，但**不是**关系异常；
斜率型异常（$X_2=5X_1+\varepsilon$）才是关系异常。B1 的增益**禁止**作为 H2 的证据。

---

## 4. 研究假设（可证伪）

| ID | 陈述 | 支持 | 不支持 | 无法判定 |
|---|---|---|---|---|
| H1 | ≥3/5 数据集 Fit 内 10 块关系估计一致性显著高于循环移位零分布 | 置换 p<0.05 且零分布 q95<观测；置换效应量作描述性报告 | ≤2 数据集或仅单一估计器 | NOT_IDENTIFIABLE |
| H2-A | B2 > A2（≥3/5，Holm 后 p<0.05，未调整 CI 下界>0） | 同左 | 未达门槛 | 无法匹配 |
| H2-D | B2 > D（关系破坏） | 同上 | 同上 | 同上 |
| H2-E | B2 > E（随机关系） | 同上 | 同上 | 同上 |
| H2-CAP | B2 > A_cap（容量匹配） | 同上 | 同上 | 同上 |
| H2（总体） | 四项全部通过 + 无隐藏 FPR 负担 + 无泄漏 + 可识别 + seed 可重复 | 全部满足 | 任一项失败 | 容量无法匹配 |
| H3 | $AP(32\cup512) > \max(AP(32),AP(512))$（≥3/5，CI 下界>0） | 同左 | 不优于最佳单尺度 | H2 未支持（降级） |
| H4 | $AP(32\cup128\cup512) > AP(32\cup512)$（≥3/5，CI 下界>0） | 同左 | 无额外增益 | H2 未支持（降级） |

**H4 推断规则：** 直接对配对 AP 差值做 bootstrap；**禁止以两个置信区间是否重叠来判断差异**，
也禁止事后挑选最优跨度。

**H2 的必要条件不得互相替代。** 仅 B2>A2 不足以支持 H2。

---

## 5. 理论依据

1. 有限样本下关系估计的方差随变量数、自相关、共线性上升；若块间估计不稳定，任何"关系变化"评分
   无法与估计噪声区分（H1 动机）。
2. 条件响应与关系结构对不同异常类型敏感：平移型异常主要改变条件残差，斜率型异常才改变结构
   （H2 的 B1/B2 分离动机）。
3. 随机关系与关系破坏对照可以区分"关系内容"与"流程/容量/输入维度"带来的假增益（H2-D/E 动机）。
4. 低 FPR、点调整、单一指标会制造不可靠结论（文献与 W1.7 证据），因此强制诊断与事件级评价。

**不假设：** 关系信息一定有用；多尺度一定更好；概率模型一定更优。

---

## 6. 模型框架

```
Fit 正常数据 ──> G_ref（R-PC 主 / R-RIDGE 辅；R-S、R-WINS 稳健性）
             └─> A1/A2 单变量统计；A_cap 容量匹配
Calibration ──> 正常分数分布 ──> P-CAL 阈值（linear，5 个 FPR 目标）
Test ──> A1/A2/B1/B2/C1/C2 评分 ──> 冻结阈值 ──> point/event/diagnostics 指标
      └─> D/E 对照（相同流程、破坏/随机关系）
```

* B2 窗口：RQ2 固定 **128 steps**；RQ3/RQ4 使用 32/128/512 网格。
* 融合：秩融合（Calibration ECDF 冻结），不在测试集学习权重。
* 关系距离：主归一化 Frobenius；辅 top-k L1、Jaccard。

---

## 7. 数据集与切分

| 项目 | 规定 |
|---|---|
| 数据集 | MSL、SMAP、PSM、SWaT、WADI（真实公开数据；禁止合成数据替代） |
| 切分 | FB v1.1 90/10：Fit 前 90% 官方训练；Calibration 后 10%；官方 Test |
| 边界 | `results/preregistration/data_fingerprints.json`（SHA-256 指纹 + 行边界） |
| 与 P1 60/20/20 | 严格分离，不混用 |
| 标签 | 仅评价；训练/阈值/关系估计/超参选择不使用 |
| 指纹 | 每次运行必须携带 `data_fingerprint` |

用途约束：Fit=拟合/关系估计；Calibration=**仅**阈值校准；Test=最终评价一次。

---

## 8. 基线方法

| 组 | 角色 | 定义 |
|---|---|---|
| A1 | 简单边际基线 | z-score（Fit 统计量） |
| **A2** | **唯一主要单变量比较对象** | 单变量 ridge AR（L=16） |
| A_cap | 容量匹配 | A2 扩宽至与 B2 参数量 ±10% |
| B1 | 条件响应 | Ridge/VAR 条件残差 |
| B2 | 关系结构 | 关系结构与 $G_{ref}$ 距离 |
| C1/C2 | 融合 | rank fusion（A2+B1 / A2+B2） |
| D/E | 负对照 | 关系破坏 / 随机关系 |
| 历史 26 Baseline | 历史性能背景 | 不重跑、不用于选择 A 组；430 条构成见 §11 |

---

## 9. 消融实验

ABL-1 A1/A2/A_cap；ABL-2 B1 vs B2；ABL-3 R-PC/R-RIDGE/R-S/R-WINS；ABL-4 窗口敏感性；
ABL-5 融合规则；ABL-6 去掉 D/E 的朴素结论。**消融不得用于事后选择主方法。**

---

## 10. 负对照

| 组 | 内容 | 保留/破坏 |
|---|---|---|
| D1 | 块内列置换 | 边际；破坏块内时序与跨变量对齐 |
| D2 | 错误边参考（他数据集） | 边数/权重分布；破坏数据集特定结构 |
| D3 | 单变量时间错位 | 边际/自相关；破坏滞后对齐 |
| D4 | 边权随机重排 | 边数/权重多重集；破坏位置 |
| D4' | **固定边际破坏关系**（循环移位） | 边际与自相关；破坏跨变量同步 |
| E | 随机关系图（边数/容量匹配） | 边数/权重分布/容量；破坏拓扑 |

若 D 或 E 复现 B2 的增益 → H2 不支持。实现：`src/relationships/controls.py`。

---

## 11. 评价指标

**主指标：** AUPRC-AP（无 point-adjust）。
**次指标：** AUROC、event recall/precision、mean detection delay。
**强制诊断：** realised test FPR、时间分块 FPR（10 块）、calibration ESS、effective tail points、
threshold bootstrap CI、threshold gap/SE、score q99 ratio、identifiability flag。

**事件级：** extract → merge（gap≤5）→ 一对一匹配（重叠或 ≤100 steps 延迟）→ recall/precision/
delay → 事件级 bootstrap（5000）。**point_adjust = false**；事件数 <5 仅描述性。

**历史 Baseline 构成更正：** 430 = 55 个 (数据集,确定性检测器) 组合 ×1 seed + 75 个
(数据集,神经/深度检测器) 组合 ×5 seed；不是 26×5×5。审计：`revision_baseline.json`。

**分位数：** 430/430 历史阈值与 `method="linear"` 精确一致（higher 仅 20/430）；Paper 1 只用 linear。

---

## 12. 统计检验

| 项目 | 规定 |
|---|---|
| 主比较 | H2-A/D/E/CAP 四族，B2 分别 vs A2/D/E/A_cap |
| 单位 | 数据集（5）；seed 配对（42–46） |
| bootstrap | 配对时间块，5000 次；块长 10/10/10/32/28 |
| CI | 95% 百分位，**未调整**标注 |
| p 值 | 中心化 bootstrap 零分布；作为次要证据 |
| 多重性 | 每族内 5 数据集 Holm |
| 效应量 | 配对 ΔAP + 配对 Bootstrap 95% CI；跨数据集 W/T/L；Cliff's δ = NOT_ESTIMABLE |
| 禁止 | 合并数据集伪造独立；仅报合并显著性；**用两个置信区间是否重叠判断差异** |

**H1：** 循环移位零分布（5000，种子 2027），p 值 `(1+#{null≥obs})/(1+5000)`。

---

## 13. 超参数选择规则

* Ridge/VAR λ：网格 {0.01,0.1,1.0}，仅按 **Fit 内块间稳定性**选择。
* 窗口/块长：预注册固定；敏感性分析只报告不选择。
* 融合权重：固定（秩平均）；敏感性另报。
* 深度模型（RQ5，本轮不启动）：预注册架构族 + Fit 内留出早停。
* 禁止基于 Test/标签的任何选择。

---

## 14. 随机种子

* 神经模型 42–46；确定性方法 42。
* Bootstrap 种子 2026；循环移位置换 2027；固定边际破坏对照 2028。
* 所有 seed 写入运行记录。

---

## 15. 训练预算

| 项目 | 上限 |
|---|---|
| 每组每 (数据集, seed) | ≤2 GPU 小时（深度模型）；CPU ≤30 分钟 |
| 调参 | 预注册网格，禁止无限搜索 |
| 早停 | Fit 内留出，不用 Calibration/Test |
| 总预算 | 启动申请中列明 |

---

## 16. 计算资源

* 现有环境：Python 3.9.13、PyTorch 2.7.0.dev+cu128、RTX 5080（环境审计 PASS）。
* 不迁移、不重建、不安装大型新依赖。
* 正式实验前重新记录环境快照。

---

## 17. 结果报告模板

```
表 X：数据集 <D>，协议 p1-nrs-prereg-v1.1.0，seed {42..46}
| 组 | AP (95% CI, unadjusted) | AUROC | Event recall | Realised FPR | Block-FPR max | ESS | Tail pts | Identifiable |
| A2 | ... | ... | ... | ... | ... | ... | ... | yes/no |
| B2 | ... | ... | ... | ... | ... | ... | ... | yes/no |
| D  | ... | ... | ... | ... | ... | ... | ... | yes/no |
| E  | ... | ... | ... | ... | ... | ... | ... | yes/no |
对比：B2-A2 / B2-D / B2-E / B2-A_cap 的 ΔAP、未调整 CI、Holm 后 p、W/T/L；Cliff's δ 不适用（NOT_ESTIMABLE）
```

必须报告全部数据集、全部消融、失败/无法判定项；必须给出 protocol_hash 与运行记录路径。

---

## 18. 失败判定条件

| 条件 | 判定 |
|---|---|
| H1 稳定性不高于零分布 | H1 不支持 |
| H2 任一必要条件失败，或 D/E 复现增益 | H2 不支持 |
| B2 与 A_cap 参数差无法 ≤10% | 无法判定（容量） |
| H3/H4 ΔAP CI 下界 ≤0 | 不支持，保留简单方案 |
| identifiability flag = false | 该工作点不可识别 |
| 事件数 <5 | 事件级仅描述 |

---

## 19. 实验停止条件与偏离处理

**停止条件：** H1 不支持 → 停止关系建模；H2 不支持 → 保留单变量，H3/H4 降级，不进入 RQ5；
发现标签泄漏 → 立即停止并作废；协议/数据指纹不一致 → 拒绝运行；未授权 → 不启动。

**偏离处理：** 任何偏离先登记（日期、内容、原因、影响、是否影响主检验）；影响主检验的结果标注
"探索性"；涉及切分/协议 → 提升版本、重新记录 revision hash、重新验证；禁止"先做后补"。

| 日期 | 偏离 | 原因 | 影响 | 处理 |
|---|---|---|---|---|
| — | 尚无（本轮未执行正式实验） | — | — | — |

---

## 20. 复现要求

1. 协议：`validate_protocol.py` 通过（revision hash 一致；封印暂缓）。
2. 数据：`validate_data.py` 通过（指纹一致）。
3. 运行：必需字段齐全（`src/provenance.py`），缺字段拒绝标记完成。
4. 结果文件不可静默覆盖；重算用新 run_id。
5. 环境快照 + 依赖版本。
6. 正式实验阶段提供一键运行脚本（本阶段不实现训练部分）。

---

## 21. 变更记录与待审事项

| 版本 | 日期 | 变更 |
|---|---|---|
| p1-nrs-prereg-v1.0.0 | 2026-12-09 | 初始预注册（PREREG-01） |
| **p1-nrs-prereg-v1.1.0** | **2026-12-09** | **定向修订（RV-1…RV-9）；科学预注册修改后通过；封印暂缓** |
| **p1-nrs-prereg-v1.2.0** | **2026-12-09** | **PREREG-03 执行定义修订（RV-10…RV-16）；仍待 ChatGPT 复审；封印暂缓** |

### RV-10…RV-16（v1.2.0 修订）

| 编号 | 修订 | 位置 |
|---|---|---|
| RV-10 | H1 块划分改为纯 floor 边界公式；明确余数由公式分配，删除"归入最后一块" | 协议 data.window_definition.rq1_block_partition；D1 §12.1；D2 §17.1；代码 h1_partition |
| RV-11 | Seed 与统计单位分离：主单位=数据集；不确定性=时间块 bootstrap；Seed 非独立样本 | 协议 research.seed_and_statistical_unit；D1 §12.2；D2 §17.2 |
| RV-12 | 事件命中窗口改为 `[event_start, event_start+tol]`；事件后报警不计命中；最大基数+最小总延迟匹配 | 协议 evaluation.event_evaluation；`src/evaluation/event_eval.py`；测试 |
| RV-13 | 新增 FPR 非劣性框架与 A–E 联合决策；界值待负责人冻结（`BLOCKED_PENDING_OWNER_DECISION`） | 协议 evaluation.fpr_non_inferiority；D1 §12.4；D2 §17.4；`noninferiority.py` |
| RV-14 | A_cap 容量匹配拆为四维；闭式估计器仅做自由度/计算/输入匹配；不可匹配时 H2-CAP = NOT_IDENTIFIABLE | 协议 research.groups_capacity；`capacity.py`；`CAPACITY_MATCHING_AUDIT.md` |
| RV-15 | Bootstrap 类型明确为 paired non-overlapping block bootstrap；目标次数与有效次数分开 | 协议 research.statistics.bootstrap_*；`statistics.py::bootstrap_contract` |
| RV-16 | 事件报告必须给出原始/合并/匹配/未匹配计数与明细（N2） | 协议 evaluation.event_evaluation.required_*；`event_metrics` |

**待 ChatGPT 复审：**
1. 三层定义与 B1/B2 边界（v1.1 已修订）；
2. H2 四条件与四个检验族（v1.1 已修订）；
3. H1 块划分/置换/唯一主指标（v1.2 修正块划分公式）；
4. RQ3/RQ4 分工与禁止 CI 重叠判定（v1.1 已修订）；
5. 事件级评价配置、命中窗口与匹配算法（v1.2 修订）；
6. Seed 与统计单位设计（v1.2 新增）；
7. FPR 非劣性框架与联合决策（v1.2 新增，界值待负责人）；
8. A_cap 四维容量匹配（v1.2 新增）；
9. 协议是否可以进入最终封印（当前 `seal_status = DEFERRED_PENDING_REVIEW`）。

**本轮不授权任何正式实验**：`governance.experiment_authorisation = NOT_GRANTED`。
FPR 非劣界未冻结前，H2 总体判定状态为 `BLOCKED_PENDING_OWNER_DECISION`。

### RV-17…RV-23（v1.3.0，PREREG-04）

| 编号 | 修订 | 位置 |
|---|---|---|
| RV-17 | H1 循环移位：5000/2027 默认、移位范围 `[block_len, n_fit-block_len]` 两端包含、`n_fit<=2*block_len` 拒绝、运行记录字段 | 协议 `rq1_circular_shift`；`stability.py`；`test_h1_circular_shift_protocol.py` |
| RV-18 | FPR 非劣性改为单侧配对时间块 Bootstrap 上界（alpha=0.05）；margin 仍为 null | 协议 `fpr_non_inferiority.statistical_test`；`noninferiority.py`；`test_noninferiority_bootstrap.py` |
| RV-19 | D/E 五 Seed：先逐 seed 计算 AP 差值再取平均；Bootstrap 同一索引作用于全部 seed | 协议 `seed_aggregation`；`statistics.py`；`test_seed_aggregation.py` |
| RV-20 | Cliff's δ 在数据集层判 NOT_ESTIMABLE；效应报告改为 ΔAP + CI + W/T/L + 方向一致性 | 协议 `effect_size_policy`；`EFFECT_SIZE_AND_PAIRED_UNIT_AUDIT.md`；`test_effect_size_statistics.py` |
| RV-21 | 核心文档正文同步 v1.3 定义（不再只追加修订记录） | D2 §18、D3 §21 |
| RV-22 | 协议版本 v1.2.0 → v1.3.0，新 hash；v1.1.0/v1.2.0 历史 hash 均保留 | 协议 `protocol.*`；`.retired` 文件 |
| RV-23 | 语义一致性矩阵 S01–S17 + G28–G35 验收 | `PREREG_04_SEMANTIC_CONSISTENCY_AUDIT.md`；`verify_preregistration_04.py` |

**H1 分块公式（v1.3 冻结）：** `edges_i = floor(i·n_fit/10)`，`block_i = [edges_i, edges_{i+1})`，
10 块全覆盖不重叠（n_fit=103 → [10,10,10,11,10,10,11,10,10,11]）。

**最终状态（v1.3.0）：** `REVISION_COMPLETE_PENDING_OWNER_DECISION_AND_CHATGPT_REVIEW`
（G18 FPR 非劣界仍 BLOCKED；封印仍暂缓；授权仍 NOT_GRANTED）。
