# PREREG-07 最终准入核验 · 数据切分来源只读审计（W1）

**任务：** P1-NRS-PREREG-07-FINAL-AUDIT · W1（P0 数据切分来源审计）
**分支：** `p1-nrs-prereg-07-final-audit`（自 `p1-nrs-prereg-07` = `71b3359` 建立）
**日期：** 2026-12-09
**性质：** 只读审计。未读取 Test 数组、未读取 Test 标签、未重新训练、未修改协议、未修改代码、未修改任何历史运行记录。
**机器可读结果：** [`results/prereg07/split_provenance_audit.json`](../results/prereg07/split_provenance_audit.json)、[`results/prereg07/split_provenance_audit.csv`](../results/prereg07/split_provenance_audit.csv)
**可复现脚本：** [`scripts/prereg07_final_split_audit.py`](../scripts/prereg07_final_split_audit.py)

---

## 0. 结论摘要

| 问题 | 审计结论 |
|---|---|
| Paper 1 正式切分是什么？ | **FB v1.1 90/10**（Fit = 官方 train 前 90%；Calibration = 后 10%；无 Val/development）。由冻结协议真源、预注册文档、实验设计文档、溯源规范、五数据集数据指纹清单**五处独立声明**共同确定。 |
| 430 条历史 Baseline 用什么切分？ | **FB v1.1 90/10**，86 次运行 × 5 数据集，calibration 长度 5,832 / 13,518 / 13,248 / 47,340 / 78,457 全部精确匹配，属于满基线（full-baseline）实验协议。 |
| 五个数据集实际运行用什么切分？ | **60/20/20**（Fit 前 60%、Val 20%、Calib 后 20%），五个训练运行与五个 H1 运行全部一致。 |
| 为什么 YAML 与实际代码出现差异？ | 实现层 `src/data/splits.py` / `src/data/dataset.py` 在 W0–W1（`ded9b7c`）按 **3 数据集 P1 数据审计协议**（`p1-data-v1.0`，60/20/20）编写；PREREG-01（`fdc78c6`）建立的协议真源明确声明使用 FB v1.1 90/10 并声明 P1 60/20/20“不在本阶段使用、永不混用”，但**从未把协议切分接入数据准备代码**；PREREG-06/07 训练直接调用 `prepare_dataset(dataset, verbose=False)`，未传任何切分参数，于是代码默认值静默决定了切分；验收门 G71–G88 中没有任何一项检查“协议切分 vs 实际切分”。 |
| 是否需要重新训练？ | **是（若负责人确认 90/10 为正式定义）。** 现有五数据集训练与 H1 结果是在 60/20/20 上产生的训练阶段证据，不是协议定义下的正式 Paper 1 结果。最小重训清单见 §11，执行须由负责人单独批准。 |
| 是否修订协议 Hash？ | **审计本身不修订。** 协议真源（v1.3.0，`ea2a57f3…`）与声明切分一致，问题在实现与运行，不在协议文本。若负责人选择“修订协议为 60/20/20”，必须走 append-only 版本升级（v1.4.0 + 新 hash + 声明既有运行属旧定义），不得就地改写。 |

**一致性判定：`FAIL`（协议 ↔ 实现 ↔ 运行 冲突）。** 分类：`PROTOCOL_IMPLEMENTATION_RUN_CONFLICT`。

**本审计不替负责人决定 90/10 或 60/20/20，也不修改任何方法、结果或协议。** 待决事项记录于
[`docs/PREREG_07_SPLIT_DECISION_REQUEST.md`](PREREG_07_SPLIT_DECISION_REQUEST.md)，状态 `OWNER_DECISION = PENDING`。

---

## 1. 审计范围与方法

本审计只使用文件证据，分四层交叉核对：

1. **协议层**：`configs/protocol/paper1_prereg_v1.yaml` 的 `data.split_definition`；
2. **文档层**：预注册、实验设计、溯源规范、数据协议、变更日志中对切分的独立声明；
3. **实现层**：`src/data/splits.py`、`src/data/dataset.py` 的默认参数、约束、缓存键，以及
   `src/training/pipeline.py` / `src/training/h1.py` 的 `prepare_dataset` 调用点（AST 解析，非人工推断）；
4. **运行层**：五个数据集的处理缓存元数据（`data/processed/*.meta.json`，含实际行边界、比例、缓存键、预处理配置哈希）、
   五份 `run.json`（训练运行记录）、五份 `h1.json`（H1 运行记录）；
5. **历史层**：W1.7-A 历史审计 `results/audit/w17_a_protocol_audit.json`（430 条满基线运行 + 9 条 P1 smoke 运行）。

审计脚本不打开任何 Test 数组或 Test 标签：`test_rows` 只从缓存元数据的元信息字段读取（行数），
五份运行记录均声明 `test_accessed=false`，五份 H1 记录同样 `test_accessed=false`。

### 1.1 证据文件指纹（SHA-256）

| 文件 | SHA-256 | 字节 |
|---|---|---:|
| `configs/protocol/paper1_prereg_v1.yaml` | `d1e8604da4477fdd2588a6d0692199c335118d85c489ce9b1f4d493dff921089` | 30,989 |
| `results/preregistration/data_fingerprints.json` | `3fae47410019decf345998b53775bcfb3ffdf412e44b124c3558068b1c1cb077` | 12,565 |
| `src/data/splits.py` | `ac72e10ac4efa47d46d9f6e5e9717ddfee12626fe1ac5771e4913e42903b8898` | 3,455 |
| `src/data/dataset.py` | `d866feae33fc5a19e00a7165a28bbe7b0ff57a91ceeba6b2b2f459c57726f5f3` | 7,748 |
| `src/training/pipeline.py` | `ba0f056bd0f2d5a33580f69210581e49b6c0999cf6902d8365346debc4fa50dd` | 22,110 |
| `src/training/h1.py` | `b52d31e928a16e533f7c434e0e03a6c6e8737124a04d109c5326f3a49ec7de6f` | 2,730 |
| `src/protocol.py` | `e6651d3c9abd65b4343e6eff91a3e24ad4f9f7eaa71cf51fe5d6a85be446a3bb` | 11,347 |
| `configs/training_scope.yaml` | `78acd086d97f2feb97fb8ad7fece44d8e1ccad84d5116baef7962d6b6bf93c20` | 1,138 |

---

## 2. 协议层：真源声明的切分

`configs/protocol/paper1_prereg_v1.yaml`（v1.3.0）`data.split_definition` 原文要点：

| 字段 | 值 |
|---|---|
| `name` | `FB_v1.1_90_10` |
| `source` | `full-baseline docs/PROTOCOL.md v1.1; enforced by src/datasets/loader.py SPLITS` |
| `fit_definition` | `first int(round(0.9 * T_train)) rows of the canonical official train` |
| `calibration_definition` | `remaining rows of the canonical official train` |
| `test_definition` | `official test split, evaluated once` |
| `swat_warmup_trim_rows` | `21600` |
| `mixing_policy` | “The P1 60/20/20 split and the full-baseline 90/10 split are never mixed. **This phase uses 90/10 exclusively** because all 430 completed baseline runs and the W1.7 diagnosis used it.” |

同一文件 `protocol.parent_protocols` 还明确写着：

```
full_baseline:   "docs/PROTOCOL.md (v1.1, 90/10) — read-only reference"
p1_data_protocol:"docs/DATA_PROTOCOL.md (p1-data-v1.0, 60/20/20, 3 datasets) — NOT used here"
```

即：**协议真源不但声明 90/10，还明确点名 60/20/20 属于另一套数据协议，本阶段不使用。**

### 2.1 其他独立声明（互不依赖的文件）

| 文件 | 位置 | 声明 |
|---|---|---|
| `docs/PAPER1_EXPERIMENT_PREREGISTRATION.md` | §7 数据集与切分 | “切分：FB v1.1 90/10：Fit 前 90% 官方训练；Calibration 后 10%；官方 Test”；“与 P1 60/20/20：严格分离，不混用” |
| `docs/EXPERIMENT_DESIGN.md` | 固定元素 | “5 个真实数据集；**FB v1.1 90/10 切分**；P-CAL 阈值（linear 分位）；主指标 AUPRC-AP” |
| `docs/PROVENANCE_SPEC.md` | `split_id` 行 | “切分标识（本项目固定 `FB_v1.1_90_10`）” |
| `results/preregistration/data_fingerprints.json` | 顶层 `protocol` + 每数据集 `split` | `"protocol": "FB_v1.1_90_10"`，五数据集均给出 Fit / Calibration 边界与 `rule`（0.9/0.1） |
| `docs/CHANGELOG.md` | W1.7-A 记录 | “The two protocols (FB 90/10, P1 60/20/20) are audited side by side and never merged.” |

**五处声明独立且彼此一致：Paper 1 的正式切分是 90/10。**

### 2.2 预注册数据指纹清单（90/10 的五数据集边界）

| 数据集 | 官方 train 行 | 协议 Fit 行（90%） | 协议 Calibration 行（10%） |
|---|---:|---:|---:|
| SWaT | 473,400（已扣 21,600 warm-up） | 426,060 | 47,340 |
| PSM | 132,481 | 119,233 | 13,248 |
| MSL | 58,317 | 52,485 | 5,832 |
| SMAP | 135,183 | 121,665 | 13,518 |
| WADI | 784,571 | 706,114 | 78,457 |

该清单 `rule` 字段原文：`Fit = first int(round(0.9*T_train)) rows of the canonical official train; Calibration = remaining rows; Test = official test`。

---

## 3. 实现层：代码实际默认的切分

`scripts/prereg07_final_split_audit.py` 以 AST 与函数签名默认值提取（非人工推断）：

| 项目 | 值 |
|---|---|
| `src/data/splits.py::build_splits` 默认 | `fit_frac = 0.6`，`val_frac = 0.2` |
| `src/data/dataset.py::prepare_dataset` 默认 | `{"fit_frac": 0.6, "val_frac": 0.2}` |
| 缓存键是否含切分参数 | **是**：`{cache_version, dataset, raw, warmup_drop, fit_frac, val_frac}` → `sha256[:16]` |
| 预处理配置是否入缓存键 | 否（缓存键只覆盖原始文件哈希、warm-up、切分参数；预处理参数随缓存文件一起存于 `meta.preprocessor`） |
| 能否表达协议的 90/10？ | **不能**：`build_splits` 强制 `0 < val_frac < 1`，而 FB v1.1 没有 Val/development 段 |
| `prepare_dataset` 调用点 | `src/training/pipeline.py:163` 与 `src/training/h1.py:32`，**均未传 `split_config`** |
| 其他覆盖配置 | 无：`grep` 全仓库无 `fit_frac`/`val_frac` 的调用方覆盖 |

结论：**代码默认值即实际切分；协议中的 `split_definition` 只被 `src/protocol.py` 做“字段存在性”校验，从未被数据层读取或校验。**

`src/data/splits.py` 的模块 docstring 自述其依据是 `docs/DATA_PROTOCOL.md`（即 p1-data-v1.0）：

> “Time-unidirectional split construction (frozen in docs/DATA_PROTOCOL.md).”

而协议真源把 `docs/DATA_PROTOCOL.md (p1-data-v1.0, 60/20/20, 3 datasets)` 标为 **NOT used here**。

---

## 4. 运行层：五个数据集实际切分（来自缓存元数据与运行记录）

### 4.1 实际行数与比例

| 数据集 | 原始 train | warm-up 丢弃 | 有效 train | 实际 Fit | 实际 Val | 实际 Calib | 实际 Test（仅元数据） | Fit/Val/Calib 比例 |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| SWaT | 495,000 | 21,600 | 473,400 | 284,040 | 94,680 | 94,680 | 449,919 | 0.6 / 0.2 / 0.2 |
| PSM | 132,481 | 0 | 132,481 | 79,489 | 26,496 | 26,496 | 87,841 | 0.6 / 0.2 / 0.2 |
| MSL | 58,317 | 0 | 58,317 | 34,990 | 11,663 | 11,664 | 73,729 | 0.6 / 0.2 / 0.2 |
| SMAP | 135,183 | 0 | 135,183 | 81,110 | 27,037 | 27,036 | 427,617 | 0.6 / 0.2 / 0.2 |
| WADI | 784,571 | 0 | 784,571 | 470,743 | 156,914 | 156,914 | 172,803 | 0.6 / 0.2 / 0.2 |

（SWaT 原始 train 495,000 行 = 473,400 + 21,600 warm-up；与协议 `swat_warmup_trim_rows: 21600` 一致。）

### 4.2 切分结构完整性（这些检查全部 PASS，说明实现本身是自洽的）

| 数据集 | Fit 从 0 开始 | Fit→Val 连续 | Val→Calib 连续 | Calib 结束于 train 末尾 | 无重叠 | 行数合计=有效 train | 有效行=原始−warmup |
|---|---|---|---|---|---|---|---|
| SWaT | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| PSM | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| MSL | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| SMAP | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| WADI | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |

即：**问题不是切分实现有 bug，而是实现的是另一套（60/20/20）协议。**

### 4.3 与协议声明边界的逐数据集差异

| 数据集 | 协议 Fit 行（90%） | 实际 Fit 行（60%） | 差值 | 协议 Calib 行 | 实际 Calib 行 | Calib 段起点（协议 vs 实际） |
|---|---:|---:|---:|---:|---:|---|
| SWaT | 426,060 | 284,040 | −142,020 | 47,340 | 94,680 | 90% vs 80% |
| PSM | 119,233 | 79,489 | −39,744 | 13,248 | 26,496 | 90% vs 80% |
| MSL | 52,485 | 34,990 | −17,495 | 5,832 | 11,664 | 90% vs 80% |
| SMAP | 121,665 | 81,110 | −40,555 | 13,518 | 27,036 | 90% vs 80% |
| WADI | 706,114 | 470,743 | −235,371 | 78,457 | 156,914 | 90% vs 80% |

**关键科学后果：实际 Calibration 段 = 官方 train 的 80%–100%，其中 80%–90% 这一段在协议中被划给 Fit；
而 FB v1.1 采用 90/10 的原始理由，恰恰是要把 80%–90% 这个漂移段排除在阈值校准之外**
（父项目 `docs/PROTOCOL.md` v1.1 与 `src/datasets/loader.py` 均记录：PSM 训练集后 20% 在 80–90% 段存在
mean shift 1.41σ 的强漂移，故只用最近 10% 校准）。因此 60/20/20 下的阈值校准**重新引入了协议专门规避的污染段**。
该项是文档化理由，不是本审计的新推断。

### 4.4 运行记录自身的溯源缺口

五份 `run.json` 均：

* `protocol_hash = ea2a57f3…`（与当前协议一致）——**因此“hash 一致”不能证明切分遵守协议**；
* 含 `train_samples / val_samples / calib_samples`（60/20/20 的实际行数）；
* **不含** `split_id`、`fit_rows`、`calibration_rows`、`test_rows`、`fit_frac/val_frac`；
* `test_accessed = false`。

五份 `h1.json` 的 `n_fit` 等于 60% 的 Fit 行数（SWaT 284,040；PSM 79,489；MSL 34,990；SMAP 81,110；WADI 470,743），
即 **H1 也在 60% 的 Fit 段上运行**，块长与协议 90/10 下的块长不同（例如 MSL 实际 block_len 3,499，协议下约 5,248）。

这解释了原任务书第 5 条：“当前运行记录的 `protocol_hash` 与 YAML 一致，但不能证明实际运行遵循了 YAML 中的数据切分定义。”

---

## 5. 历史层：430 条满基线运行

来自 `results/audit/w17_a_protocol_audit.json`（W1.7-A，只读历史审计）：

| 数据集 | 协议 | 运行数 | 规范 train 行 | 期望 calibration（10%） | 实际观测 calibration | 匹配 |
|---|---|---:|---:|---:|---|---|
| MSL | FB 90/10 | 86 | 58,317 | 5,832 | [5832] | ✓ |
| SMAP | FB 90/10 | 86 | 135,183 | 13,518 | [13518] | ✓ |
| PSM | FB 90/10 | 86 | 132,481 | 13,248 | [13248] | ✓ |
| SWaT | FB 90/10 | 86 | 473,400 | 47,340 | [47340] | ✓ |
| WADI | FB 90/10 | 86 | 784,571 | 78,457 | [78457] | ✓ |
| **合计** | | **430** | | | | **430/430** |

来源链：`docs/PROTOCOL.md` v1.1 → `configs/protocol/eval.yaml` → `src/datasets/loader.py::SPLITS`
（五数据集 `fit_ratio=0.9`），`n_fit = int(round(len(X_train) * 0.9))`，`calibration = X_train[n_fit:]`。
seeds 42–46，26 个检测器，5 个数据集，全部同一 90/10 切分；W1.7-A 未发现多版本 Baseline 协议。
这些历史结果属于**满基线（FB）实验协议**，与 Paper 1 的假设检验体系（A1/A2/A_cap/B1/B2/C1/C2/D/E）不是同一实验批次，
不重跑、不混用、不用于选择 A 组方法。

---

## 6. P1 60/20/20 的历史来源与边界

| 项目 | 内容 |
|---|---|
| 定义文件 | `docs/DATA_PROTOCOL.md`（`p1-data-v1.0`） |
| 数据集范围 | **仅 3 个**：SWaT、PSM、MSL |
| 切分 | Fit 60% / Val 20% / Calib 20%（官方 train 内） |
| 历史运行 | W1 阶段 9 条轻量 AE smoke 运行（3 数据集 × 3 次），**不是 Paper 1 正式实验** |
| 与 Paper 1 的边界 | 协议真源 `parent_protocols` 明确标注 “NOT used here”；`mixing_policy` 明确 “never mixed”；`docs/PAPER1_EXPERIMENT_PREREGISTRATION.md` §7 明确 “严格分离，不混用” |
| 从未获得的批准 | 协议修订记录（v1.0.0→v1.3.0，六个版本）中**没有任何一次**把 Paper 1 切分改为 60/20/20；`docs/PAPER1_EXPERIMENT_PREREGISTRATION.md` 要求“涉及切分/协议 → 提升版本、重新记录 revision hash、重新验证；禁止先做后补” |

因此 **60/20/20 不是经过批准的 Paper 1 修订**，而是 W0–W1 遗留的 3 数据集数据审计实现默认值，
在 PREREG-06/07 中被沿用且未被任何门禁拦截。

---

## 7. 根因时间线（Git 证据）

| 提交 | 内容 | 对切分的影响 |
|---|---|---|
| `ded9b7c` | W0–W1：环境/数据审计、冻结协议、baseline 与评估框架 | `src/data/splits.py`、`src/data/dataset.py` 引入，默认 60/20/20（p1-data-v1.0，3 数据集） |
| `fdc78c6` | PREREG-01：研究整合与 Paper 1 预注册 | 协议真源引入，声明 FB v1.1 90/10 且“P1 60/20/20 NOT used / never mixed”；**未改动数据层** |
| `2a21241`、`bc6e3c4`、`a545c14`、`57dfbd7`、`15fa498` | PREREG-02/03/04/05/05-R1 | 协议文本多次修订，`split_definition` 始终为 FB v1.1 90/10；数据层仍为 60/20/20 |
| `8a02db8` | PREREG-06：模型实现 + GPU 训练 | `pipeline.py` 调用 `prepare_dataset(dataset, verbose=False)`，未传切分参数 → 60/20/20 |
| `0f0497d` | PREREG-05 验收证据 | 同前 |
| `f92f1e3` | PREREG-07：恢复 SMAP/WADI 数据 | 新数据集沿用同一默认 → 60/20/20 |
| `4823c53` | PREREG-07：五数据集训练完成 | 五个运行全部 60/20/20 |
| `89702c6`、`71b3359` | PREREG-07：溯源/风险/验收证据 | G71–G88 全 PASS，但**无任何门禁检查切分** |

三个促成条件同时存在：① 实现默认值与协议不同；② 调用点从不传切分参数；③ 验收门禁只看 hash/组覆盖/Test 隔离，
不看“协议切分是否被执行”。G89 即为堵住第 ③ 项而新增。

---

## 8. 一致性判定

| 检查 | 结果 |
|---|---|
| 协议声明的切分 | FB v1.1 90/10 |
| 预注册数据指纹清单 | 90/10（五数据集） |
| 代码默认切分 | 60/20/20 |
| 五个训练运行实际切分 | 60/20/20 |
| 五个 H1 运行实际切分 | 60/20/20（`n_fit` = 60% Fit） |
| 运行记录 `protocol_hash` | 与当前协议一致（但不能证明切分） |
| 运行记录切分字段完整性 | 缺 `split_id / fit_rows / calibration_rows / test_rows` |
| `training_scope.yaml` 切分约束 | 只列 `allowed_splits: [fit,val,calib]`，无切分定义/比例 |
| 历史 430 条基线 | 90/10（另一实验协议，边界清晰） |
| 是否混用两套协议结果 | 未混用（历史结果与 Paper 1 结果分开存放/报告） |

**判定：`FAIL` — `PROTOCOL_IMPLEMENTATION_RUN_CONFLICT`。**
协议与预注册是 90/10；实现与全部训练阶段运行是 60/20/20。

---

## 9. 对已有结果的处置（不修改、不重跑、不掩盖）

1. **不修改**任何历史运行记录、H1 记录、分数、诊断、验收 JSON 或协议文本。
2. 五数据集训练结果与 H1 结果**继续保留**，但定性为“**协议不一致的训练阶段证据**”，
   不得作为协议定义下的正式 Paper 1 结果，不得据此做 Test 阶段声明。
3. 原 PREREG-07 `final_status = TRAINING_STAGE_COMPLETE_PENDING_TEST_AUTHORIZATION`
   仅在其自身 G71–G88 范围内成立（它没有检查切分），本审计**不重写**该历史 JSON，
   而是在最终准入层（G89）记录冲突并给出新的准入状态。
4. **本审计不重新训练、不重新运行 H1**；是否重训由负责人决定（见 §11 与决策请求）。

---

## 10. 切分冲突对科学结论的影响（如实披露）

* **H1（RQ1）**：协议要求在 90% Fit 段上做 10 块稳定性检验；实际在 60% Fit 段上完成。
  块长、置换区间、观测统计量与 p 值均属于 60% Fit 段的检验，**不能代表协议定义下的 H1**。
* **B2 与负对照（训练阶段诊断）**：参考关系 `G_ref` 只用了 60% 训练数据（协议为 90%），
  滚动评分窗口落在 Val/Calib 段（Val 20% 在协议中不存在），D/E 对照的参考图同样基于 60% Fit。
  方向性结论（D2/D3/E 高相关、SMAP 反向、D4′ 近 0）**仍可作为工程诊断保留**，但不是协议结果。
* **阈值与 FPR**：协议校准段为最后 10%（90–100%）；实际为最后 20%（80–100%），
  重新包含 FB v1.1 明确要规避的漂移段 → 在任何 Test 阶段 FPR 结论之前必须先解决切分。
* **不影响**：研究方向、三层异常定义、A1/A2/A_cap/B1/B2/C1/C2/D/E 定义、32/128/512 多尺度、H2 四必要族、
  H1 统计量定义、5000 次置换、seeds 42–46、事件匹配、FPR 非劣性统计框架。这些均未改动。

---

## 11. 若负责人确认 90/10：最小重训清单（仅清单，本轮不执行）

1. 新增/修正一个**可表达 FB v1.1 90/10 的切分实现**（Fit=前 90%、Calibration=后 10%、无 Val），
   并让它从协议真源读取切分定义（`src/protocol.py` → 数据层），而不是使用代码默认值；
2. 五个数据集重建处理缓存（新 cache key 必须包含 `split_id` 与切分参数；旧缓存保留不删）；
3. 五数据集训练阶段重跑（19 组、D/E seeds 42–46、多尺度 32/128/512）与 H1 重跑（5000 次置换、seed 2027、
   分母 5001、90% Fit 段）；
4. 运行记录补齐 `split_id / fit_rows / calibration_rows / test_rows / split_fraction`，
   并由 G89 自动校验；
5. 独立复算与 B2 风险披露基于新结果重做；
6. 旧的 60/20/20 结果与本次审计报告一并保留（append-only），在报告中明确标注“协议不一致、不作为正式结果”；
7. 协议版本**无需变更**（90/10 本来就是 v1.3.0 的定义）。

预计范围：仅数据切分层 + 五个训练运行 + 五个 H1 运行 + 验收重跑；模型、统计定义、比较族不变。
**执行须负责人单独批准，本轮不执行。**

## 12. 若负责人改为批准 60/20/20：需要的正式修订（append-only）

1. 协议 v1.4.0：把 `data.split_definition` 从 FB v1.1 90/10 改为 **五数据集 60/20/20**，
   并显式声明 PREREG-06/07 的运行属于该新定义、Val 为纯正常段（无标签）、Calibration 为最后 20%；
2. 新 revision hash（重算 `paper1_prereg_v1.revision.sha256`），旧 v1.3.0 文件与 hash 保留；
3. 说明与 FB v1.1 90/10 的边界（430 条历史基线仍属 FB，不混用）；
4. 说明本次修订对已有结果可接受性的影响（Val 段进入校准、PSM 80–90% 漂移段进入校准的风险必须写清）；
5. 协议修订须 **负责人 + ChatGPT** 批准，且不得由执行方自行完成或暗示已批准。

---

## 13. 审计矩阵（CSV）

`results/prereg07/split_provenance_audit.csv` 共 34 行，每行来自真实文件，列含义：

| 列 | 含义 |
|---|---|
| `source` | 来源文件/对象 |
| `source_type` | `protocol` / `protocol_manifest` / `code` / `run_cache` / `run_record` / `history` / `config` |
| `protocol_version` / `protocol_hash` | 该行证据所关联的协议版本与 hash（历史行标注其自身协议） |
| `dataset` | 数据集（`ALL` 表示全局配置） |
| `fit_fraction` / `val_fraction` / `calib_fraction` | 该来源声明的比例 |
| `test_definition` | Test 定义 |
| `declared_fit_rows` / `declared_val_rows` / `declared_calib_rows` | 声明的行数（协议/指纹清单） |
| `actual_fit_rows` / `actual_val_rows` / `actual_calib_rows` / `actual_test_rows` | 实际行数（缓存/运行记录；Test 仅为元数据行数） |
| `consistency_status` | `AUTHORITATIVE_DECLARATION` / `MATCHES_AUTHORITATIVE` / `CONFLICTS_WITH_AUTHORITATIVE` / `HISTORICAL_FB_90_10_MATCH` / `HISTORICAL_P1_60_20_20` / `MISSING_SPLIT_SPEC` |
| `evidence_path` | 证据文件路径 |
| `detail` | 补充细节（缓存键、预处理哈希、运行数、观测 calibration 长度等） |

---

## 14. 审计限制

1. 本审计不能证明“负责人当初意图”，只能证明**冻结文件与代码实际行为**。正式切分的最终确认权在负责人。
2. 本审计不读取 Test，因此不对 Test 阶段任何指标作判断。
3. 本审计不重新运行任何实验；对 60/20/20 结果的一切数值描述均引用既有记录。
4. 历史 430 条基线未重算，其 90/10 判断引用 W1.7-A 的既有审计（含 calibration 长度逐数据集核对）。
5. 若 `paper1_prereg_v1.yaml` 或上述代码在审计后被修改，本报告的 SHA-256 可发现差异，须重跑本脚本。

---

## 15. 结论

**Paper 1 的正式切分是 FB v1.1 90/10（声明层证据充分且一致）；实现与 PREREG-06/07 全部训练阶段运行是 60/20/20；
两者冲突属于 P0 级预注册一致性缺陷，判定 `FAIL`。**
审计不修改任何历史记录、不重跑、不修订协议、不替负责人选择切分。
后续处置见 [`docs/PREREG_07_SPLIT_DECISION_REQUEST.md`](PREREG_07_SPLIT_DECISION_REQUEST.md)，`OWNER_DECISION = PENDING`。
