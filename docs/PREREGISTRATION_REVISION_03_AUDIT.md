# PREREG-03 独立修订审计报告（PREREGISTRATION REVISION 03 AUDIT）

**文档编号：** D4（PREREG-03）· `docs/PREREGISTRATION_REVISION_03_AUDIT.md`
**阶段：** P1-NRS-PREREG-03
**修订基线：** `dc58a34`（PREREG-02 HEAD），分支 `p1-nrs-prereg-03`
**协议：** v1.1.0（`574df167…a9fe`）→ **v1.2.0**（hash `6ac5c0fe…ffdf`）
**封印：** `DEFERRED_PENDING_REVIEW`（未最终封印）
**最终状态：** **REVISION_COMPLETE_PENDING_OWNER_DECISION_AND_CHATGPT_REVIEW**
**日期：** 2026-12-09

---

## 1. 审计方法

1. **四层交叉核对**：研究目标（D1）/ 实验设计（D2）/ 预注册（D3）/ YAML（D4）/ 代码与测试。
2. **自动一致性审计**：`scripts/audit_preregistration_03_consistency.py` → 33 项检查。
3. **协议验证**：`scripts/validate_protocol.py` → 78 项检查（v1.2.0 新 schema）。
4. **全量测试**：`pytest tests` → 284 passed / 1 skipped。
5. **独立验收**：`scripts/verify_preregistration_03.py` → G15–G27（13 门）。
6. **保护检查**：W1.7 四个原始 blob、W1.7-R 目录、无正式运行记录、授权状态。

---

## 2. 五项 P0 修订的验收结果

| 工作包 | 修订前问题 | 修订后 | 状态 | 证据 |
|---|---|---|---|---|
| **R1** H1 块划分 | `edges_i=floor(...)` 与"余数归最后一块"互相矛盾 | 纯 floor 边界；余数由公式分配；103 行示例；NOT_IDENTIFIABLE 规则 | **PASS** | YAML 字段、`h1_partition`、6 个 n 值测试、四层无未否定旧表述 |
| **R2** Seed/统计单位 | 五 seed 与确定性方法、dataset_seed_pair 冲突 | 确定性组单 seed 42；D/E 多 seed 仅稳定性；主单位=数据集；不确定性=时间块 bootstrap | **PASS** | YAML `seed_and_statistical_unit`、审计文档、validate 检查 |
| **R3** 事件匹配 | 事件结束后 100 步报警可算命中；贪心无最优保证 | 命中窗口 `[event_start, event_start+tol]`；事件后报警不计；最大基数+最小总延迟 | **PASS** | YAML、`event_eval.py`、边界/最大匹配/brute-force 测试 |
| **R4** FPR 非劣性 | 无联合决策规则 | 框架+A–E 决策矩阵；界值待负责人冻结 | **PASS（框架）/ G18 BLOCKED** | YAML `fpr_non_inferiority`、设计文档、`noninferiority.py` |
| **R5** A_cap | 只用参数量匹配；闭式估计器无法匹配 | 四维分开；闭式估计器仅自由度/计算/输入匹配；不可匹配→NOT_IDENTIFIABLE | **PASS** | YAML `groups_capacity`、容量审计文档、`capacity.py` |

**两项 P1：**

| 工作包 | 结果 | 证据 |
|---|---|---|
| N1 Bootstrap 类型 | 明确为 paired non-overlapping block bootstrap；目标/有效次数分离 | YAML `bootstrap_type/contract`、`statistics.bootstrap_contract`、3 个测试 |
| N2 Event Precision 完整报告 | 原始/合并/匹配/未匹配计数 + 匹配明细 + Recall/Precision/Delay | YAML `required_counts/details`、`event_metrics`、测试 |

---

## 3. G15–G27 验收表

| Gate | 内容 | 状态 | 证据 |
|---|---|---|---|
| G15 | H1 块划分 | **PASS** | YAML example_103 = code h1_partition(103) = [10,10,10,11,10,10,11,10,10,11]；D1/D2/D3 一致 |
| G16 | Seed 设计 | **PASS** | primary_unit=dataset；确定性组 7 个、随机组 {D,E}；审计文档存在 |
| G17 | 事件匹配 | **PASS** | 命中窗口/迟到策略/最大基数算法；代码含 `match_events` 与 greedy 对照 |
| G18 | FPR 决策 | **BLOCKED_PENDING_OWNER_DECISION** | `status=BLOCKED_PENDING_OWNER_DECISION`、`margin=null`；需负责人冻结界值 |
| G19 | A_cap | **PASS** | 四维容量定义、审计文档、`capacity.py` |
| G20 | Bootstrap | **PASS** | 类型/契约/代码一致 |
| G21 | Event Precision | **PASS** | 7 项计数 + 明细字段 + 代码字段 |
| G22 | 四层一致性 | **PASS** | 一致性审计 33/33 |
| G23 | 测试 | **PASS** | **284 passed / 1 skipped** |
| G24 | 协议验证 | **PASS** | **78/78** |
| G25 | 版本与哈希 | **PASS** | v1.2.0；hash `6ac5c0fe…ffdf`；v1.1.0 hash 已保留 |
| G26 | 治理保护 | **PASS** | NOT_GRANTED；守卫拒绝；0 正式运行 |
| G27 | Git 范围 | **PASS** | 分支 `p1-nrs-prereg-03`；仅允许路径修改 |

> **BLOCKED 不计为 PASS。** G18 的阻塞是治理性的：FPR 非劣界必须由项目负责人依据应用容忍度
> 在查看本轮 Test 结果前冻结；DeepSeek 不得自行编造百分比。

---

## 4. 关键数字

| 项目 | 值 |
|---|---|
| 协议版本 / hash | `p1-nrs-prereg-v1.2.0` / `6ac5c0feaee3b87079100c38a68cf9848a649cce53554429923d701225afffdf` |
| 旧 hash 保留 | `574df167…a9fe`（`.v1.1.0.revision.sha256.retired`） |
| 协议验证 | 78/78 PASS |
| 一致性审计 | 33/33 PASS |
| 单元测试 | 284 passed / 1 skipped |
| 验收门 | 12 PASS + 1 BLOCKED + 0 FAIL |
| 正式运行记录 | 0 |
| 授权 | NOT_GRANTED |

---

## 5. 未解决事项与封印判断

| # | 事项 | 影响 | 处理 |
|---|---|---|---|
| 1 | FPR 非劣界未冻结 | H2 总体无法最终判定（G18 BLOCKED） | 项目负责人给出应用容忍度并冻结 |
| 2 | `final_freeze.json` `OPEN_EXTERNAL` | 历史项目冻结清单未确认 | 负责人三选一 |
| 3 | 测试期长相关（PSM/SWaT/WADI） | bootstrap 可能低估不确定性 | 已披露，写入论文限制 |
| 4 | wall-clock/内存容量数值 | 需授权实验 | 标记 PENDING_AUTHORISED_EXPERIMENT |
| 5 | 完整英文版文档 | 形式交付 | 复审后生成 |
| 6 | 关系评分器 O(T·W) 复杂度 | 正式实验前优化 | 不影响协议 |

**是否影响封印？** 三层定义、H2 统计、事件评价、协议真源均无未解决的科学问题；R1/R2/R3/R5/N1/N2
已完成且一致。唯一阻塞是 **R4 的非劣界需要负责人决定**，因此：
**不判定 NOT_READY_FOR_SEAL，但封印必须等待 ChatGPT 复审 + 负责人冻结非劣界。**

---

## 6. 结论

1. 五项 P0 修订与两项 P1 修订均已完成，代码、YAML、文档、测试四层一致（审计 33/33）。
2. 事件匹配与统计单位问题已按科学定义修正，未通过宽松解释使未来假设更易通过。
3. FPR 非劣性框架已建立并明确标为待负责人决策；未自行设定界值。
4. 原始证据受保护，无正式实验记录，授权仍为 NOT_GRANTED。

**最终状态：`REVISION_COMPLETE_PENDING_OWNER_DECISION_AND_CHATGPT_REVIEW`。**
