# Paper 1 预注册验收报告（ACCEPTANCE REPORT）— v1.2

**文档编号：** D5 · `docs/ACCEPTANCE_REPORT.md`
**阶段：** P1-NRS-PREREG-03（定向修订与独立验收）
**修订基线：** `dc58a34`（PREREG-02 HEAD）；分支 `p1-nrs-prereg-03`
**协议版本：** `p1-nrs-prereg-v1.2.0`
**协议 hash：** `6ac5c0feaee3b87079100c38a68cf9848a649cce53554429923d701225afffdf`
**封印：** `DEFERRED_PENDING_REVIEW`（未最终封印）
**日期：** 2026-12-09
**最终状态：** **REVISION_COMPLETE_PENDING_OWNER_DECISION_AND_CHATGPT_REVIEW**

> 该状态 = 所有可由项目独立完成的修订已完成且一致；**FPR 非劣界需项目负责人决定**；
> 等待 ChatGPT 复审。**未获得正式实验授权**（`governance.experiment_authorisation = NOT_GRANTED`），
> 本阶段未训练模型、未启动 H1–H4、未重跑 Baseline、未生成正式结果。

---

## 1. 总体结果

| 项目 | 结果 |
|---|---|
| 最终状态 | **REVISION_COMPLETE_PENDING_OWNER_DECISION_AND_CHATGPT_REVIEW** |
| 分支 / 基线 | `p1-nrs-prereg-03` / `dc58a34` |
| 协议 | v1.1.0 → **v1.2.0**（hash `6ac5c0fe…ffdf`） |
| v1.1.0 hash 保留 | `574df167…a9fe`（`.v1.1.0.revision.sha256.retired`） |
| 封印 | **暂缓**（`DEFERRED_PENDING_REVIEW`） |
| 验收门 | G15–G27：**12 PASS + 1 BLOCKED（G18）+ 0 FAIL** |
| 协议验证 | **78/78** |
| 一致性审计 | **33/33** |
| 单元测试 | **284 passed / 1 skipped** |
| 正式运行记录 | **0** |
| 正式训练 / 正式结果 | **无 / 无** |

---

## 2. G15–G27 验收表

| Gate | 内容 | 状态 | 证据 |
|---|---|---|---|
| G15 | H1 块划分 | PASS | 公式/文档/代码一致；103 行示例；6 个 n 值测试 |
| G16 | Seed 设计 | PASS | 主单位=数据集；确定性组 7 个；D/E 多 seed 仅稳定性 |
| G17 | 事件匹配 | PASS | 命中窗口、迟到策略、最大基数+最小延迟、边界测试 |
| **G18** | **FPR 决策** | **BLOCKED_PENDING_OWNER_DECISION** | 非劣界未冻结；`margin=null`；设计文档完成 |
| G19 | A_cap | PASS | 四维容量；闭式估计器不可参数匹配 → NOT_IDENTIFIABLE |
| G20 | Bootstrap | PASS | paired non-overlapping block bootstrap；目标/有效次数分离 |
| G21 | Event Precision | PASS | 原始/合并/匹配/未匹配计数 + 明细 |
| G22 | 四层一致性 | PASS | 一致性审计 33/33 |
| G23 | 测试 | PASS | 284 passed / 1 skipped |
| G24 | 协议验证 | PASS | 78/78 |
| G25 | 版本与哈希 | PASS | v1.2.0；新 hash；旧 hash 保留 |
| G26 | 治理保护 | PASS | NOT_GRANTED；守卫拒绝；0 正式运行 |
| G27 | Git 范围 | PASS | 修订分支；仅允许路径；提交后工作区干净 |

完整证据：`results/preregistration/preregistration_verification_v1_2.json`。

---

## 3. 五项 P0 + 两项 P1 修订摘要

| 项 | 修订 | 交付 |
|---|---|---|
| R1 | H1 块划分改为纯 floor 边界；删除"余数归最后一块"；NOT_IDENTIFIABLE 规则 | YAML、D1 §12.1、D2 §17.1、`stability.h1_partition/h1_identifiability`、测试 |
| R2 | Seed 与统计单位分离（数据集为主单位；时间块 bootstrap 为不确定性；seed 非独立样本） | YAML `seed_and_statistical_unit`、`SEED_AND_STATISTICAL_UNIT_AUDIT.md`、测试 |
| R3 | 事件命中窗口 `[event_start, event_start+tol]`；事件后报警不计；最大基数+最小总延迟匹配；Recall-only bootstrap | YAML `event_evaluation`、`event_eval.py`、边界/最大匹配测试 |
| R4 | FPR 非劣性框架 + A–E 联合决策；界值待负责人 | YAML `fpr_non_inferiority`、`FPR_NONINFERIORITY_DESIGN.md`、`noninferiority.py`、测试 |
| R5 | A_cap 四维容量匹配；闭式估计器仅自由度/计算/输入匹配 | YAML `groups_capacity`、`CAPACITY_MATCHING_AUDIT.md`、`capacity.py`、测试 |
| N1 | Bootstrap 类型契约化；目标/有效次数分离 | YAML `bootstrap_type/contract`、`statistics.bootstrap_contract`、测试 |
| N2 | 事件计数与明细完整报告 | YAML `required_counts/details`、`event_metrics`、测试 |

---

## 4. 未解决事项

| # | 事项 | 状态 | 影响 |
|---|---|---|---|
| 1 | **FPR 非劣界** | `BLOCKED_PENDING_OWNER_DECISION` | H2 总体无法最终判定；需负责人冻结界值 |
| 2 | `final_freeze.json` | `OPEN_EXTERNAL` | 需负责人三选一 |
| 3 | 测试期长相关 | 已披露 | bootstrap 可能低估；写入论文限制 |
| 4 | wall-clock/内存容量 | `PENDING_AUTHORISED_EXPERIMENT` | 需授权实验测量 |
| 5 | 完整英文版 | 待办 | 复审后生成 |

---

## 5. 授权状态

* `governance.experiment_authorisation = NOT_GRANTED`（未改变；代码层强制）。
* 允许：预注册文档、代码框架、单元测试、只读审计。
* 禁止：正式训练、H1–H4、W2、新增正式结果生成、提前封印。
* 下一步：提交 ChatGPT 复审；项目负责人冻结 FPR 非劣界并处置 `final_freeze.json`；
  通过后执行最终封印与实验启动申请。

---

## 6. 复核命令

```powershell
$env:PYTHONUTF8=1
cd D:\第三篇论文\P1_Multiscale_Stability

python scripts\build_revision03_baseline.py          # 修订基线
python scripts\validate_protocol.py                  # 协议 v1.2 验证（78 项）
python scripts\audit_preregistration_03_consistency.py   # 四层一致性（33 项）
python -m pytest tests -o addopts=""                 # 284 passed / 1 skipped
python scripts\verify_preregistration_03.py          # G15–G27
```
