# PREREG-08 切分实现修复（W1.3 / W1.5）

**任务：** P1-NRS-PREREG-08 · W1.3（协议驱动的切分实现）与 W1.5（G89 升级为正式执行门）
**分支：** `p1-nrs-prereg-08`
**负责人决定：** `APPROVED_OPTION_A`（保留 FB v1.1 90/10，不改协议 YAML/hash），2026-12-10
**日期：** 2026-12-10
**性质：** 代码实现 + 执行门升级；不修改模型、负对照、比较族、H1 统计量；不读取 Test。

---

## 1. 修改前的状态（问题）

* 协议真源声明 `FB_v1.1_90_10`（Fit 90% / Calibration 10% / 无 Val）；
* `src/data/splits.py::build_splits` 与 `src/data/dataset.py::prepare_dataset` 默认 60/20/20；
* 训练/H1 入口调用 `prepare_dataset(dataset, verbose=False)`，不传切分参数；
* `build_splits` 强制 `0 < val_frac < 1`，**无法表达**协议的“无 Val”布局；
* 缓存键虽含 `fit_frac/val_frac`，但默认值来自代码而非协议。

## 2. 修改内容（唯一协议源驱动）

### 2.1 `src/protocol.py`

新增：

* `PROTOCOL_SPLIT_REGISTRY = {"FB_v1.1_90_10": {fit 0.90, calibration 0.10, development 0.00}}`；
* `protocol_split(doc=None, verify_text=True)`：从协议 YAML 的 `data.split_definition` 读取
  `name`，必须命中冻结登记表；并校验 `fit_definition` 文本包含 `0.9`、`calibration_definition`
  非空、比例和为 1；返回
  `{split_id, fit_fraction, calibration_fraction, development_fraction, protocol_version,
  protocol_hash, source, test_definition, mixing_policy}`；
* 未登记的 split id / 历史非 Paper 1 split id 一律 `ProtocolError`，**不静默回退**。

协议 YAML 与 hash **未修改**（仍为 v1.3.0 / `ea2a57f3…`）。

### 2.2 `src/data/splits.py`

* `SplitIndices` 增加 `split_id / fit_fraction / development_fraction / calibration_fraction`
  字段（带默认值，向后兼容），`as_dict()` 在协议切分下记录这些字段与 `"fit <= val <= calib"` 语义；
* 新增 `build_protocol_splits(n_train_raw, n_test, split_definition, warmup_drop, min_rows)`：
  * `n_fit = int(round(fit_fraction · n_effective))`（与历史 FB v1.1 实现一致）；
  * Calibration = 其余行；Val 为 Fit/Calibration 边界的空区间；
  * 校验比例和为 1、fit/calib 均为正且 ≥ `min_rows`；
* 原 `build_splits` 保留并标注 **LEGACY 60/20/20**（仅用于复现 PREREG-06/07 历史产物）。

### 2.3 `src/data/dataset.py`

* `prepare_dataset(..., split_scheme="protocol")` **默认协议切分**：
  * 调用 `protocol_split_config()` → `protocol_split()`，不读任何本地比例默认值；
  * 若调用方显式传 `split_config` 且含 `fit_frac/val_frac`，自动转为 `legacy` 路径（历史复现），
    正式路径不会静默混用；
* 缓存键 payload 现含：`cache_version, dataset, raw, warmup_drop, split_scheme, split_id,
  fit_frac, val_frac, calib_frac`；`CACHE_VERSION = "p1-08-v1"`；
* 缓存元数据记录 `split_scheme / split_id / 三个比例 / protocol_version / protocol_hash /
  split_definition_source`；
* 旧 60/20/20 缓存键不同，**原样保留**；新 90/10 缓存独立生成。

### 2.4 `src/training/pipeline.py`

* `run_dataset(..., run_prefix="prereg08")`；运行记录新增：
  `split_id / fit_rows / calibration_rows / val_rows / test_rows / split / data_sha256
  {raw, processed_npz, processed_npz_sha256} / torch_version / split_definition_source`；
* 协议无 Val 时：Val 评分为空数组，`validation_status =
  NO_DEVELOPMENT_SPLIT_BY_PROTOCOL`；训练阶段诊断改在 **Calibration** 分数上计算，并显式标注
  “descriptive only; never used for model selection or threshold choice”；
* D/E 五 Seed、多尺度 32/128/512、H3/H4 融合逻辑**未修改**；A_cap/B1 分块 Gram 未修改；
* `test_accessed=false` 断言保留。

### 2.5 `src/training/h1.py` 与新增 `src/training/h1_parallel.py`

* H1 在协议 90% Fit 上运行（`prepare_dataset` 默认）；
* 记录新增：`split_id / fit_rows / calibration_rows / test_rows / input_fit_sha256 /
  block_len / shift_table_sha256 / seed / null_distribution / protocol_hash / git_commit`；
* 新增 `src/relationships/stability.py::h1_shift_table`（与冻结 RNG 抽取顺序完全一致的显式置换表）；
  串行 H1 会断言“复现表第 1 行 == 冻结统计量记录的 `shifts_first_rep`”，不一致直接终止；
* WADI 线程池实现迁移为 `src/training/h1_parallel.py`，运行前校验前 200 次置换与串行 RNG 一致，
  否则拒绝运行；统计量不变。

## 3. 五数据集行数核对（数组实际构建）

`scripts/prereg08_data_prepare.py` 实际构建结果（`results/prereg08/cache_build.json`）：

| 数据集 | Fit | Calibration | Val | Test（仅元数据） | 缓存文件 | 是否匹配目标 |
|---|---:|---:|---:|---:|---|---|
| SWaT | 426,060 | 47,340 | 0 | 449,919 | `swat_0d9e97762d59c0f1.npz` | ✓ |
| PSM | 119,233 | 13,248 | 0 | 87,841 | `psm_cd864cfe6f55091d.npz` | ✓ |
| MSL | 52,485 | 5,832 | 0 | 73,729 | `msl_da9889a54fa5f933.npz` | ✓ |
| SMAP | 121,665 | 13,518 | 0 | 427,617 | `smap_b1d21e74b8f29cee.npz` | ✓ |
| WADI | 706,114 | 78,457 | 0 | 172,803 | `wadi_7e9ae71127ef2885.npz` | ✓ |

全部与 PREREG-08 任务书目标行数、预注册指纹清单、`round(0.9·n)` 规则一致；
`all_targets_ok = true`，无数据集被停止。旧 60/20/20 缓存保留在 `data/processed`。

## 4. G89 升级（C1–C11）

`src/audit/split_consistency.py` 重写为正式执行门：

| 检查 | 内容 | 证据 |
|---|---|---|
| C1 | 协议声明正确（名称、比例、hash、来源） | 协议 YAML |
| C2 | 实现由协议派生切分（默认 split id/比例、无 legacy 默认、缓存键含 split 参数且不碰撞） | `protocol_split_config()`、AST、缓存键样本 |
| C3 | 所有正式数据入口一致（`pipeline/h1/h1_parallel` 均不覆盖切分） | AST 调用点 |
| C4 | 五数据集数组边界 == 协议行数（含 npz 头形状） | 缓存 meta + npz header |
| C5 | 运行记录含 `split_id` 且等于协议 split id | `prereg08_*/run.json` |
| C6 | 运行记录含 `fit_rows/calibration_rows/test_rows` 且数值正确 | 同上 |
| C7 | 运行记录数据指纹与文件一致（raw + processed npz + protocol_hash） | 重算 SHA-256 |
| C8 | H1 输入长度 == 正式 Fit（含 input Fit hash、shift 表 hash） | `prereg08_h1/*/h1.json` |
| C9 | 同一次运行所有模型组共享同一 Fit（无组级切分覆盖） | run record |
| C10 | Test 未访问（训练与 H1 全部 `test_accessed=false`） | 运行记录 |
| C11 | 历史 430 条满基线的 90/10 协议边界显式、未混用 | W1.7-A 审计 |

判定：全部 PASS 且负责人已确认切分 → `PASS`；存在具体冲突 → `FAIL`；证据缺失或负责人未确认 →
`BLOCKED`；**FAIL 优先于 BLOCKED，任何部分通过都不算 PASS**。

验证脚本：`scripts/verify_prereg08_g89.py` → `results/prereg08/g89_split_consistency.json`。
训练/H1 重跑之前，C5–C9 处于 `BLOCKED`（证据尚未产生），C1–C4 已 PASS。

## 5. 配置更新

`configs/training_scope.yaml`：

* `task: P1-NRS-PREREG-08`；`base_commit: 7645fd2…`；
* `owner_decision: OPTION_A_KEEP_FB_V1.1_90_10`（时间、渠道、范围）；
* `allowed_splits: [fit, calibration]`；`split_id: FB_v1.1_90_10`；
  `fit_fraction 0.90 / calibration_fraction 0.10 / development_fraction 0.00`；
* `test_access: false`、`FORMAL_EXPERIMENT` 仍禁止、`experiment_authorisation` 仍
  `NOT_GRANTED`（协议文件未改）。

## 6. 测试

* `tests/test_protocol_split_consistency.py` 更新为 C1–C11 语义，覆盖：
  协议/实现不一致、正式入口覆盖切分、缓存键缺参数、运行记录缺行数（BLOCKED）、
  同键不同切分、历史协议混用、H1 输入不符、Test 访问、正确配置 PASS 等；
* 全部历史测试保留；`pytest tests` = **397 passed / 1 skipped**（修改后实测）。

## 7. 未修改项（明确声明）

* 协议 YAML 与 hash、`experiment_authorisation`、`seal_status`、G18/margin；
* B2、D1–D4′、E、A1/A2/A_cap/B1/C1/C2 定义，32/128/512 多尺度，H1 统计量/5000 次/seed 2027/分母 5001；
* 历史 430 条 Baseline、PREREG-06/07 运行记录与旧缓存；
* `final_freeze.json`、`master`。
