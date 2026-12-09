# PREREG-07 最终准入核验 · 数据切分负责人决策请求（W1 决策门）

**任务：** P1-NRS-PREREG-07-FINAL-AUDIT
**文件性质：** 决策请求（不构成决定；不修改协议；不授权 Test）
**审计证据：** [`docs/PREREG_07_SPLIT_PROVENANCE_AUDIT.md`](PREREG_07_SPLIT_PROVENANCE_AUDIT.md)、[`results/prereg07/split_provenance_audit.json`](../results/prereg07/split_provenance_audit.json)、[`results/prereg07/g89_split_consistency.json`](../results/prereg07/g89_split_consistency.json)
**日期：** 2026-12-09

---

## 0. 决策请求摘要

| 项目 | 内容 |
|---|---|
| 需要负责人决定的事项 | Paper 1 的**正式数据切分定义**，以及由此决定的既有训练结果处置方式 |
| 审计发现的冲突 | 冻结协议声明 **FB v1.1 90/10**；实现与 PREREG-06/07 全部训练阶段运行实际使用 **60/20/20** |
| 是否证据不足 | **否**。声明层五处独立一致（协议真源、预注册 §7、实验设计、溯源规范、五数据集指纹清单），历史来源可唯一还原 |
| 是否已由执行方决定 | **否**。本文件 `OWNER_DECISION = PENDING`，执行方不自行选择 |
| G89 状态 | **FAIL**（协议 ↔ 实现 ↔ 运行 冲突） |
| 当前准入状态 | `TRAINING_STAGE_BLOCKED_AUDIT_REQUIRED` |
| 是否影响 Test | 影响。在切分冲突解决前不得开放 Test、不得运行 H2–H4 |

---

## 1. 审计发现（事实，不含建议）

1. **协议真源**（`configs/protocol/paper1_prereg_v1.yaml` v1.3.0，hash `ea2a57f3…`）的
   `data.split_definition` 为 `FB_v1.1_90_10`：Fit = 官方 train 前 90%，Calibration = 后 10%，
   无 Val/development；`mixing_policy` 原文写明 “This phase uses 90/10 exclusively”。
2. 同文件 `protocol.parent_protocols` 明确把 `docs/DATA_PROTOCOL.md (p1-data-v1.0, 60/20/20,
   3 datasets)` 列为 **“NOT used here”**。
3. **预注册文档**（`docs/PAPER1_EXPERIMENT_PREREGISTRATION.md` §7）：切分 = FB v1.1 90/10，
   且“与 P1 60/20/20 严格分离，不混用”。
4. **实验设计**（`docs/EXPERIMENT_DESIGN.md`）：固定元素包含“FB v1.1 90/10 切分”。
5. **溯源规范**（`docs/PROVENANCE_SPEC.md`）：`split_id` 固定为 `FB_v1.1_90_10`。
6. **五数据集指纹清单**（`results/preregistration/data_fingerprints.json`）：顶层 `protocol` =
   `FB_v1.1_90_10`，五数据集均记录 90/10 边界（Fit/Calibration 行）。
7. **实现层**：`src/data/splits.py::build_splits` 默认 `fit_frac=0.6, val_frac=0.2`；
   `src/data/dataset.py::prepare_dataset` 默认同为 60/20/20；且 `build_splits` 强制
   `0 < val_frac < 1`，**根本无法表达协议的 90/10（无 Val）布局**。
8. **调用层**：`src/training/pipeline.py:163` 与 `src/training/h1.py:32` 均调用
   `prepare_dataset(dataset, verbose=False)`，未传任何切分参数；全仓库无切分参数覆盖点。
9. **运行层**：五个数据集的缓存元数据、五份运行记录、五份 H1 记录全部为 60/20/20
   （Fit/Val/Calib = 60%/20%/20%），H1 的 `n_fit` 等于 60% Fit 行数。
10. **历史层**：430 条满基线运行（86 × 5 数据集、26 检测器、seeds 42–46）全部为 FB v1.1 90/10，
     calibration 长度 5,832 / 13,518 / 13,248 / 47,340 / 78,457 精确匹配。
11. **协议修订史**：v1.0.0→v1.3.0 共六次修订，`split_definition` 始终为 FB v1.1 90/10，
    **没有任何一次批准 Paper 1 改用 60/20/20**；预注册文档要求“涉及切分/协议 → 提升版本、
    重新记录 revision hash、重新验证；禁止先做后补”。
12. **门禁缺口**：PREREG-07 的 G71–G88 全部 PASS，但它们**没有一项**检查“协议切分 vs 实际切分”；
    运行记录的 `protocol_hash` 与协议一致，因此 hash 一致**不能**证明切分遵守协议。

---

## 2. 相关代码位置（只读引用）

| 文件:行 | 内容 |
|---|---|
| `src/data/splits.py:58-88` | `build_splits(n_train_raw, n_test, warmup_drop=0, fit_frac=0.6, val_frac=0.2, min_rows=200)`；`n_fit=round(n_eff*fit_frac)`；强制 `0<val_frac<1` |
| `src/data/dataset.py:98-118` | `prepare_dataset(...)` 默认 `{"fit_frac":0.6,"val_frac":0.2}`；缓存键含 `fit_frac/val_frac` |
| `src/data/dataset.py:167-172` | 实际切分构造与 `assert_disjoint_and_ordered` |
| `src/training/pipeline.py:163` | `bundle = prepare_dataset(dataset, verbose=False)`（未传切分参数） |
| `src/training/h1.py:32` | `bundle = prepare_dataset(dataset, verbose=False)`（未传切分参数） |
| `src/protocol.py:49-52` | 协议必填字段包含 `data.split_definition.*`，但仅做存在性/非空校验，未与数据层比较 |
| `configs/training_scope.yaml:16` | `allowed_splits: [fit, val, calib]`（只有名称，无切分定义/比例） |

## 3. 相关协议位置（只读引用）

| 文件:行 | 内容 |
|---|---|
| `configs/protocol/paper1_prereg_v1.yaml:52-68` | `data.split_definition`（FB_v1.1_90_10、90/10、mixing_policy） |
| `configs/protocol/paper1_prereg_v1.yaml:30-32` | `parent_protocols`（90/10 参考；P1 60/20/20 “NOT used here”） |
| `configs/protocol/paper1_prereg_v1.yaml:456-476` | `provenance.required_run_fields` 含 `split_id / fit_rows / calibration_rows / test_rows` |
| `results/preregistration/data_fingerprints.json` | 五数据集 90/10 边界清单（`protocol: FB_v1.1_90_10`） |

---

## 4. 五数据集实际运行情况

| 数据集 | 协议 Fit 行（90%） | 实际 Fit 行（60%） | 协议 Calib 行（10%） | 实际 Calib 行（20%） | 实际 Val 行 | 实际 Test 行（仅元数据） |
|---|---:|---:|---:|---:|---:|---:|
| SWaT | 426,060 | 284,040 | 47,340 | 94,680 | 94,680 | 449,919 |
| PSM | 119,233 | 79,489 | 13,248 | 26,496 | 26,496 | 87,841 |
| MSL | 52,485 | 34,990 | 5,832 | 11,664 | 11,663 | 73,729 |
| SMAP | 121,665 | 81,110 | 13,518 | 27,036 | 27,037 | 427,617 |
| WADI | 706,114 | 470,743 | 78,457 | 156,914 | 156,914 | 172,803 |

Test 仅记录行数元数据，未读取任何 Test 数组或标签。

## 5. 430 条历史 Baseline 的实际切分

见 [`docs/PREREG_07_SPLIT_PROVENANCE_AUDIT.md` §5](PREREG_07_SPLIT_PROVENANCE_AUDIT.md)：
430/430 为 FB v1.1 90/10（`docs/PROTOCOL.md` v1.1 → `configs/protocol/eval.yaml` →
`src/datasets/loader.py::SPLITS`，`fit_ratio=0.9`），与 Paper 1 的假设检验批次不同，
两者边界清晰、未混用。

---

## 6. 三份决策路径（负责人三选一）

### 路径 A：确认 60/20/20 为 Paper 1 正式切分

**成立所需前提：** 负责人认定 Paper 1 从一开始就应采用 3 数据集 P1 数据协议的 60/20/20，
且原 90/10 声明属历史遗留、应被取代。

**审计证据是否支持：** **不支持**。所有声明层文件（协议真源、预注册 §7、实验设计、溯源规范、
五数据集指纹清单）一致声明 90/10，并明确写“P1 60/20/20 NOT used here / never mixed”；
协议修订史中无任何 60/20/20 批准记录。

**若仍选路径 A，必须执行（append-only）：**
1. 协议升级 v1.4.0，把 `data.split_definition` 改为五数据集 60/20/20 并写明 Val 为纯正常段；
2. 重算 revision hash，旧 v1.3.0 YAML 与 hash 保留；
3. 说明与 FB v1.1 90/10 的边界（430 条历史基线仍属 FB，不混用）；
4. 明确本次修订对已有结果的追溯效力；
5. 负责人 + ChatGPT 批准，执行方不得自行完成或暗示已批准。
6. 通过后 G89 仍需补：运行记录 `split_id/fit_rows/test_rows`、缓存键 `split_id`、H1 的 Fit 段声明。

**科学影响：** 既有训练/H1 结果可保留为“新协议下”的证据；但 Calibration 段包含
官方 train 80–90% 的漂移段（FB v1.1 修订正是为规避该段），阈值与低 FPR 结论需重新论证，
且协议原定的 90% Fit 稳定性检验不再成立。

### 路径 B：确认 90/10 为 Paper 1 正式切分（审计证据支持的方向）

**含义：** 协议真源本来即为 90/10；60/20/20 是 W0–W1 遗留实现默认值，从未获批准。
因此既有 PREREG-06/07 训练与 H1 结果**属于协议不一致的训练阶段证据**，不能作为正式 Paper 1 结果。

**处置：**
1. 保留全部既有结果与记录（append-only，不删除、不改写），标注“协议不一致、非正式结果”；
2. **不修订协议文本与 hash**（90/10 本来就是 v1.3.0 的定义）；
3. 由负责人决定是否授权按 90/10 重训（最小清单见 §7）；执行方不得自行重跑；
4. 重训完成并通过 G89 后才能进入 Test 授权审批；
5. 最终状态：`TRAINING_STAGE_BLOCKED_AUDIT_REQUIRED`（本审计即记录该状态）。

**科学影响：** 现有 H1 p=2.0e-4、B2 诊断、GPU/CPU 复算等结论全部需要在 90% Fit 段上重算；
在此之前不得以训练阶段诊断替代正式检测性能结论。

### 路径 C：证据不足，暂不决定

**审计证据是否属于此类：** **否**。声明层五处独立一致、历史来源可唯一还原，
不属于“无法唯一确定”的情形。

**若负责人仍选择暂缓：** 保持 `TRAINING_STAGE_BLOCKED_OWNER_DECISION`，
G89 保持 BLOCKED/FAIL，不封印、不授权 Test、不改协议、不重训；本审计材料即决策输入。

---

## 7. 若选路径 B：最小重训清单（仅清单；执行须另行批准）

| # | 任务 | 范围 |
|---|---|---|
| 1 | 实现可表达 90/10 的切分（Fit 前 90%、Calib 后 10%、无 Val），切分定义从协议真源读取 | 数据层，不涉及模型 |
| 2 | 五数据集重建处理缓存（新缓存键含 `split_id` + 切分参数；旧缓存保留） | 数据处理 |
| 3 | 五数据集训练阶段重跑（19 组、D/E seeds 42–46、多尺度 32/128/512） | 训练 |
| 4 | 五数据集 H1 重跑（10 块 floor 公式、5000 次置换、seed 2027、分母 5001、90% Fit） | H1 |
| 5 | 运行记录补齐 `split_id / fit_rows / calibration_rows / test_rows`，由 G89 自动校验 | 溯源 |
| 6 | 独立复算 + B2 风险披露基于新结果重做 | 验收 |
| 7 | 旧 60/20/20 结果保留并标注“协议不一致、非正式结果” | 记录 |

模型、统计定义、比较族、H1 统计量、seeds、多尺度定义均**不变**。
预计资源：与 PREREG-07 训练阶段同量级（RTX 5080，五数据集约数十分钟训练 + WADI H1 约 15 分钟线程池）。

---

## 8. 当前建议（供参考，不代替决定）

**建议路径 B**，理由与证据：

1. 协议真源、预注册、实验设计、溯源规范、五数据集指纹清单**五处独立声明 90/10**，且协议真源
   明确声明 60/20/20 属另一套协议且“NOT used here”；
2. 五数据集 90/10 边界已在 `results/preregistration/data_fingerprints.json` 预注册冻结，
   早于任何 PREREG-06/07 运行；
3. 430 条历史满基线全部 90/10，且 W1.7-A 已逐数据集核对 calibration 长度；
4. 60/20/20 只出现在 W0–W1 的 3 数据集 P1 数据审计实现与 9 条 smoke 运行中，无任何 Paper 1 批准记录；
5. FB v1.1 采用 90/10 的原始理由（规避官方 train 80–90% 漂移段进入校准）在 60/20/20 下被违反；
6. 选路径 A 需要负责人 + ChatGPT 的正式协议修订，且要重新论证漂移段进入校准的风险，
   成本不低于按 90/10 重训。

**建议动作顺序：** 负责人确认切分 →（若 B）授权最小重训 → 重训并重跑 H1 → G89 PASS →
再进行 FPR margin 决策与 Test 授权审批。

---

## 9. 负责人决策栏（仅负责人填写；执行方不得代填）

```
OWNER_DECISION = PENDING

决策路径（A / B / C）：______________________

决策日期：______________________

决策人：______________________

决策依据：______________________________________________________
          ______________________________________________________

是否批准按 90/10 重训（路径 B 必填）：  是 / 否
是否批准协议升级为 60/20/20（路径 A 必填）：  是 / 否
是否要求先由 ChatGPT 复审本审计：  是 / 否

备注：__________________________________________________________
```

**当前状态（执行方填写，不得更改）：**

| 项 | 值 |
|---|---|
| `OWNER_DECISION` | `PENDING` |
| `G89` | `FAIL` |
| 准入状态 | `TRAINING_STAGE_BLOCKED_AUDIT_REQUIRED` |
| 协议版本 / hash | `p1-nrs-prereg-v1.3.0` / `ea2a57f397c72a48b46d0695a7439dd4524d1a175b8aeb5afe3c9628918bf701`（未修改） |
| `experiment_authorisation` | `NOT_GRANTED` |
| `seal_status` | `DEFERRED_PENDING_REVIEW` |
| `G18`（FPR margin） | `BLOCKED_PENDING_OWNER_DECISION`，`margin = null` |
| Test 访问 | 未访问（全部运行记录 `test_accessed=false`） |
| H2–H4 | 未运行 |
