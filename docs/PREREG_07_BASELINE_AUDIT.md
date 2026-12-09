# PREREG-07 基线审计（BASELINE AUDIT）

**阶段：** P1-NRS-PREREG-07 · W0
**分支：** `p1-nrs-prereg-07`（从 PREREG-06 的 `5aa4624` 建立）
**日期：** 2026-12-09
**原则：** 只审计，不重训、不覆盖 PREREG-06 结果

---

## 1. Git 与工作区

| 项目 | 值 |
|---|---|
| PREREG-06 最终提交 | `5aa4624`（`docs: PREREG-06 training report, results and acceptance evidence`） |
| 本轮分支 | `p1-nrs-prereg-07`（已创建） |
| 建立时工作区 | 干净 |
| 历史提交 | 保留（`8a02db8`、`5aa4624`、`0f0497d` 等） |

## 2. 环境

| 项目 | 值 |
|---|---|
| Python | 3.9.13（Anaconda） |
| PyTorch | 2.7.0.dev20250227+cu128 |
| CUDA | 12.8（`torch.cuda.is_available() == True`） |
| GPU | NVIDIA GeForce RTX 5080，16303 MiB |
| CPU | 20 核 |
| `pip check` | 报告多项共享环境冲突（`tsb-ad` 缺 arch/hurst/stumpy/tslearn、scikit-learn 1.0.2 低于 tsb-ad 要求、numpy 1.26.4 与 numba 0.55.1 冲突、spyder/pyqt 冲突等）。**仅记录，不修复**：这些依赖与 P1 训练路径无直接关系，升级会破坏其他项目环境。 |

## 3. PREREG-06 结果复核（只读）

`results/prereg07/prereg06_reaudit.json` 记录了每个既有运行的 `run.json`、`diagnostics.json`、
`scores.npz`、`references.npz`、`fit_coefficients.npz` 的存在性、大小与 SHA-256。

复核结论：

| 检查 | 结果 |
|---|---|
| 数据集 | SWaT、PSM、MSL 三个原始运行完整保留（W2 新增 SMAP；WADI 在 W2 补齐） |
| 设备 | 所有运行 `device=cuda`、`gpu_model=NVIDIA GeForce RTX 5080` |
| Test 访问 | 所有运行 `test_accessed=false` |
| 运行范围 | 所有运行 `run_scope=TRAINING_VALIDATION` |
| 运行文件 | `run.json`、`diagnostics.json`、`scores.npz`、`references.npz`、`fit_coefficients.npz` 均存在且可读 |
| 协议 hash | 既有运行均记录 `protocol_hash=ea2a57f3…`（当前仓库协议） |
| PREREG-06 文档 | 7 份文档全部存在 |
| PREREG-06 验收 | `acceptance.json` 状态为 `TRAINING_STAGE1_COMPLETE_PENDING_CHATGPT_REVIEW`，G60–G70 全部 PASS |

**未重新训练** SWaT/PSM/MSL，未覆盖任何历史分数或运行记录。

## 4. 依赖与数据接口

| 项目 | 状态 |
|---|---|
| 训练入口 | `scripts/run_prereg06_training.py`（复用） |
| H1 入口 | `scripts/run_prereg06_h1.py`（复用） |
| 数据加载 | `src/data/dataset.py::prepare_dataset`（复用） |
| 数据规格 | 原仅注册 3 数据集；W1 新增 SMAP/WADI 规格（见 `PREREG_07_DATA_RECOVERY.md`） |
| 大型 NPZ | 未纳入 Git；由 `results/runs/*/run.json` 与指纹文件追溯 |

## 5. W0 结论

**PASS。** PREREG-06 的历史训练结果、检查点、文档与验收证据完整保留；环境可复现；
共享环境依赖冲突已记录且不影响本轮；进入 W1 数据恢复。
