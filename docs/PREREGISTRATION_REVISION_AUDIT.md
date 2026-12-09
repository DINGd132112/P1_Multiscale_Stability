# Paper 1 预注册定向修订独立审查（PREREGISTRATION REVISION AUDIT）

**文档编号：** D6 · `docs/PREREGISTRATION_REVISION_AUDIT.md`
**阶段：** P1-NRS-PREREG-02
**审查对象：** 五份修订文件（D1–D5）＋协议真源（YAML）＋代码框架
**修订基线：** `fdc78c67a5d6a844b933fce5c9d29561650f1431`
**协议版本：** `p1-nrs-prereg-v1.1.0`（revision hash `574df167…a9fe`；**最终封印暂缓**）
**审查方式：** 自动一致性检查（`scripts/audit_preregistration_consistency.py`，29 项）
＋ 协议验证（`scripts/validate_protocol.py`，51 项）＋ 全量测试（251 项）
＋ 保护基线（`results/preregistration/revision_baseline.json`）
**结论：** **REVISION_COMPLETE_PENDING_CHATGPT_REVIEW**（P0 问题已解决；未发现阻塞封印的遗留问题，
但封印须待 ChatGPT 复审通过后执行）
**日期：** 2026-12-09

---

## 1. 审查范围与方法

本审查不依赖修订者自述，而是从三个独立角度交叉验证：

1. **文本一致性**：D1（研究目标）/D2（实验设计）/D3（预注册）/D4（YAML）/D5（验收）之间
   的术语、数字、比较对象是否一致。
2. **代码一致性**：`src/protocol.py` 是否唯一读取协议；三层评分器是否实现对应层级；
   B2 是否不依赖边际/条件分数；事件评价与统计模块是否与协议配置一致；守卫是否存在。
3. **证据保护**：W1.7/W1.7-R 原始文件 blob、430 条历史结果、数据切分、`final_freeze.json`
   是否未被修改；是否出现正式运行记录。

自动检查结果：**29/29 通过**（`results/preregistration/preregistration_revision_audit.json`）。

---

## 2. 交叉一致性逐项审查（任务书 W5 的 11 项）

| # | 审查项 | 结果 | 证据 |
|---|---|---|---|
| 1 | 研究目标与实验设计一致 | **PASS** | 两文档均含三层定义、B1/B2 边界、A1…E 组；`audit` 检查 1–3 |
| 2 | 实验设计与预注册一致 | **PASS** | 两文档均含 H2-A/D/E/CAP、RQ2 窗口 128、point_adjust=false；`audit` 检查 4–6 |
| 3 | 预注册与 YAML 一致 | **PASS** | YAML：128、32/128/512、四比较、事件配置、块长；`audit` 检查 7–11 |
| 4 | YAML 真正被代码读取 | **PASS** | `src/protocol.py` 是唯一读取者；`audit` 检查 12–14 |
| 5 | 评分器符合三层定义 | **PASS** | A1/A2=marginal，B1=conditional，B2=relational；B2 不 import 边际/条件评分器；`audit` 检查 15–17 |
| 6 | H1–H4 有明确判定标准 | **PASS** | YAML support_rules；D1 支持/不支持/无法判定；`audit` 检查 18–19 |
| 7 | 事件评价已接通 | **PASS** | `event_eval.py` + `test_event_eval.py` + YAML 配置；`audit` 检查 20–21 |
| 8 | 统计检验有唯一口径 | **PASS** | 5000 配对 bootstrap、Holm 族、Cliff's δ、未调整 CI 标注；`audit` 检查 22–24 |
| 9 | 低 FPR 报告符合 W1.7-R | **PASS** | identifiability 为报告门槛；诊断模块含时间分块 FPR/ESS/尾部点；`audit` 检查 25–26 |
| 10 | 无测试数据泄漏 | **PASS** | 评分 API 均无标签参数；B2 不读取评分器；`audit` 检查 27 |
| 11 | 无正式实验记录 | **PASS** | `results/runs/` 不存在；`audit` 检查 28；验收 G13 再验 |

---

## 3. P0 问题（关系异常定义 vs B1/B2 实现）的解决证据

| 问题 | 修订 | 验证 |
|---|---|---|
| B1 被当作关系异常 | B1 层级固定为 `conditional`；D1/D2/D3 均写明"B1 的增益不得作为 H2 证据" | `audit` 检查 1–3、15；G2 |
| RQ2 用 B vs A 比较 | 核心比较改为 **B2 vs A2 / A_cap / D / E** 四族 | YAML `primary_comparisons`（4 项，左端均为 B2） |
| 单假设 H2 过弱 | 拆为 H2-A/D/E/CAP，四个必要条件不得互相替代 | YAML `support_rules` / `non_support_rules`；D1/D3 |
| B2 可能被边际污染 | 五项诊断冻结（标准化前后/稳健估计器/控制边际/固定边际破坏/条件关系） | YAML diagnostics（5 项）；D2 §5；`WinsorizedPearson` 实现 |
| RQ3/RQ4 重叠 | RQ3 只做长短互补；RQ4 只做中间跨度额外价值；禁止 CI 重叠判定 | D1 §3、D2 §8、D3 §4 |

---

## 4. 关键证据数字

| 证据 | 数值 | 来源 |
|---|---|---|
| 协议版本 / revision hash | `p1-nrs-prereg-v1.1.0` / `574df167…a9fe` | `protocol_validation_v1_1.json` |
| 协议验证 | **51/51** | 同上 |
| 交叉一致性审计 | **29/29** | `preregistration_revision_audit.json` |
| 单元测试 | **251 passed, 1 skipped** | pytest |
| 分位数审计 | linear **430/430**；higher 20/430 | `revision_baseline.json` |
| 历史运行构成 | 430 = 55 组合×1 seed + 75 组合×5 seed（130 组合）；非 26×5×5 | 同上 |
| Bootstrap 块长 | msl/smap/psm 10；swat 32；wadi 28（校准分数 ACF 中位数，clamp [10,2000]） | 同上 |
| 事件配置 | merge gap 5、delay tolerance 100、min events 5、point_adjust false、bootstrap 5000 | YAML |
| 正式运行记录 | 0 | `revision_baseline.json` / 验收 G13 |

---

## 5. 发现的遗留问题（不阻塞 ChatGPT 复审，但必须披露）

| # | 问题 | 影响 | 处理 |
|---|---|---|---|
| L1 | 测试期分数 ACF 远长于校准期（PSM 中位 1010、SWaT/WADI 达 5000 上限） | 块 bootstrap 可能低估测试期不确定性 | 主块长按协议由校准分数冻结；测试 ACF 作为敏感性分析报告；写入论文 Limitations |
| L2 | 协议最终封印暂缓（`seal_status = DEFERRED_PENDING_REVIEW`） | 协议尚不可作为"已封印"引用 | ChatGPT 复审通过后执行 `validate_protocol.py --seal` |
| L3 | 旧 `*.sealed.sha256`（v1.0.0）已随修订退役 | 历史封印记录保留方式 | 已记录于 `revision_baseline.json` 与提交说明；v1.0.0 hash 为 `c088ae42…58bf` |
| L4 | `manifests/final_freeze.json` 仍为 `OPEN_EXTERNAL` | 历史项目冻结清单未最终确认 | 需原项目负责人三选一（保留/恢复/重新冻结）；不阻塞本轮 |
| L5 | RQ5 未纳入本轮授权 | 概率评分无预注册细节 | 另行提交研究方案 |
| L6 | 测试 ACF 上限截断（5000） | 长相关长度被低估 | 在敏感性分析中说明截断规则 |

**是否影响封印？** L1 与 L6 属于已披露的统计限制（不影响协议定义的可执行性）；L2/L4 属于流程状态；
**未发现**"三层定义、H2 统计、事件评价或协议真源未解决"的情形，因此**不判定 NOT_READY_FOR_SEAL**，
但按任务书要求，最终封印必须等待 ChatGPT 复审。

---

## 6. 判断

1. 五份文件（D1–D5）在概念、数字与比较对象上一致；YAML 是唯一真源且被唯一代码模块读取。
2. B1/B2 严格区分，B2 的独立性检验链完整（A2/A_cap/D/E 四族）。
3. H1–H4 均有可证伪的支持/不支持/无法判定规则；H1 的块划分与置换已冻结。
4. 事件评价接口、配置与测试在正式实验前完成；point-adjust 明确禁用。
5. 分位数口径、B2 窗口、Bootstrap 块长、低 FPR 可识别性均已冻结并记录实测证据。
6. 原始证据未被修改，无正式运行记录，授权状态仍为 NOT_GRANTED。

**审查结论：修订完成，等待 ChatGPT 复审；复审通过后方可执行最终封印与实验启动申请。**
