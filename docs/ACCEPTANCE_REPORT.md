# Paper 1 预注册验收报告（ACCEPTANCE REPORT）

**文档编号：** D12 · `docs/ACCEPTANCE_REPORT.md`
**阶段：** P1-NRS-PREREG-01（研究整合与实验预注册）
**协议：** `p1-nrs-prereg-v1.0.0` · hash `c088ae4293763223baced2c674a5532a7163cf653fae37cbf08511567b2b58bf`
**日期：** 2026-12-09
**最终状态：** **PAPER1_PREREGISTRATION_READY**

> 该状态仅表示研究设计、实验协议与工程准备已经完成，**等待 ChatGPT 与项目负责人独立审核**。
> **未授权任何正式实验**：`governance.experiment_authorisation = NOT_GRANTED`，代码层会拒绝正式实验调用。
> 本阶段未重跑 Baseline、未训练任何模型、未启动 W2/H1–H4、未修改 W1.7/W1.7-R 原始证据。

---

## 1. 交付物清单（D1–D12）

| 编号 | 交付物 | 路径 | 状态 |
|---|---|---|---|
| D1 | W1.7 勘误与证据表述修订 | `docs/W1_7_ERRATA.md` | 完成 |
| D2 | R2/R4 匹配口径说明 | `docs/W1_7_R2_R4_MATCHING_CLARIFICATION.md` | 完成（不矛盾，口径不同；附独立复算） |
| D3 | final_freeze.json 责任状态 | `docs/FINAL_FREEZE_STATUS.md` | 完成（`OPEN_EXTERNAL`，不阻塞） |
| D4 | 研究目标与科学问题 | `docs/PAPER1_RESEARCH_OBJECTIVES.md` | 完成 |
| D5 | 文献综述 | `docs/LITERATURE_REVIEW_PAPER1.md` | 完成（24 篇，元数据/摘要逐条核验） |
| D6 | 实验设计 | `docs/EXPERIMENT_DESIGN.md` | 完成 |
| D7 | 正式实验预注册 | `docs/PAPER1_EXPERIMENT_PREREGISTRATION.md` | 完成（20 节齐全） |
| D8 | 实验协议真源 | `configs/protocol/paper1_prereg_v1.yaml` + `.sealed.sha256` | 完成并封印 |
| D9 | 实验溯源规范 | `docs/PROVENANCE_SPEC.md` | 完成 |
| D10 | 实验代码框架（未训练） | `src/protocol.py`、`src/provenance.py`、`src/relationships/`、`src/scoring/`、`src/evaluation/diagnostics.py` | 完成 |
| D11 | 自动化测试报告 | `tests/test_protocol.py`、`test_provenance.py`、`test_relationships.py`、`test_scoring.py`、`test_diagnostics.py`；`results/preregistration/*_validation.json` | 完成（214 passed / 1 skipped） |
| D12 | 验收报告 | 本文件 | 完成 |

**工程配套（本阶段新增，均不执行训练）**

| 文件 | 用途 |
|---|---|
| `scripts/audit_environment_prereg.py` | 非破坏性环境审计（结果 `results/preregistration/environment_prereg.json`） |
| `scripts/build_data_fingerprints.py` | 数据指纹与切分边界（`results/preregistration/data_fingerprints.json`） |
| `scripts/validate_protocol.py` | 协议字段/一致性/哈希校验 + `--seal` |
| `scripts/validate_data.py` | 数据指纹/切分/标签完整性校验 |
| `scripts/verify_literature_metadata.py` | Crossref/OpenAlex 文献元数据核验 |
| `scripts/audit_run_matching_scope.py` | R2/R4 匹配口径独立复算 |
| `scripts/verify_preregistration.py` | G0–G5 总验收检查 |

---

## 2. 六个验收门（G0–G5）

### G0 — W1.7-R 收尾

| 通过条件 | 证据 | 结果 |
|---|---|---|
| 勘误文件完成 | `docs/W1_7_ERRATA.md`（E1 相关性、E2 七常量、E3 证据等级；含原始 blob 基线） | **PASS** |
| R2/R4 匹配口径得到解释 | `docs/W1_7_R2_R4_MATCHING_CLARIFICATION.md` + `results/preregistration/matching_scope.json`（RAW 429×1+1×2；CLASSIFIED 430×1） | **PASS** |
| final_freeze.json 责任问题得到记录 | `docs/FINAL_FREEZE_STATUS.md`（`OPEN_EXTERNAL`，负责人确认未获得） | **PASS（外部待处理）** |
| 原始文件保护检查通过 | 4 个 W1.7 原始文件 blob 与基线一致（`verify_preregistration` 检查 6 项） | **PASS** |

### G1 — 研究问题冻结

| 通过条件 | 证据 | 结果 |
|---|---|---|
| 五个研究问题有明确科学定义 | `PAPER1_RESEARCH_OBJECTIVES.md` §2（三层定义）与 §3（RQ1–RQ5） | **PASS** |
| H1–H4 可被证伪 | 每个假设给出"支持/不支持/无法判定/所需负对照/可能被泄漏或容量解释" | **PASS** |
| 研究范围未偏离异常检测主线 | §1.2 明确不回答"最强检测器"、不做因果、不做跨域泛化声明 | **PASS** |
| 不把关系估计等同于因果发现 | §2 明确"统计依赖/条件响应/滞后关系"；引用 JAIR 因果综述为边界 | **PASS** |

### G2 — 文献审查

| 通过条件 | 证据 | 结果 |
|---|---|---|
| 核心相关研究充分覆盖 | 24 篇，覆盖 10 个主题；KDD/AAAI/ICLR/NeurIPS/ICDM/VLDB/TKDE/CSUR/JAIR/ICML | **PASS** |
| 基线与已有工作差异明确 | 文献综述 §9/§10 + 研究目标 §5.5 对照表 | **PASS** |
| 创新性有文献支持 | 五个研究空缺逐条对应文献 | **PASS** |
| 未重复已有核心问题 | 关系稳定性前提与随机关系容量对照在核验范围内无对应工作 | **PASS（需 ChatGPT 复核）** |

### G3 — 评价协议冻结

| 通过条件 | 证据 | 结果 |
|---|---|---|
| 主协议明确 | P-CAL；P-BUDGET 仅诊断（`evaluation.protocol_tiers`） | **PASS** |
| 数据切分明确 | FB v1.1 90/10（五数据集边界见指纹文件；与 P1 60/20/20 严格分离） | **PASS** |
| 校准规则明确 | 线性分位（与 430 条基线一致）；Calibration 只用于阈值 | **PASS** |
| FPR/ESS/有效尾部点/时间分块明确 | `reporting.*` 全部强制；`identifiability` 规则已写入 | **PASS** |
| 多重检验与不确定性方法明确 | 时间块 bootstrap 5000、Holm、Cliff's δ、事件级重采样 | **PASS** |
| 元数据溯源规范通过测试 | `docs/PROVENANCE_SPEC.md` + `src/provenance.py` + 测试 | **PASS** |

### G4 — 模型与实验设计冻结

| 通过条件 | 证据 | 结果 |
|---|---|---|
| 五个研究问题均有对应实验 | `EXPERIMENT_DESIGN.md` §1.1 映射表 | **PASS** |
| 主要对照组齐全 | A/A_cap/B1/B2/C + D1–D4 + E | **PASS** |
| 消融与负对照齐全 | ABL-1…ABL-6；D/E 负对照定义 | **PASS** |
| 模型复杂度与计算预算明确 | 参数匹配、预算上限、GPU 小时在启动申请中确认 | **PASS（预算待启动申请确认）** |
| 超参数选择规则明确 | 仅 Fit 内块稳定性选择；禁止测试/标签 | **PASS** |
| 不存在测试标签泄漏 | 数据用途约束 + 评分 API 无标签参数 + 测试断言 | **PASS** |

### G5 — 独立预注册验收

| 通过条件 | 证据 | 结果 |
|---|---|---|
| 完整预注册文档提交 | D7（20 节）+ D4/D6 | **PASS** |
| 代码框架测试通过 | 214 passed / 1 skipped | **PASS** |
| 数据协议验证通过 | `data_validation.json`：58/58 | **PASS** |
| 所有关键决策可追溯 | 协议哈希、数据指纹、文献核验、误错记录、匹配复算 | **PASS** |
| 未发生未经授权的正式训练/实验 | 无 `results/runs/`、无 ledger、governance=NOT_GRANTED | **PASS** |

---

## 3. 关键验证数字

| 项目 | 结果 | 来源 |
|---|---|---|
| 协议封印哈希 | `c088ae4293763223baced2c674a5532a7163cf653fae37cbf08511567b2b58bf` | `protocol_validation.json`（16/16 校验通过） |
| 数据校验 | 58/58 通过（5 数据集 × 指纹/切分/标签/一致性） | `data_validation.json` |
| 单元测试 | **214 passed, 1 skipped**（新增 56 项：protocol/provenance/relationships/scoring/diagnostics） | `verify_preregistration` |
| 文献核验 | 24 篇，元数据 20/24 经 Crossref 严格匹配，24/24 摘要可得；其余 4 篇为 Crossref 截断标题但经 OpenAlex 全文标题确认 | `literature_verified.json` |
| W1.7 原始 blob | 4/4 未变 | `verify_preregistration` |
| 被审查项目 | 无文件在审查开始后被修改（mtime 校验） | `verify_preregistration` |
| 正式运行记录 | 0 条（无 `results/runs/`） | `verify_preregistration` |

---

## 4. 保护声明

1. **W1.7 / W1.7-R 原始证据未修改**：`docs/W1.7_CALIBRATION_TRANSFER_DIAGNOSIS.md`、
   `docs/W1.7_PROTOCOL_RECOMMENDATION.md`、`docs/W1.7_ACCEPTANCE.md`、
   `results/audit/w17_g_synthesis.json` 的 git blob 与基线一致（见 D1 §0）。
2. **全量 Baseline 项目未被修改**：`D:/第三篇论文/` 在 W1.7-R 审查开始后无文件修改；本次预注册阶段
   只读该项目的 canonical 数据与 430 条评分。
3. **未训练任何模型**：`governance.experiment_authorisation = NOT_GRANTED`，`src.protocol` 的守卫在
   任何正式实验调用处抛出 `ExperimentNotAuthorised`；仓库中不存在 `results/runs/` 运行记录。
4. **未删除/覆盖历史结果**：本阶段新增文件全部位于 `docs/`、`configs/`、`src/`、`scripts/`、
   `tests/`、`results/preregistration/`。

---

## 5. 未解决事项与待审事项

| 事项 | 状态 | 处理 |
|---|---|---|
| H1–H4 的编号、陈述、门禁 | 候选冻结 | **待 ChatGPT 审核**（D7 §23） |
| 三层概念定义 | 候选冻结 | 待审 |
| 创新性主张（收缩为科学问题+评估框架） | 候选冻结 | 待审 |
| `final_freeze.json` 未提交修改 | `OPEN_EXTERNAL` | 需原项目负责人决定保留/恢复/重新冻结（D3） |
| 协议在评审后重新封印 | 待办 | 评审通过后 `validate_protocol.py --seal` 一次 |
| 中英文双语正式稿 | 本轮提供中文主稿 + 英文摘要块 | 评审通过后生成完整英文版 |
| 旧 P1 校准模块使用 `method="higher"` | 已知实现差异 | Paper 1 一律使用 `threshold_at_fpr_linear`（线性，与 430 条基线一致）；禁止混用 |
| 关系评分器计算复杂度 O(T·W) | 已知 | 正式实验前需向量化/分块优化；不影响预注册 |
| 事件级指标脚本接线 | 待办 | 正式实验阶段接入现有 `src/evaluation/events.py`（禁用 point-adjust） |
| 文献数据集/基线字段部分为 S/N 级 | 已标注 | 论文写作阶段逐条核对原文表格 |

---

## 6. 结论与下一步

* **G0–G5 全部通过（G0 的外部治理项不阻塞预注册）**，最终状态 **PAPER1_PREREGISTRATION_READY**。
* 该状态**不等于**获得正式实验启动权限。下一步必须：
  1. 提交 ChatGPT 独立审核（研究问题、假设、创新性、协议、统计方案）；
  2. 获得项目负责人对 `final_freeze.json` 的处置决定；
  3. 提交正式实验启动申请（范围、配置、预算、交付物），获批准后方可运行 H1–H4。
* 在获得批准前，**所有正式训练、H1–H4 实验与新增正式结果生成保持停止**。

---

## 7. 复核命令

```powershell
$env:PYTHONUTF8=1
cd D:\第三篇论文\P1_Multiscale_Stability

python scripts\audit_environment_prereg.py      # 环境（非破坏性）
python scripts\build_data_fingerprints.py       # 数据指纹
python scripts\validate_protocol.py             # 协议校验（已封印）
python scripts\validate_data.py                 # 数据校验
python -m pytest tests -o addopts=""            # 214 passed / 1 skipped
python scripts\verify_preregistration.py        # G0–G5 总验收
```
