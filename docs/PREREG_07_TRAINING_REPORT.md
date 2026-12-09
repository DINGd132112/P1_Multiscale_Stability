# PREREG-07 五数据集训练报告（TRAINING REPORT）

**阶段：** P1-NRS-PREREG-07 · W2
**协议：** `p1-nrs-prereg-v1.3.0`，hash `ea2a57f397c72a48b46d0695a7439dd4524d1a175b8aeb5afe3c9628918bf701`
**范围：** Fit/Val/Calib 训练与训练阶段诊断；**Test 未访问**
**日期：** 2026-12-09

---

## 1. 运行清单（五数据集）

| 数据集 | run_id | Fit | Val | Calib | 变量 | 设备 | 训练秒 | GPU 峰值 MB | test_accessed |
|---|---|---:|---:|---:|---:|---|---:|---:|---|
| SWaT | `prereg06_swat_w128__20261209T191214_745523_0002` | 284040 | 94680 | 94680 | 51 | cuda | 27.64 | 1623.6 | false |
| PSM | `prereg06_psm_w128__20261209T191210_801016_0001` | 79489 | 26496 | 26496 | 25 | cuda | 3.68 | 1623.6 | false |
| MSL | `prereg06_msl_w128__20261209T191205_237850_0000` | 34990 | 11663 | 11664 | 55 | cuda | 5.46 | 1623.6 | false |
| SMAP | `prereg06_smap_w128__20261209T214426_111514_0000` | 81110 | 27037 | 27036 | 25 | cuda | 5.48 | 745.8 | false |
| WADI | `prereg06_wadi_w128__20261209T214533_858540_0000` | 470743 | 156914 | 156914 | 127 | cuda | 130.12 | 3921.3 | false |

所有运行：`run_scope=TRAINING_VALIDATION`、`gpu_model=NVIDIA GeForce RTX 5080`、
`protocol_hash=ea2a57f3…`、`experiment_authorisation=NOT_GRANTED`、`G18=BLOCKED`。

## 2. 与前三个数据集的一致性

| 项目 | 状态 |
|---|---|
| 模型组（A1/A2/A_cap/B1/B2/C1/C2） | 一致 |
| 负对照组（D1/D2/D3/D4/D4′/E） | 一致（五 Seed 42–46 真实运行） |
| 多尺度 B2 32/128/512 + H3/H4 秩融合 | 一致 |
| 运行记录字段 | 一致（任务书 §7.2 字段全部存在） |
| 预处理（因果填充 + Fit-only z-score） | 一致（P1 `prepare_dataset`） |
| 切分（60/20/20 于官方 train 内） | 一致（P1 `build_splits`） |
| 大型数组 Git 策略 | 一致（npz 不提交，元数据与指纹提交） |

## 3. WADI 工程修复

WADI 的 127 变量使 `ConditionalResidualScorer` 的完整滞后设计矩阵达到约 7.6 GB（470k×2032），
首次运行在 B1 拟合阶段停滞。修复为**按时间分块的 Gram 累加 + 多右端求解**（数学等价、
内存有界），并加入训练阶段日志；修复后 WADI 训练 130 s 完成，A2/B1 系数与分数均为有限值。
该修复对 SWaT/PSM/MSL/SMAP 的数学结果无影响（同一求解公式），未重训前三数据集。

## 4. 检查点与证据

每个 run 保存 `run.json`、`scores.npz`、`references.npz`、`fit_coefficients.npz`、
`diagnostics.json`、`status.json`。大型 npz 不纳入 Git；`run.json` 与 `diagnostics.json`
已提交，`data_fingerprints.json` / `prereg06_reaudit.json` 记录文件大小与 SHA-256。

## 5. H1（Fit，RQ1）

| 数据集 | status | p | 观测 S_H1 | 零 q95 | block_len | 秒 |
|---|---|---|---:|---:|---:|---:|
| SWaT | OK | 2.0e-4 | 0.5725 | 0.1435 | 28404 | 747.8 |
| PSM | OK | 2.0e-4 | 0.8172 | 0.5857 | 7949 | 114.7 |
| MSL | OK | 2.0e-4 | 0.4705 | 0.2584 | 3499 | 157.9 |
| SMAP | OK | 2.0e-4 | 0.6333 | 0.2237 | 8111 | 119.9 |
| WADI | 并行执行（见 `results/prereg06/h1/`） | — | — | — | — | — |

WADI 的 H1 使用冻结统计量（10 块、5000 次置换、seed 2027、分母 5001、同 RNG shift 表），
因单进程 CPU 预计超过 2 小时，采用**线程池（8 workers）并行执行同一置换表**；shift 表在运行前与串行
RNG 序列逐项核对，结果 JSON 记录 `execution.mode=thread_pool` 与
`shift_table_matches_serial=true`。这是实现并行化，不改变检验定义。

## 6. 结论

五个数据集全部完成同一训练阶段闭环（19 组、多尺度、五 Seed 负对照、完整运行记录），
未重训 SwAT/PSM/MSL，未访问 Test。进入 W3 五数据集汇总与 B2 风险分析。
