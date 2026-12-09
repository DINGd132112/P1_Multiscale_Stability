# PREREG-08 五数据集正式训练报告（W2）

**任务：** P1-NRS-PREREG-08 · W2（正确 90/10 切分下的五数据集训练）
**分支：** `p1-nrs-prereg-08`
**日期：** 2026-12-10
**切分：** `FB_v1.1_90_10`（Fit 前 90%、Calibration 后 10%、**无 Val**）
**协议：** `p1-nrs-prereg-v1.3.0`，hash `ea2a57f3…`（未修改）
**Test：** 未访问（全部记录 `test_accessed=false`）

---

## 1. 运行清单

| 数据集 | run_id | Fit | Calibration | Val | Test（元数据） | 设备 | 训练秒 |
|---|---|---:|---:|---:|---:|---|---:|
| SWaT | `prereg08_swat_w128__20261210T002614_693281_0000` | 426,060 | 47,340 | 0 | 449,919 | cuda RTX 5080 | 20.257 |
| PSM | `prereg08_psm_w128__20261210T002635_101825_0001` | 119,233 | 13,248 | 0 | 87,841 | cuda RTX 5080 | 2.368 |
| MSL | `prereg08_msl_w128__20261210T002637_566877_0002` | 52,485 | 5,832 | 0 | 73,729 | cuda RTX 5080 | 2.664 |
| SMAP | `prereg08_smap_w128__20261210T002640_345718_0003` | 121,665 | 13,518 | 0 | 427,617 | cuda RTX 5080 | 2.442 |
| WADI | `prereg08_wadi_w128__20261210T002643_329502_0004` | 706,114 | 78,457 | 0 | 172,803 | cuda RTX 5080 | 85.352 |

* 五个 run 的 `git_commit = 1992c79…`（实现提交），`protocol_hash = ea2a57f3…`，
  `split_id = FB_v1.1_90_10`，与协议/实现/缓存三方一致；
* 行数与 PREREG-08 任务书目标、预注册指纹清单完全一致（见 `cache_build.json`，
  `all_targets_ok = true`）；
* 每个 run 记录 `data_sha256.raw` 与 `processed_npz_sha256`，可独立复核。

## 2. 模型组与 Seed

保持冻结定义不变：

* 19 组：A1、A2、A_cap、B1、B2、C1、C2、D1、D2、D3、D4、D4′、E、
  B2_w32 / B2_w128 / B2_w512、H3_joint_32_512、H4_joint_32_512、H4_joint_32_128_512；
* D/E 五真实 Seed **42, 43, 44, 45, 46**（未复制、未补写）；
* 聚合规则不变：先算每 Seed 差值再取五 Seed 均值；Seed 不是独立统计样本；
* 多尺度 32/128/512 与 H3/H4 融合使用 Calibration ECDF 冻结秩融合，不使用 Test、
  不使用异常标签。

## 3. 无 Val 的协议后果（如实记录）

协议没有 development split，因此：

* 训练阶段不产生 Val 评分；`val_rows = 0`、`validation_status =
  NO_DEVELOPMENT_SPLIT_BY_PROTOCOL`；
* 训练阶段诊断（各组分位数、ESS、跨组秩相关）在 **Calibration 正常分数**上计算，
  仅作描述性报告，**不用于模型选择、不用于阈值选择、不构成 H2 证据**；
* 阈值仍按 P-CAL 用 Calibration 分位确定（协议允许的唯一用途），诊断不回流到阈值；
* 这与 PREREG-06/07 的 Val 诊断不同，属于协议修正后的正确行为。

## 4. 数值与设备

* GPU：RTX 5080；B2 批处理评分使用 cuBLAS（窗口内 float64 标准化 + float32 协方差 +
  float64 距离，沿用已冻结实现）；
* A_cap/B1 使用已修复的共享 Gram 分块累加（数学等价，避免 7.6 GB 设计矩阵）；
* 未出现 NaN/Inf 导致的中断；独立复算见 `results/prereg08/recompute_summary.json`
  （GPU/CPU B2 最大绝对差见该文件）。

## 5. B2 负对照风险（训练阶段诊断，非 H2 证据）

在 90/10 Calibration 分数上重新计算 B2 与 D2/D3/D4′/E 的 Spearman 秩相关
（`results/prereg08/b2_diagnostic_summary.json`）：

| 数据集 | B2–D2（错误参考） | B2–D3（时间错位） | B2–D4′（固定边际） | B2–E（随机图） |
|---|---:|---:|---:|---:|
| SWaT | 0.9935 | 0.9598 | 0.0417 | 0.7184 |
| PSM | 0.9933 | 0.8335 | −0.0267 | −0.2083 |
| MSL | 0.9470 | 0.2653 | −0.3341 | 0.9377 |
| SMAP | **−0.8069** | 0.8269 | 0.0928 | **−0.9485** |
| WADI | 0.9959 | 0.9947 | 0.1359 | 0.9315 |

**结论：60/20/20 → 90/10 的修正没有消除 B2 的科学风险。** B2 仍与错误参考/时间错位/随机图
高度相关（SMAP 仍为负相关），D4′ 仍接近 0（MSL −0.33 除外）。这只能由冻结的 H2-D/H2-E
正式 Test 比较裁决；**不得**据此修改 B2、负对照或比较族，也不得把本表包装成 H2 证据。

## 6. 与历史运行的关系

* PREREG-06/07 的 60/20/20 运行与其缓存**完整保留**，标注为历史非正式切分证据；
* 本次 90/10 运行使用新的 `prereg08_` run_id 与新缓存键，不覆盖任何历史文件；
* 历史 430 条满基线未重跑（本来就是 FB v1.1 90/10）。

## 7. 文件

* 运行目录：`results/runs/prereg08_*`（`run.json`、`scores.npz`、`references.npz`、
  `fit_coefficients.npz`、`diagnostics.json`、`status.json`）；
* 缓存：`data/processed/{ds}_{key}.npz|.meta.json`（90/10 新键，旧键保留）；
* 汇总：`results/prereg08/cache_build.json`、`training_summary.json`（由验收脚本汇总）。
