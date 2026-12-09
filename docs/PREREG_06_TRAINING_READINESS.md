# PREREG-06 训练就绪审计（TRAINING READINESS）

**阶段：** P1-NRS-PREREG-06 · W0
**分支：** `p1-nrs-model-training-06`
**基线 HEAD：** `0f0497df09f2dee8cc49b4b10533d5b80c03a531`（PREREG-05 R1 后的专用分支提交）
**日期：** 2026-12-09
**范围：** 仅 Fit/Val/Calib 训练与训练阶段验证；正式 Test 与 H1–H4 正式检验不在本轮授权范围

---

## 1. 环境确认

| 项目 | 实测值 |
|---|---|
| 项目目录 | `D:/第三篇论文/P1_Multiscale_Stability` |
| HEAD | `0f0497d`（干净） |
| Git 分支（执行前） | `p1-nrs-acceptance-patch-05` |
| 本轮分支 | `p1-nrs-model-training-06`（从基线建立） |
| GPU | NVIDIA GeForce RTX 5080，16303 MiB |
| 驱动 | 576.88 |
| Python | 3.9.13 |
| PyTorch | 2.7.0.dev20250227+cu128 |
| CUDA | 12.8（`torch.cuda.is_available() == True`） |
| CPU 核数 | 20 |

## 2. 数据确认

本地已就绪（`data/processed`，含 meta 与指纹）：

| 数据集 | 缓存文件 | Fit | Val | Calib | 变量数 |
|---|---|---|---:|---:|---:|---:|
| SWaT | `swat_a2d8c9a8b82f5c30.npz` | 284040 | 94680 | 94680 | 51 |
| PSM | `psm_ef3e2792770c575e.npz` | 79489 | 26496 | 26496 | 25 |
| MSL | `msl_7c067433b93ef5b9.npz` | 34990 | 11663 | 11664 | 55 |

SMAP/WADI 的第二阶段文件不在本地 `data/processed` 中，本轮不运行；不得把三数据集结论表述为五数据集泛化。

切分来自冻结实现 `src/data/splits.py::build_splits`（60/20/20 于 warm-up 后的官方 train 内），
Val 为纯正常段、无标签；Calib 用于阈值/ECDF 校准。

## 3. 协议状态

| 项目 | 值 |
|---|---|
| 协议版本 | `p1-nrs-prereg-v1.3.0` |
| 仓库内 revision hash | `ea2a57f397c72a48b46d0695a7439dd4524d1a175b8aeb5afe3c9628918bf701` |
| 任务书引用的 hash | `1a877df9993a67f73f0478ace93876c58a4a53f4be098f492f355ba65e4e55e6` |
| 差异说明 | `0f0497d`（"Record H1 lock regression acceptance evidence" / 前序 `15fa498`）在 PREREG-05 分支上对协议做了进一步锁定并重算 hash；仓库内 YAML 与 `revision.sha256` 一致（`load_protocol(verify=True)` 通过）。本轮以**仓库内实际协议**为准，并在此登记该差异。 |
| seal_status | `DEFERRED_PENDING_REVIEW` |
| experiment_authorisation | `NOT_GRANTED` |
| G18 | `BLOCKED_PENDING_OWNER_DECISION`（margin=null） |
| final_freeze.json | 外部文件保留现状；记录于 `docs/PREREG_06_FINAL_FREEZE_DECISION.md` |

## 4. 训练授权作用域（新增）

`configs/training_scope.yaml` + `src/training/governance.py`：

* 允许：`MODEL_DEVELOPMENT`、`TRAINING_VALIDATION`；仅 `swat/psm/msl`、仅 `fit/val/calib`；
* 禁止：`FORMAL_EXPERIMENT`；`test_access: false`；
* `training_view()` 只暴露 `X_fit/X_val/X_calib`，不包含 `X_test/y_test`；
* `request_test_data()` 直接抛 `TestAccessForbidden`；
* 每条 run record 必须 `run_scope ∈ {MODEL_DEVELOPMENT, TRAINING_VALIDATION}`、
  `test_accessed=false`、`experiment_authorisation=NOT_GRANTED`，由 `assert_run_is_training_only` 程序校验；
* 协议中的 `governance.experiment_authorisation` **未修改**。

## 5. 模型与训练接口

| 组 | 实现 | 训练/Fit 方式 | 设备 |
|---|---|---|---|
| A1 | `ZScoreScorer` | Fit 均值/标准差（闭式） | CPU |
| A2 | `UnivariateARScorer`（lags=16） | 岭回归闭式解（仅 Fit） | CPU |
| A_cap | `UnivariateARScorer`（lags=32，加宽） | 闭式；容量按四维报告 | CPU |
| B1 | `ConditionalResidualScorer`（lags=16） | 联合滞后岭回归闭式解 | CPU |
| B2 | `RelationalStructureScorer` / GPU 批处理 | Fit 参考关系 `G_ref`（Pearson） | **CUDA** |
| C1/C2 | `EqualRankFusion`（Calib ECDF 冻结） | 无标签、无 Test 调参 | CPU |
| D1/D2/D3/D4/D4' | 关系破坏负对照（`controls.py` + 参考图替换） | 五 Seed 42–46 | **CUDA** |
| E | 随机关系图（边数/权重匹配） | 五 Seed 42–46 | **CUDA** |
| 多尺度 | B2 @ 32/128/512 + 秩融合组合 | 与 B2 相同 | **CUDA** |

闭式估计器没有梯度训练；B2/D/E 的滚动关系估计在 RTX 5080 上以 cuBLAS 批处理完成，
检查点保存 `G_ref`、D/E 参考图、A2/B1 系数与 Val/Calib 分数序列。

## 6. 数字精度校验

GPU 关系评分（float64 窗口标准化 + float32 协方差 + float64 距离）与 CPU 参考实现
（`RelationalStructureScorer`）在 MSL Val 前 6000 行上的差异：

| 指标 | 数值 |
|---|---|
| 比较窗口数 | 5873 |
| max abs diff | `1.60e-06` |
| median abs diff | `3.91e-08` |
| p99 abs diff | `4.49e-07` |

满足训练阶段数值一致性要求（阈值 1e-4）。

## 7. Test 隔离机制

* 数据视图不包含 Test 数组；
* 训练脚本无 Test 路径参数；
* 每条运行记录 `test_accessed=false` 且由治理函数断言；
* 验收脚本统计 `results/runs` 中所有记录，任何 `test_accessed!=false` 即 FAIL；
* 正式 Test 评价、H1–H4 正式检验、FPR 非劣性判定仍保持未授权。

## 8. 运行记录字段

`src/training/pipeline.py` 的 run record 已包含任务书 §12 要求的全部字段：`run_id`、`run_scope`、
`dataset`、`model`、`experiment_group`、`seed`、`protocol_version`、`protocol_hash`、`git_commit`、
`data_fingerprint`、`config_hash`、`start_time`、`end_time`、`device`、`gpu_model`、`cuda_version`、
`train_samples`、`val_samples`、`calib_samples`、`test_accessed`、`training_status`、
`validation_status`、`val_metrics`、`checkpoint_path`、`groups`。

## 9. W0 结论

**PASS**：GPU、数据、协议、治理作用域、训练接口与 Test 隔离均确认；进入 W1（模型实现与训练）。
