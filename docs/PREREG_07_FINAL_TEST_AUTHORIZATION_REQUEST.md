# PREREG-07 正式 Test 授权申请（FINAL TEST AUTHORIZATION REQUEST）

**编号：** P1-NRS-PREREG-07 · W6（最终准入审计版本）
**性质：** **授权申请材料。本文档不授予任何权限，不开启 Test，不冻结界值。**
**协议：** `configs/protocol/paper1_prereg_v1.yaml` — `p1-nrs-prereg-v1.3.0`，协议 hash
`ea2a57f397c72a48b46d0695a7439dd4524d1a175b8aeb5afe3c9628918bf701`
**被审计验收基线：** `results/prereg07/acceptance.json` 记录分支 `p1-nrs-prereg-07`、HEAD
`89702c6ed666c78c998be402713ff7ea8245e7a0`；本次最终准入审计在分支
`p1-nrs-prereg-07-final-audit`（审计基线 HEAD `71b3359db2b69a4502271dd95fe1d556e20323bb`）上进行
**日期：** 2026-12-09

---

## 0. 本文档不授予任何权限

```text
本文档 = 申请材料（APPLICATION），不是授权（AUTHORIZATION）。
本文档不开启 Test，不访问 Test，不计算任何 Test 指标，不冻结 FPR 界值，
不修改协议/代码/运行记录，不改变任何 gate 或治理状态。
```

`experiment_authorisation` 仍为 `NOT_GRANTED`；`seal_status` 仍为 `DEFERRED_PENDING_REVIEW`；
`G18` 仍为 `BLOCKED_PENDING_OWNER_DECISION`；`margin` 仍为 `null`；`test_accessed = false`。
任何权限只能来自**项目负责人的单独书面授权文件**（见 §4）。

---

## 1. 当前审计结论与治理状态

**W1 最终准入审计发现（决定性）：** 冻结协议声明的切分是 `FB_v1.1_90_10`（Fit = 官方 train 前
90%，Calibration = 其余 10%，无 Val；见 `configs/protocol/paper1_prereg_v1.yaml`
`data.split_definition`），`results/preregistration/data_fingerprints.json` 也是五数据集 90/10
清单；但 `src/data/splits.py::build_splits`（`fit_frac=0.6, val_frac=0.2`）、
`src/data/dataset.py::prepare_dataset`（默认 0.6/0.2）以及按默认调用的 `src/training/h1.py`、
`src/training/pipeline.py` 使实际执行落为 60/20/20。五个 PREREG-07 训练运行与五个 H1 运行
**全部是 60/20/20**。因此：

```text
G89 = FAIL（协议声明与实际执行的切分冲突）
final_admission_status = TRAINING_STAGE_BLOCKED_AUDIT_REQUIRED
```

G89 机器可读记录：`results/prereg07/g89_split_consistency.json`（`gate="G89"`、`status=FAIL`、
`owner_decision=PENDING`）；W1 审计文档与细粒度证据：`docs/PREREG_07_SPLIT_PROVENANCE_AUDIT.md`、
`results/prereg07/split_provenance_audit.json`、`results/prereg07/split_provenance_audit.csv`
（其中 `consistency_status = CONFLICT_PROTOCOL_90_10_VS_EXECUTION_60_20_20`，
`actual_equals_code_default_60_20_20 = true`）。

现有 PREREG-07 训练/H1 结果是**协议不一致的训练阶段证据**，**不是**正式 Paper 1 结果，
**不得**用于任何 Test 相关声明或 H2/H3/H4 结论；其对 FPR 界值的选择也不具证据资格。

**治理状态（不可由 DeepSeek/AI 修改）：**

```text
experiment_authorisation = NOT_GRANTED
seal_status = DEFERRED_PENDING_REVIEW
G18 = BLOCKED_PENDING_OWNER_DECISION
margin = null
OWNER_DECISION = PENDING
test_accessed = false
```

**注意：** `results/prereg07/acceptance.json`（G71–G88）记录的
`final_status = TRAINING_STAGE_COMPLETE_PENDING_TEST_AUTHORIZATION` 是**本次最终准入审计之前**的
状态；最终准入审计新增 **G89 = FAIL** 并给出 `TRAINING_STAGE_BLOCKED_AUDIT_REQUIRED`，以后者为准。
`acceptance.json` 的 `blocked` 字段本身也已记录"formal Test access NOT_GRANTED / H1–H4 formal
hypothesis tests not authorised / G18 FPR non-inferiority margin BLOCKED"。`

---

## 2. 已就绪项（可核验；"就绪"仅指材料/证据存在，不等于具备 Test 授权条件）

> 说明：第 13 项是**审计结果已出（结论为 FAIL）**，列在此处是因为"审计已完成、结论可引用"，
> 它**不是**就绪证据，且在 §3 中同时作为阻塞项列出。

| # | 项目 | 状态 | 证据引用 |
|---|---|---|---|
| 1 | 五数据集原始数据身份核验 | 就绪 | `results/prereg07/data_recovery.json`；`results/prereg07/acceptance.json` G72（SMAP：identity=true、raw_hash_match train/test/label 全 true、label_values_match=true、逐元素 0 差异）、G73（WADI：identity=true、raw_hash_match train/test=true、label 以逐元素比对、0 差异）、G71（PREREG-06 三个历史 run 逐字节未变）；`data/manifests/raw_file_hashes.json`、`results/preregistration/data_fingerprints.json` |
| 2 | 五数据集训练阶段运行（19 组，cuda） | 就绪（仅训练阶段） | `results/prereg07/training_summary.json`（`n_datasets_trained=5`、`devices=["cuda"]`、RTX 5080）；`acceptance.json` G74/G75（5 个 cuda run、模型覆盖无缺失）；`docs/PREREG_07_ACCEPTANCE_REPORT.md` §1（A1/A2/A_cap/B1/B2/C1/C2 + D1/D2/D3/D4/D4′/E 共 19 组）。**注意：这些运行的切分是 60/20/20，见 §3 第 1、2 项。** |
| 3 | D/E 五真实种子 42–46 | 就绪 | `acceptance.json` G76（n_runs=5）；`results/runs/*/run.json` 的 `control_seeds=[42,43,44,45,46]`（非复制种子）；协议 `research.seed_and_statistical_unit.required_seeds` |
| 4 | 多尺度 32/128/512 | 就绪 | `acceptance.json` G77；`training_summary.json` 中 `B2_w32/B2_w128/B2_w512` 的 mean/KS/ESS/exceed 字段；H3/H4 校准集冻结秩融合产物（训练阶段证据） |
| 5 | 五数据集 H1（5/5 OK，p=2.0e-4，5000/5000） | 就绪（Fit 阶段证据） | `training_summary.json` 的 `h1` 数组：五数据集均 `status=OK`、`effective=5000`、`failed=0`、`denominator=5001`、`p=0.0001999600079984003`；`results/prereg06/h1/prereg06_h1_{swat,psm,msl,smap}/*` 与 `prereg07_h1_wadi/*` 的 `h1.json`（`test_accessed=false`）；`acceptance.json` G78 |
| 6 | GPU/CPU 独立复算 | 就绪 | `results/prereg06/recompute_summary.json`（`n_runs=5`、`all_pass=true`）；`results/prereg06/recompute/*.json` 的 `max_abs_diff`：MSL 8.04e-7、SMAP 3.50e-7、SWaT 6.54e-8、PSM 3.14e-8…，均 ≤ 8.1e-7；`acceptance.json` G79 |
| 7 | B2 科学风险披露（含 SMAP −0.644 反向相关、D2/D3/E 高相关风险） | 就绪 | `docs/PREREG_07_B2_SCIENTIFIC_RISK.md`：SMAP B2–D2 秩相关 **−0.644**、B2–E **−0.641**（方向相反）；SWaT/PSM/WADI 的 B2–D2 ≈ 0.982–0.996、B2–D3 0.844–0.995、B2–E 0.738–0.945（高相关，H2-D/E 可能失败）；MSL 中间（0.851/0.521/0.781）；D4′ 五数据集均 ≈ 0；`results/prereg07/b2_diagnostic_summary.json`；`acceptance.json` G81（未修改 B2/负对照/比较族） |
| 8 | 协议版本 + 历史 hash | 就绪 | `configs/protocol/paper1_prereg_v1.yaml`（v1.3.0 / `ea2a57f3…`）；`results/prereg07/protocol_provenance.json` 六个历史 commit 的 `declared_hash == computed_hash`；五个 run 的 `protocol_hash` 全部匹配当前 hash（G82）；PREREG-05 的 `1a877df9…` 为 H1 锁定前历史版本，历史记录未改写 |
| 9 | 数据指纹 | 就绪（但内容与执行冲突，见 §3.1） | `results/preregistration/data_fingerprints.json`：`protocol="FB_v1.1_90_10"`，五数据集（msl/smap/psm/swat/wadi）的 raw CSV sha256、canonical array sha256、shape、split 边界；`results/prereg07/data_fingerprints.json` |
| 10 | Test 隔离（所有记录 `test_accessed=false`） | 就绪 | `training_summary.json`：`all_test_accessed_false=true`，5 个 run 均 `test_accessed=false`；5 个 `run.json` 与 5 个 `h1.json` 均 `test_accessed=false`；`acceptance.json` G84；B2 诊断仅用 Fit/Val/Calib（`b2_diagnostic_summary.json` `no_test_access=true`）。**隔离就绪 ≠ 允许访问 Test。** |
| 11 | 自动化测试 | 就绪 | `acceptance.json` G86：`383 passed, 1 skipped in 9.34s`（pytest，验收基线） |
| 12 | Git 远端同步 | 就绪（验收基线） | `acceptance.json` G87：分支 `p1-nrs-prereg-07`、`head = remote_head = 89702c6…`、`clean=true`。本次审计分支 `p1-nrs-prereg-07-final-audit` 的提交/推送由 Lead 负责；本文件不声明该分支已推送 |
| 13 | **G89 结果 = FAIL（审计已完成，结论为失败）** | **FAIL** | 见 §1 与 §3.1：协议 `data.split_definition`（90/10）↔ `src/data/splits.py`/`src/data/dataset.py`（60/20/20）↔ 五个 run 的 fit/val/calib 行数（60/20/20）↔ `data_fingerprints.json`（90/10）四方冲突 |

---

## 3. 未就绪项（阻止正式 Test 授权）

| # | 项目 | 状态 | 说明 / 证据 |
|---|---|---|---|
| 1 | **G89 = FAIL / 切分冲突未解决** | **阻塞** | 协议声明 `FB_v1.1_90_10`（Fit=前 90%，Calibration=其余 10%，无 Val），`results/preregistration/data_fingerprints.json` 为五数据集 90/10 清单；但 `src/data/splits.py::build_splits` 默认 `fit_frac=0.6, val_frac=0.2`、`src/data/dataset.py::prepare_dataset` 默认 0.6/0.2，`src/training/h1.py` 与 `src/training/pipeline.py` 调用 `prepare_dataset(dataset)` 未传 `split_config`。实际运行行数严格为 60/20/20：SWaT 284040/94680/94680、MSL 34990/11663/11664、PSM 79489/26496/26496、SMAP 81110/27037/27036、WADI 470743/156914/156914（`results/prereg07/training_summary.json`）；`data_recovery.json` 亦记录 `split_definition: fit_frac=0.6, val_frac=0.2`。另有协议 `split_definition.source` 引用的 `src/datasets/loader.py` 不存在。机器记录：`results/prereg07/g89_split_consistency.json`、`results/prereg07/split_provenance_audit.json`。 |
| 2 | PREREG-07 训练结果协议不一致，待负责人决定 | **阻塞** | 全部训练/H1 证据产生于 60/20/20，属训练阶段证据而非正式结果；需负责人在"批准 90/10 并重训"与"批准 append-only 协议修订（新版本+新 hash，重新锁定全部 provenance/指纹）"之间作出决定，并在决定后重做训练阶段证据与复核。 |
| 3 | FPR margin 未冻结 | **阻塞（G18）** | `evaluation.fpr_non_inferiority.status=BLOCKED_PENDING_OWNER_DECISION`、`margin=null`；决策材料 `docs/PREREG_07_FPR_OWNER_DECISION.md`（W5，四指标/统计方法/空白决策区块）。负责人不得用任何本轮结果反推界值。 |
| 4 | 正式 Test 未授权 | **阻塞** | `experiment_authorisation=NOT_GRANTED`；协议 `governance.forbidden_now` 禁止正式训练/H1–H4 执行/新正式结果生成。 |
| 5 | H2-A / H2-D / H2-E / H2-CAP 未运行 | **未运行** | 四族比较需要 Test 标签与正式授权；当前仅有训练阶段 Val/Calib 诊断（`b2_diagnostic_summary.json`）。`acceptance.json` `blocked` 明确记录"H1–H4 formal hypothesis tests not authorised"。 |
| 6 | H3 / H4 未运行 | **未运行** | 仅有多尺度 B2 评分与校准集冻结秩融合的训练阶段产物；正式配对检验需 Test。 |
| 7 | 协议封印未批准 | **阻塞** | `seal_status=DEFERRED_PENDING_REVIEW`；最终封印须 ChatGPT 独立复审 + 项目负责人批准。`final_freeze.json` 为外部历史记录（`f90fff26…`，负责人"保留"决定，`p1_modified=false`），不替代协议封印。 |

---

## 4. 授权边界（只有单独的负责人批准才能越过）

### 4.1 授权前必须全部满足的前置条件

1. **G89 已有负责人决定并记录**：或批准 90/10 并重训全部训练阶段证据；或批准
   **append-only** 协议修订（新版本号+新 hash，旧版本历史保留不改写），并重新锁定
   provenance/数据指纹/运行记录；
2. 按 1 决定重做后的训练阶段证据经复核一致（含 60/20/20 不再出现在任何正式记录中的确认）；
3. **四个 FPR 界值已由负责人冻结**（见 `docs/PREREG_07_FPR_OWNER_DECISION.md` §4），且在本轮
   任何 Test 结果被查看之前完成；`margin` 已从 `null` 变为四元组且满足单位一致性；
4. `seal_status` 的复审/封印路径按流程批准，或由负责人明确书面豁免并记录理由；
5. **存在单独的、可审计的负责人书面授权**，将 `experiment_authorisation` 置为 `GRANTED`
   或明确写明等价授权（本项目当前没有任何此类文件）；
6. 本申请（W5/W6）与最终准入审计证据已由 Lead 提交并可通过 Git 追溯。

### 4.2 授权后才允许执行的工作（且仅限这些）

* 在五个数据集上**一次性**执行正式 Test 评分（A/B/C/D/E 组，使用冻结配置）；
* H2-A（B2 vs A2）、H2-D（B2 vs D）、H2-E（B2 vs E）、H2-CAP（B2 vs A_cap）四族比较；
* H3（32 vs 512）与 H4（32+128+512 vs 32+512）配对差值检验；
* FPR 四项指标的单侧 U95 判定（PASS/FAIL/NOT_IDENTIFIABLE，按冻结 margin 与状态优先级）；
* 事件级评价（Recall/Precision/延迟；`merge_gap=5`、命中窗口、最大基数+最小总延迟匹配；
  **禁止 point-adjust**；事件 bootstrap 仅限 Recall，5000 次、seed 2026）；
* 按协议报告 realised Test FPR、时间块 FPR、阈值 CI、ESS、有效尾部点、identifiability 等诊断。

### 4.3 最终授权文件必须记录的字段

| 字段 | 要求 |
|---|---|
| 授权人 | 姓名 + 角色（项目负责人；不得为 AI 或代理） |
| 授权时间 | UTC 时间戳 |
| 协议版本 | 授权时生效的版本号（当前 v1.3.0；若 G89 走修订则记录新版本号） |
| 协议 hash | 授权时生效的完整 hash（当前 `ea2a57f3…`；修订后为新 hash） |
| 允许的数据集 | 明确列出（五个数据集全集，或明确子集；默认仅 SWaT/PSM/MSL/SMAP/WADI） |
| 允许的比较族 | F-H2A、F-H2D、F-H2E、F-H2CAP；H3；H4（分开列明） |
| 允许的统计检验 | 配对非重叠块 bootstrap（5000）、Holm（五数据集族内）、FPR 单侧 U95（四指标）、事件 bootstrap（5000/seed 2026，仅 Recall）、未调整 CI 标注 |
| 冻结的 FPR 界值 | 引用 `docs/PREREG_07_FPR_OWNER_DECISION.md` 的四个数值，逐项抄录 |
| 数据指纹 | 引用 `results/preregistration/data_fingerprints.json`（或重训后的新清单 hash） |
| Test 使用条款 | 仅评估一次；评估后不得改配置重跑 |
| **不得改变项** | 见 §4.4，逐条确认 |
| 有效期 / 失效条件 | 截止时间或触发失效的事件（如协议再修订、结果泄露） |

### 4.4 授权后不得改变（what must not change）

* 切分定义与用途边界（Fit/Calibration/Test；Calibration 只用于阈值校准，Test 只用一次）；
* 四个 FPR 指标的定义、单位、联合判定与状态优先级，以及 5000 次、10 块、alpha=0.05、
  `minimum_valid_reps=200`；
* 已冻结的四个 margin（不得因 Test 结果调整、重选指标或放宽界值）；
* 比较族、负对照（D/E/D4′）、Holm 单位（数据集×比较族）、seed 策略（D/E 五个真实种子 42–46，
  禁止复制确定性结果冒充种子）；
* 主协议 P-CAL 与 linear 分位数（禁止混用 P-ADAPT/P-BUDGET 或历史 `higher` 模块）；
* 事件匹配规则（`merge_gap=5`、命中窗口、最大基数+最小总延迟）、禁止 point-adjust；
* H2 的四个必要条件与 H3/H4 支持规则；不得删除、重排或改写；
* Test 只评估一次：看过 Test 结果后不得修改任何配置再次运行。

---

## 5. 风险与不确定性（随申请一并披露）

1. **G89 未解决前不得开启 Test。** 否则 Test 的严格性会被训练阶段切分不一致污染，任何 Test
   结论都无法声称"按预注册协议产生"。
2. **B2 特异性风险：** SMAP 上 B2 与 D2/E 反相关（−0.644/−0.641）；SWaT/PSM/WADI 上错误参考图
   （D2）、时间错位（D3）、随机图（E）仍高度复现 B2 评分（0.74–0.996）。因此 H2-D/H2-E 可能
   不成立；D4′ 全数据集 ≈0 只证明"对跨变量时间对齐敏感"，不等于"特异"。
3. **校准迁移：** Calib→Val 的 KS 为 0.03–0.47；真实 Test FPR 可能偏离目标；低 FPR 工作点
   可能触发 `target_fpr × calibration_ESS >= 10` 的 `NOT_IDENTIFIABLE`。
4. **FPR 界值与判定：** 在负责人冻结界值前 `G18` 保持阻塞；非显著差异不得当作非劣性；大界值
   会使该约束实质失效，必须在论文中如实说明。
5. **结果风险：** 即使获得授权，H2/H3/H4 也可能失败；失败必须作为有效研究结论报告，不得修改
   协议、负对照或比较族来规避。
6. **证据重做风险：** 若负责人选择批准 90/10 并重训，则 §2 中的训练阶段证据（运行、H1、复算、
   指纹、验收 gates）都需在 90/10 下重做并重新核验；本文件记录的是**当前 60/20/20 执行**的
   证据状态，不得在重训后直接沿用。

---

## 6. 申请结论

* 五数据集训练覆盖、B2 风险披露、协议与数据溯源、Test 隔离、自动化测试与 Git 基线均已有
  可核验材料（§2）；
* 但 **G89 = FAIL（协议 90/10 vs 执行 60/20/20）尚未解决**，训练阶段证据协议不一致；FPR margin
  未冻结（`G18`）；正式 Test 未授权（`NOT_GRANTED`）；H2/H3/H4 未运行；协议未封印（§3）。
* 因此**当前不具备正式 Test 授权条件**；本申请不予通过，除非 §4.1 全部满足并由负责人签署
  §4.3 字段。

```text
本文档不授予任何权限。
experiment_authorisation = NOT_GRANTED
seal_status = DEFERRED_PENDING_REVIEW
G18 = BLOCKED_PENDING_OWNER_DECISION
margin = null
OWNER_DECISION = PENDING
G89 = FAIL
test_accessed = false
```

任何 Test 访问、H2-A/H2-D/H2-E/H2-CAP/H3/H4 执行、Test 指标计算或正式统计检验，都只能由
**项目负责人单独的书面授权**开启；在此之前全部禁止。
