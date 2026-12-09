# PREREG-06 模型实现说明（MODEL IMPLEMENTATION）

**阶段：** P1-NRS-PREREG-06 · W1/W2
**协议：** `p1-nrs-prereg-v1.3.0`（仓库内 hash `ea2a57f3…`；任务书引用的 `1a877df9…` 为上一修订点，差异已登记）
**范围：** Fit 训练/闭式估计、Val/Calib 评分、负对照、容量审计；**不访问 Test**
**日期：** 2026-12-09

---

## 1. 新增代码结构

| 模块 | 作用 |
|---|---|
| `src/training/governance.py` | 训练作用域（`MODEL_DEVELOPMENT`/`TRAINING_VALIDATION`）、Test 隔离视图、run record 断言 |
| `configs/training_scope.yaml` | 本轮训练授权（仅 Fit/Val/Calib、三数据集、`test_access: false`） |
| `src/training/estimators.py` | 关系估计器工厂（R-P / R-S / R-PC / R-RIDGE / R-WINS）与闭式参数/自由度描述 |
| `src/training/gpu_relational.py` | RTX 5080 上的批量滚动关系评分（cuBLAS），float64 窗口标准化保证数值稳定 |
| `src/training/pipeline.py` | Fit→Val/Calib 全流程、A/B/C/D/E 组、多尺度融合、诊断、检查点与 run record |
| `src/training/h1.py` | H1 稳定性（仅 Fit，冻结 5000/2027/5001） |
| `src/training/recompute.py` | 独立复算：GPU vs CPU B2 数值一致性检查 |
| `scripts/run_prereg06_training.py` | 训练入口 |
| `scripts/run_prereg06_h1.py` | H1 入口 |
| `scripts/summarize_prereg06.py` | 结果汇总 |
| `scripts/independently_recompute_prereg06.py` | 独立复算报告 |
| `scripts/verify_prereg06.py` | 验收 gates |

## 2. 组实现

### A 组（marginal）

* **A1**：`ZScoreScorer`，Fit 均值/标准差（2p 参数，闭式）。
* **A2**：`UnivariateARScorer(lags=16, alpha=1.0)`，每变量仅用自身滞后，岭回归闭式解；
  参数 `p×16`。
* **A_cap**：`UnivariateARScorer(lags=32)`，加宽 A2 以覆盖更大输入/自由度；四维容量审计见
  `src/relationships/capacity.py`。B2 的 Pearson 估计器可训练参数为 0，因此容量匹配只能是
  自由度/计算/输入匹配，代码返回 `MATCHED_BY_DOF_AND_COMPUTE_ONLY`，并明确
  "cannot exclude estimator-family differences"；不会虚构参数量。

### B1（conditional-response）

`ConditionalResidualScorer(lags=16, alpha=1.0)`：对每个目标变量，用**所有变量**的滞后块
（`p×16` 维）做岭回归，残差用 Fit 残差尺度标准化，取 nan-safe max。
B1 是条件响应层，**不是**关系层；不得作为 H2 关系结构证据。

### B2（relational，核心）

对每个窗口估计局部关系矩阵 `G_t`，与 Fit 参考 `G_ref` 计算：

\[
S_{rel}(t)=d(G_t,G_{ref})=\frac{\lVert G_t-G_{ref}\rVert_F}{\lVert G_{ref}\rVert_F}
\]

* 参考关系：`PearsonCorrelation` 在完整 Fit 上估计（`G_ref`，无标签）；
* 局部关系：128 步因果尾窗（RQ2 固定 128），窗内 Pearson；
* D/E 与多尺度使用同一评分函数，参考图可替换（错误图/重连图/随机图）；
* GPU 实现：`gpu_relational.relational_scores`，以 `unfold` 构造全部因果窗口，批次
  （默认 2048）送入 GPU；窗口内 float64 均值/标准差标准化后以 float32 cuBLAS 计算相关矩阵，
  距离在 float64 下计算。数值与 CPU 参考实现的差异见 §6。

### 多尺度（RQ3/RQ4）

* B2 在 32、128、512 三个窗口分别评分；
* 组合采用**校准集 ECDF 冻结的等权秩融合**（`EqualRankFusion`），不学习权重：
  * H3 joint = fusion(32, 512)；
  * H4 joint = fusion(32, 128, 512)；对照 fusion(32, 512)；
* RQ2 只用 128 窗口，不与多尺度混用。

### C 组（fusion）

* **C1** = 等权秩融合(A2, B1)，ECDF 在 Calib 上冻结；
* **C2** = 等权秩融合(A2, B2)，ECDF 在 Calib 上冻结；
* 融合不读取标签，不使用 Test；C2 结论必须同时报告 B2 单独结果。

### D / E 负对照

| 组 | 实现 | 保留 | 破坏 | Seed |
|---|---|---|---|---|
| D1 | `column_shuffle_within_blocks`（块内列置换） | 边际分布（近似） | 块内时序、跨变量对齐 | 42–46 |
| D2 | 错误参考图：块置换 Fit 上估计的 `G_wrong` | 边数/权重幅度 | 数据集特定关系结构 | 42–46 |
| D3 | 逐变量小步循环移位（1–7 步） | 边际、自相关 | 跨变量滞后对齐 | 42–46 |
| D4 | `rewired_reference`：边权重重排 | 边数、权重多重集 | 边位置 | 42–46 |
| D4' | `fixed_margin_break_relation(min_shift=window)` | 边际、变量内自相关 | 跨变量同步/滞后依赖 | 42–46 |
| E | `random_reference`：边数/权重分布匹配的随机图 | 边数、权重幅度、维度 | 关系拓扑 | 42–46 |

每个对照记录保留/破坏信息、种子、参考图、参数量（0）、有效自由度 `p(p−1)/2`、
计算预算（GPU 窗口批次）与输入信息（p、window）。五 Seed 的分数序列按 seed 平均仅用于
训练阶段描述；seed 不是独立统计样本。

## 3. 训练/Fit 语义

* 所有组只用 Fit 估计参数/参考结构；Val 用于训练阶段诊断；Calib 只用于阈值与 ECDF 校准；
* 闭式估计器没有梯度训练；"检查点"包含 `G_ref`、D/E 参考图、A2/B1 系数、Val/Calib 分数序列；
* 不使用 Test 标签、不使用 Test 选择窗口/阈值/融合权重。

## 4. 训练阶段评价的定义

冻结数据切分中 **Val 是纯正常段、没有标签**。因此本轮不能计算 AP/AUROC/Precision/Recall/F1
（这些需要 Test 标签，而 Test 未授权）。训练阶段改用**无标签诊断**：

* 分数分布（均值/标准差/分位数、有限值比例）；
* Calib→Val 的 KS 统计量（校准迁移诊断）；
* Calib 阈值（α = 0.001/0.005/0.01/0.02/0.05）在 Val 上的超限率（应接近 α）；
* Calib 分数有效样本量 ESS；
* 组间秩相关（B2 vs A2/D/E 等）；
* 多尺度分数相关。

这是**训练/校准诊断**，不是正式 Test 检测性能；文档中不得表述为 Test 结果。

## 5. 运行记录与检查点

* `results/runs/<run_id>/run.json`：任务书 §12 全部字段（含 `run_scope`、`test_accessed=false`、
  `device`、`gpu_model`、`protocol_hash`、`git_commit`、数据指纹、时间、样本数）；
* `scores.npz`：每组的 Val/Calib 分数序列；
* `references.npz`：`G_ref`、`G_wrong`、`G_rewired`、`G_random`；
* `fit_coefficients.npz`：A2/B1 闭式系数；
* `diagnostics.json`：无标签诊断；
* `results/runs/_index.jsonl`：append-only 运行索引。

## 6. 数值一致性

GPU（float64 窗口标准化 + float32 协方差 + float64 距离）与 CPU `RelationalStructureScorer`
在 MSL Val 前 6000 行（5873 个窗口）上比较：

| 指标 | 值 |
|---|---|
| max abs diff | `1.60e-06` |
| median abs diff | `3.91e-08` |
| p99 abs diff | `4.49e-07` |

阈值 1e-4，独立复算脚本对每个数据集再次执行该检查。

## 7. 未实现/延期

* SMAP/WADI：本地 `data/processed` 无对应文件，本轮不运行（不伪造结果）；
* 完整五 Seed 神经模型：RQ5 延期，本轮无神经网络训练；
* R-PC/R-RIDGE/R-WINS 全量评分：实现已存在，本轮主评分使用 R-P（GPU）；估计器消融在后续
  授权阶段执行；
* 正式 Test/H1–H4 正式检验：未授权，不运行。
