# PREREG-06 训练报告（TRAINING REPORT）

**阶段：** P1-NRS-PREREG-06 · W3
**分支：** `p1-nrs-model-training-06`
**协议：** `p1-nrs-prereg-v1.3.0`（仓库 hash `ea2a57f3…`）
**训练范围：** Fit 训练 / Val 诊断 / Calib 校准；**Test 未访问**（`test_accessed=false`）
**日期：** 2026-12-09

---

## 1. 执行摘要

| 项目 | 结果 |
|---|---|
| 训练运行数 | 3（SWaT / PSM / MSL，每数据集一个 stage-1 run） |
| 设备 | **NVIDIA RTX 5080（CUDA 12.8, PyTorch 2.7 cu128）** |
| 运行方式 | 闭式 Fit（无梯度训练）+ GPU cuBLAS 批量关系评分 |
| 组覆盖 | A1、A2、A_cap、B1、B2、C1、C2、D1、D2、D3、D4、D4′、E |
| 多尺度 | B2 @ 32 / 128 / 512；H3/H4 秩融合组合 |
| D/E Seed | 42–46 全部运行（未复制 seed 42） |
| Test 访问 | **0 次** |
| 正式 H1–H4 假设检验 | 未运行（仅 H1 在 Fit 上做 RQ1 稳定性检验） |
| 独立复算 | 3/3 PASS（GPU vs CPU max abs diff ≤ 8.1e-7） |
| 运行记录 | 完整（见 `results/runs/<run_id>/run.json`） |

## 2. 运行清单

| 数据集 | run_id | Fit | Val | Calib | 变量 | 训练秒 | GPU 峰值 MB |
|---|---|---:|---:|---:|---:|---:|---:|
| MSL | `prereg06_msl_w128__20261209T191205_237850_0000` | 34990 | 11663 | 11664 | 55 | 5.46 | 见 run.json |
| PSM | `prereg06_psm_w128__20261209T191210_801016_0001` | 79489 | 26496 | 26496 | 25 | 3.68 | 见 run.json |
| SWaT | `prereg06_swat_w128__20261209T191214_745523_0002` | 284040 | 94680 | 94680 | 51 | 27.64 | 见 run.json |

所有记录：`run_scope=TRAINING_VALIDATION`、`device=cuda`、`gpu_model=NVIDIA GeForce RTX 5080`、
`test_accessed=false`、`experiment_authorisation=NOT_GRANTED`、`G18=BLOCKED_PENDING_OWNER_DECISION`。

## 3. Fit 与检查点

每个运行保存：

* `references.npz`：`G_ref`（Pearson Fit 参考关系）、`G_wrong`（块置换 Fit 参考）、
  `G_rewired`（边重连参考）、`G_random`（随机图参考）；
* `fit_coefficients.npz`：A2、B1 闭式系数；
* `scores.npz`：所有 19 个组在 Val 与 Calib 上的分数序列；
* `diagnostics.json`：每个组的无标签诊断；
* `run.json` / `status.json`：运行溯源与隔离断言。

参考图规模：MSL 55 变量、SWaT 51、PSM 25；非零边数记录于 run.json 的 `n_edges_ref`。

## 4. 训练质量检查

| 检查 | 结果 |
|---|---|
| loss/梯度有限 | 闭式模型无梯度；所有系数与分数均为有限值（除窗口 warm-up 的 NaN） |
| NaN/Inf | 分数序列中仅 window−1 个 warm-up NaN；无运行崩溃 |
| 数据泄漏 | 训练视图不含 Test；`X_val/X_calib` 仅来自官方 train 的冻结切分 |
| 未来信息 | 滚动窗口为因果尾窗 `[t-w+1, t]`；未使用未来行 |
| 数值退化 | A1 的 KS 偏高（Val/Calib 分布漂移）；B2 分数有限 |
| 可复现性 | 相同 Seed 与配置可复现（B2 GPU 与 CPU 交叉验证 ≤ 8e-7） |

## 5. 训练阶段诊断（摘要）

完整表格见 `results/prereg06/summary_tables.md`。关键点：

1. **A2 与 B1 不再是同一模型**：修复前的 A2 设计矩阵误用了全变量滞后（与 B1 完全相同）；
   修复为严格自身滞后后，SWaT Val 均值 A2=3.157、B1=3.266，PSM A2=2.517、B1=2.555，
   MSL A2=1.546、B1=1.729。
2. **B2 分数分布**：SWaT 均值 1.079、PSM 0.784、MSL 1.167；KS(Calib, Val) 分别为
   0.035 / 0.082 / 0.344。
3. **D/E 负对照**：
   * D4′（固定边际、循环移位破坏关系）与 B2 的秩相关接近 0（SWaT 0.005、PSM −0.032、
     MSL 0.077）——固定边际破坏确实改变了评分；
   * D2（错误参考图）与 B2 秩相关 0.995/0.982/0.851，D3（时间错位）0.961/0.844/0.521，
     E（随机图）0.738/0.246/0.781——说明当前 B2 分数在很大程度上跟踪窗口协方差的
     幅度/尺度，而不仅是"与正确参考结构的方向偏差"；这是训练阶段发现的关键风险，
     必须在正式 H2 前用 Test 阶段的四族比较检验（当前未授权）。
4. **多尺度**：32/128/512 的 Val 均值接近；H3/H4 秩融合的 KS 与单尺度同量级，
   尚无标签，无法判断互补性或增量价值。
5. **校准迁移**：A1 的 KS 最高（0.507–0.660），A2/B1 中等，B2 在 MSL 最高（0.344）——
   W1.7 已记录的校准迁移问题在训练阶段仍然存在，Calib 阈值外推到 Val 的 α=0.01 超限率
   在 0.0003–0.0276 之间（不等于 0.01），支持"阈值迁移需在正式 Test 前谨慎处理"。

## 5.1 H1 稳定性（Fit，RQ1）

三数据集 H1 均完成（5000 次置换、seed 2027、分母 5001、0 失败）：

| 数据集 | p | 观测 S_H1 | 零分布 q95 | block_len | 秒 |
|---|---|---|---|---|---|
| SWaT | 2.0e-4 | 0.5725 | 0.1435 | 28404 | 747.8 |
| PSM | 2.0e-4 | 0.8172 | 0.5857 | 7949 | 114.7 |
| MSL | 2.0e-4 | 0.4705 | 0.2584 | 3499 | 157.9 |

三数据集均显著支持 Fit 内跨变量关系的时间稳定性（RQ1）；这不涉及 Test，也不是 H2–H4 证据。

## 6. 训练阶段指标的限制

冻结切分中 Val 为纯正常段，**没有标签**；标签只存在于官方 Test，而 Test 未授权。
因此本轮**不能**报告 AP/AUROC/Precision/Recall/F1/事件召回等有监督指标；这不属于实现失败，
而是授权边界。任何把这些诊断数值解释为"检测性能"的表述都是错误的。

## 7. 运行失败与修复记录

| 事件 | 处理 |
|---|---|
| A_cap 在 SWaT 上 Gram 矩阵按目标重复计算（51×），训练挂起 | 改为共享 Gram + 一次多右端求解；数学等价，速度大幅提升 |
| A2 的"自身滞后"设计实际使用全变量滞后，导致 A2≡B1 | 修正为逐变量自身滞后设计（真正的 marginal）；重跑三数据集 |
| 早期 GPU 评分在含离群值的窗口上 float32 误差偏大（median 8e-3） | 改为窗口内 float64 均值/标准差标准化，再 float32 协方差；GPU vs CPU max diff 降至 1.6e-6 |
| D/E 聚合对 warm-up 全 NaN 列产生 `nanmean` 警告 | 仅抑制警告，不改变数值 |

## 8. 结论

Stage-1 训练闭环在 SWaT、PSM、MSL 上完成：Fit 估计、Val/Calib 评分、19 个组、
五 Seed 负对照、多尺度融合、检查点与完整运行记录均产生；Test 隔离与治理状态保持不变。
训练阶段发现的两个实质风险（A2 设计错误已修复；B2 对参考结构的特异性不足）写入
`docs/PREREG_06_FAILURE_ANALYSIS.md`，正式 H2 判定必须等待 Test 授权与 G18 负责人决定。
