# PREREG-08 切分决策与一致性核验（W1）

**任务：** P1-NRS-PREREG-08 · W1（只读切分审计 + 双方案决策材料）
**分支：** `p1-nrs-prereg-08`
**日期：** 2026-12-10
**机器可读：** [`results/prereg08/split_audit.json`](../results/prereg08/split_audit.json)、[`results/prereg08/split_decision.json`](../results/prereg08/split_decision.json)
**可复现脚本：** [`scripts/prereg08_split_audit.py`](../scripts/prereg08_split_audit.py)
**性质：** 只读审计。未修改协议/代码/缓存/运行记录，未重训，未读取 Test 数组或标签。

---

## 0. 结论

| 问题 | 结论 |
|---|---|
| 协议正式切分 | **FB v1.1 90/10**（Fit 前 90%、Calibration 后 10%、无 Val） |
| 实现默认切分 | **60/20/20**（`build_splits` / `prepare_dataset` 默认值），且当前实现**无法表达** 90/10（强制 `0 < val_frac < 1`） |
| 历史训练实际切分 | **60/20/20**（五数据集训练与五数据集 H1，独立从 npz 头、运行记录、H1 记录三方验证） |
| 430 条历史 Baseline | **FB v1.1 90/10**（W1.7-A 已核对，不重跑） |
| 五数据集目标 90/10 行数 | **与预注册指纹清单、`round(0.9·n)` 取整规则、npz 数组长度全部一致**（无数据集需要停止） |
| 是否需要重训 | 若选方案 A：**是**，五数据集训练 + 五数据集 H1。若选方案 B：否，但需 v1.4.0 协议修订 |
| 推荐 | **方案 A（保留 90/10）** |
| 负责人决定 | `OWNER_DECISION = PENDING` |

---

## 1. 独立还原（不依赖单一配置文件）

审计从四条互相独立的证据链还原实际切分：

1. **处理缓存 npz 的数组头**（只读 header，不解压数据）：`X_fit / X_val / X_calib` 的行数；
2. **缓存元数据** `.meta.json` 的 split 边界；
3. **五份 `run.json`** 的 `train_samples / val_samples / calib_samples`；
4. **五份 `h1.json`** 的 `n_fit` 与 `block_len`。

四者完全一致地指向 60/20/20，且不等于协议 90/10：

| 数据集 | npz X_fit / X_val / X_calib（数组头） | run.json train/val/calib | h1 n_fit | 目标 90/10 Fit / Calib | 实际 Calib 段起点 |
|---|---|---|---:|---:|---:|
| SWaT | 284,040 / 94,680 / 94,680（51 列） | 284,040 / 94,680 / 94,680 | 284,040 | 426,060 / 47,340 | 80% |
| PSM | 79,489 / 26,496 / 26,496（25 列） | 79,489 / 26,496 / 26,496 | 79,489 | 119,233 / 13,248 | 80% |
| MSL | 34,990 / 11,663 / 11,664（55 列） | 34,990 / 11,663 / 11,664 | 34,990 | 52,485 / 5,832 | 80% |
| SMAP | 81,110 / 27,037 / 27,036（25 列） | 81,110 / 27,037 / 27,036 | 81,110 | 121,665 / 13,518 | 80% |
| WADI | 470,743 / 156,914 / 156,914（127 列） | 470,743 / 156,914 / 156,914 | 470,743 | 706,114 / 78,457 | 80% |

* 数组头与缓存元数据**逐数据集一致**（`npz_headers_match_meta = true`）；
* 切分连续性检查（Fit 从 0 开始、Fit→Val→Calib 连续、Calib 结束于 train 末尾、行数覆盖有效 train、有效 train = 原始 − warm-up）**全部通过**；
* 因此问题不是“切分实现有 bug”，而是**实现在执行另一套协议**。

## 2. 协议声明（唯一真源）

`configs/protocol/paper1_prereg_v1.yaml`（v1.3.0，`ea2a57f3…`）：

| 字段 | 值 |
|---|---|
| `name` | `FB_v1.1_90_10` |
| `fit_definition` | 官方 train 前 90%（`int(round(0.9 * T_train))`） |
| `calibration_definition` | 官方 train 其余 10% |
| `test_definition` | 官方 test，一次评价 |
| `mixing_policy` | “This phase uses 90/10 exclusively”；P1 60/20/20 “never mixed” |
| `parent_protocols` | `docs/DATA_PROTOCOL.md (p1-data-v1.0, 60/20/20, 3 datasets) — NOT used here` |

其他四处独立声明（预注册 §7、实验设计、溯源规范 `split_id`、五数据集指纹清单）
均一致为 90/10，详见 PREREG-07 审计
[`docs/PREREG_07_SPLIT_PROVENANCE_AUDIT.md`](PREREG_07_SPLIT_PROVENANCE_AUDIT.md)。

## 3. 代码实际默认值（AST/签名提取）

| 项目 | 值 |
|---|---|
| `src/data/splits.py::build_splits` 默认 | `fit_frac=0.6, val_frac=0.2` |
| `src/data/dataset.py::prepare_dataset` 默认 | `{"fit_frac": 0.6, "val_frac": 0.2}` |
| 缓存键字段 | `cache_version, dataset, raw, warmup_drop, fit_frac, val_frac`（能区分切分） |
| 训练入口调用 | `src/training/pipeline.py:163`、`src/training/h1.py:32` 均为 `prepare_dataset(dataset, verbose=False)`，**不传切分参数** |
| 能否表达 90/10 | **不能**：`build_splits` 强制 `0 < val_frac < 1`，而协议没有 Val 段 |

## 4. 历史 Baseline 实际值

430 条满基线运行（86 × 5 数据集、26 检测器、seeds 42–46）全部 FB v1.1 90/10：
calibration 长度 5,832 / 13,518 / 13,248 / 47,340 / 78,457 逐数据集精确匹配
（来源 `results/audit/w17_a_protocol_audit.json`）。**不需要重跑 Baseline。**

## 5. 差异产生原因

1. **`ded9b7c`（W0–W1）**：数据层按 3 数据集 P1 数据审计协议（`p1-data-v1.0`，60/20/20）实现，
   默认值写为 0.6/0.2；
2. **`fdc78c6`（PREREG-01）**：协议真源建立，声明 FB v1.1 90/10 并明确排除 60/20/20，
   但**没有把协议切分接入数据层**；
3. **`8a02db8` / `4823c53`（PREREG-06/07）**：训练与 H1 入口直接调用 `prepare_dataset()` 默认值，
   代码默认静默决定切分；
4. **G71–G88 无切分检查**：运行记录的 `protocol_hash` 与协议一致，但 hash 不能证明执行了哪套切分。

## 6. 正式切分定义的影响

* **H1**：协议要求在 90% Fit 上做 10 块稳定性检验；实际在 60% Fit 上完成
  （block_len 与置换区间均不同），不能代表协议定义下的 H1；
* **B2/参考关系**：`G_ref` 只用 60% 训练数据（协议 90%），滚动评分落在正式协议中不存在的 Val 段；
* **阈值校准**：实际 Calib = 官方 train 80–100%，其中 80–90% 正是 FB v1.1 采用 90/10 时要规避的
  漂移段（父项目 `docs/PROTOCOL.md` v1.1 记录 PSM 80–90% 段 mean shift 1.41σ）→ 低 FPR 结论必须重算；
* **不受影响**：研究方向、三层异常定义、A1/A2/A_cap/B1/B2/C1/C2/D/E 定义、32/128/512 多尺度、
  H2 四必要族、H1 统计量定义、5000 次置换、seeds 42–46、事件匹配、FPR 非劣性框架。

---

## 7. 两个可选方案（负责人二选一）

### 方案 A：保留 90/10（推荐，默认执行建议）

| 项 | 内容 |
|---|---|
| 协议 YAML | **不修改**（v1.3.0，hash 不变） |
| 代码修改 | 实现由唯一协议源驱动的 90/10 切分（Fit 90%、Calib 10%、无 Val）；所有数据加载、训练、H1 入口读取同一冻结定义；删除正式路径上的 60/20/20 默认值 |
| 重训 | **是**：五数据集训练 + 五数据集 H1 |
| 历史 Baseline | 不重跑（本来就是 90/10） |
| PREREG-06/07 旧运行 | 保留、append-only，标注“非正式切分的训练阶段证据” |
| 需要批准 | **项目负责人** |

### 方案 B：正式修改为 60/20/20

| 项 | 内容 |
|---|---|
| 协议 YAML | append-only 升级 v1.4.0，重算 hash；旧 v1.3.0 与 hash 保留 |
| 文档修改 | 预注册、实验设计、溯源规范、指纹清单全部同步说明两套协议边界 |
| 重训 | 不重训（现有 60/20/20 运行成为正式切分的运行） |
| 历史 Baseline | 仍属 90/10，明确不混用 |
| 风险评估 | Calibration 含 80–90% 漂移段；H1 在 60% Fit 上的可解释性；需重新论证 |
| 需要批准 | **项目负责人 + ChatGPT 复审 v1.4.0 修订** |

**禁止：** 为保留历史训练结果而自动选择方案 B；未经批准修改 YAML 或正式运行切分。

### 7.1 推荐 90/10 的证据

1. 协议真源、预注册 §7、实验设计、溯源规范、五数据集指纹清单——**五处独立一致**；
2. 协议真源明确把 P1 60/20/20 标为 “NOT used here / never mixed”；
3. 五数据集 90/10 边界已在 `results/preregistration/data_fingerprints.json` **早于任何运行冻结**；
4. 430 条历史满基线全部 90/10，calibration 长度逐数据集精确匹配；
5. 协议修订史（v1.0.0→v1.3.0）从未批准 Paper 1 使用 60/20/20；
6. 方案 B 会重新引入 80–90% 漂移段进入校准，需额外科学论证与 ChatGPT 复审，成本不低于重训。

---

## 8. 五数据集目标行数核对（W1.4）

| 数据集 | 目标 Fit | 目标 Calibration | 目标 Val | 与 `round(0.9·n)` 规则 | 与预注册清单 | 是否需停止 |
|---|---:|---:|---:|---|---|---|
| SWaT | 426,060 | 47,340 | 0 | ✓ | ✓ | 否 |
| PSM | 119,233 | 13,248 | 0 | ✓ | ✓ | 否 |
| MSL | 52,485 | 5,832 | 0 | ✓ | ✓ | 否 |
| SMAP | 121,665 | 13,518 | 0 | ✓ | ✓ | 否 |
| WADI | 706,114 | 78,457 | 0 | ✓ | ✓ | 否 |

**取整规则：** `n_fit = int(round(0.9 · n_train_effective))`，Calibration = 余数，Val = 0；
与历史 FB v1.1 实现（父项目 `src/datasets/loader.py`：`n_fit = int(round(len(X_train) * 0.9))`）
和历史 430 条 Baseline 的 calibration 长度完全一致。**不得自行改变边界约定。**

原始数据 SHA-256 全部保留于 `results/prereg08/baseline_snapshot.json` 与
`results/prereg08/split_audit.json`。

---

## 9. 重训工作量估算

### 9.1 训练运行

五数据集 × 各 1 次训练运行，保持现有全部模型组（19 组：A1/A2/A_cap/B1/B2/C1/C2、
D1/D2/D3/D4/D4′、E、B2_w32/128/512、H3/H4 融合），D/E 五真实 Seed 42–46。

| 数据集 | 60/20/20 实测训练秒 | 90/10 保守估计（×1.5） |
|---|---:|---:|
| SWaT | 27.6 | ≈ 41 |
| PSM | 3.7 | ≈ 6 |
| MSL | 5.5 | ≈ 8 |
| SMAP | 5.5 | ≈ 8 |
| WADI | 130.1 | ≈ 195 |
| 合计 | 172.4 s | **≈ 259 s（4.3 分钟）** |

（GPU 窗口评分在 90/10 下只需算 Calibration 10%，而现在是 Val+Calib 30%，因此 ×1.5 是保守上界。）

### 9.2 H1 重算

| 数据集 | 60% Fit 实测秒 | n_fit 缩放 | 90/10 估计秒 |
|---|---:|---:|---:|
| SWaT | 747.8 | ×1.500 | ≈ 1,122 |
| PSM | 114.7 | ×1.500 | ≈ 172 |
| MSL | 157.9 | ×1.500 | ≈ 237 |
| SMAP | 119.9 | ×1.500 | ≈ 180 |
| WADI（线程池 8） | 918.7 | ×1.500 | ≈ 1,378 |
| 合计 | 2,059.0 s | | **≈ 3,089 s（51.5 分钟）** |

### 9.3 磁盘

| 项 | 估计 |
|---|---|
| 新 processed 缓存（90/10） | ≈ 与当前持平（同一批 train 行重新分配，约 52 MB） |
| 新 run 产物（5 次运行） | ≈ 当前 run 产物规模（约 82 MB） |
| WADI 临时 fit 矩阵（分块 Gram 前） | 上界 706,114 × 127 × 8 ≈ 717 MB（可复用现有分块实现，按需缓存） |
| 建议预留 | **≈ 1.0 GB** |

### 9.4 其他阻塞

| 项 | 状态 | 说明 |
|---|---|---|
| G89 | **FAIL** | 必须先升级为 C1–C10 正式执行门并在 90/10 实现后通过，才允许正式重训 |
| G18 FPR margin | `BLOCKED_PENDING_OWNER_DECISION` | 与重训并行准备，但不得由执行方填写 |
| 正式 Test | `NOT_GRANTED` | 重训与 H1 完成后仍不授权 |
| H2–H4 | 未运行 | 需 Test 授权 |

---

## 10. 负责人决策栏（仅负责人填写）

```
OWNER_DECISION = PENDING

选择方案（A 保留 90/10 / B 修改为 60/20/20）：____________________

决策日期：____________________
决策人：______________________
决策依据：______________________________________________________

是否批准按方案 A 重训五数据集（含 H1）：  是 / 否
是否批准 PREREG-08 修改数据切分实现：    是 / 否
是否要求先由 ChatGPT 复审本决策：        是 / 否

备注：__________________________________________________________
```

**执行方记录的当前状态（不得更改）：**

| 项 | 值 |
|---|---|
| `OWNER_DECISION` | `PENDING` |
| 推荐方案 | **A（90/10）** |
| 协议版本 / hash | `p1-nrs-prereg-v1.3.0` / `ea2a57f3…`（未修改） |
| G89 | `FAIL` |
| `experiment_authorisation` | `NOT_GRANTED` |
| `seal_status` | `DEFERRED_PENDING_REVIEW` |
| G18 / margin | `BLOCKED_PENDING_OWNER_DECISION` / `null` |
| Test 访问 | 未访问 |
| 正式重训 | **未开始（等待批准）** |

---

## 11. 批准后的立即执行顺序

1. 实现协议驱动的 90/10 切分（Fit 90%、Calib 10%、无 Val），所有入口读取同一冻结定义；
2. 升级 G89 为 C1–C10 正式执行门（含运行记录 `split_id/fit_rows/calibration_rows/test_rows`、
   数据指纹、H1 输入长度、Test 隔离）；
3. 五数据集重建 90/10 缓存（新 cache key；旧缓存保留）；
4. 五数据集训练（19 组、D/E seeds 42–46、多尺度 32/128/512）；
5. 五数据集 H1 重算（5000 次、seed 2027、分母 5001、90% Fit；WADI 线程池）；
6. 独立复算、B2 风险重审、动态 FPR/FAR 研究、Test 准入材料与最终验收（G94–G106）。

**在负责人明确批准方案之前，不执行上述任何一步。**
