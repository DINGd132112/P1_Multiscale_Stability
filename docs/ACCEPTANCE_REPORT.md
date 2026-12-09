# Paper 1 预注册验收报告（ACCEPTANCE REPORT）— 修订版 v1.1

**文档编号：** D5 · `docs/ACCEPTANCE_REPORT.md`
**阶段：** P1-NRS-PREREG-02（定向修订与独立验收）
**修订基线：** `fdc78c67a5d6a844b933fce5c9d29561650f1431`
**协议版本：** `p1-nrs-prereg-v1.1.0`
**协议 revision hash：** `574df16703a043da31801575d6e67bfa73ad41a8a0259577af5378ceeeb7a9fe`
**封印状态：** `DEFERRED_PENDING_REVIEW`（最终封印待 ChatGPT 复审通过后执行）
**日期：** 2026-12-09
**最终状态：** **REVISION_COMPLETE_PENDING_CHATGPT_REVIEW**

> 该状态表示：P0 科学设计问题已解决、五份文件与协议真源一致、代码与测试可执行、原始证据受保护；
> **尚未获得正式实验授权**（`governance.experiment_authorisation = NOT_GRANTED`）。
> 本阶段未训练任何模型、未启动 H1–H4、未重跑 Baseline、未生成正式实验结果。

---

## 1. 总体结果

| 项目 | 结果 |
|---|---|
| 最终状态 | **REVISION_COMPLETE_PENDING_CHATGPT_REVIEW** |
| 协议版本 | `p1-nrs-prereg-v1.1.0`（取代 `v1.0.0`） |
| revision hash | `574df167…a9fe`（记录于 `configs/protocol/paper1_prereg_v1.revision.sha256`） |
| 封印 | **暂缓**（`DEFERRED_PENDING_REVIEW`） |
| 验收门 | **G0–G14：15/15 PASS** |
| 交付物 | D1–D10：**0 缺失** |
| 单元测试 | **251 passed, 1 skipped** |
| 协议验证 | **51/51** |
| 交叉一致性审计 | **29/29** |
| 正式运行记录 | **0** |
| 是否训练模型 | **否** |
| 是否生成正式实验结果 | **否** |
| Git | **2a21241**（origin/master 已同步）；工作区干净 |

---

## 2. 验收门结果（G0–G14）

| 门 | 名称 | 结果 | 关键证据 |
|---|---|---|---|
| **G0** | 原始证据保护 | **PASS** | 4 个 W1.7 原始 blob 与基线一致；`revision_baseline.json` 记录基线提交 `fdc78c6`；基线时无正式运行记录 |
| **G1** | 三层科学定义正确 | **PASS** | D1 数学式 + 三层术语；YAML 三层定义齐全；"条件响应 ≠ 关系异常"显式表述 |
| **G2** | B1/B2 严格区分 | **PASS** | YAML：B1=conditional、B2=relational；B2 对照 A2/A_cap/D/E；文档三处禁止以 B1 增益支持 H2 |
| **G3** | B2 边际污染诊断完整 | **PASS** | 五项诊断（标准化/稳健估计器/控制边际/固定边际破坏/条件关系）冻结；`WinsorizedPearson` 实现 |
| **G4** | H1–H4 可执行且可证伪 | **PASS** | 支持/不支持/无法判定规则；H1 块划分（整数边界+余数规则）、循环移位（5000/seed 2027）、唯一主指标 |
| **G5** | H2 统计检验完整 | **PASS** | 四个比较族；配对 bootstrap 5000；Holm；未调整 CI 标注；Cliff's δ；W/T/L；块长 10/10/10/32/28 |
| **G6** | H3/H4 无研究问题重叠 | **PASS** | RQ3 只做长短互补；RQ4 只做中间跨度额外价值；禁止 CI 重叠判定 |
| **G7** | 事件评价接口完成 | **PASS** | `event_eval.py` + `test_event_eval.py` + YAML 配置；point_adjust=false；去重/合并/延迟/最少事件规则 |
| **G8** | Baseline 及分位数口径明确 | **PASS** | 分位数审计 linear 430/430、higher 20/430；A2 为唯一主要单变量对照；430 = 55×1 + 75×5 更正 |
| **G9** | 协议与代码一致 | **PASS** | 协议 51/51；一致性审计 29/29；RQ2 窗口 128 在 YAML 与代码默认值一致 |
| **G10** | 溯源字段完整 | **PASS** | protocol_version/hash、git_commit、data_fingerprint、config_hash、seed + 行数/设备/运行时字段；缺字段拒绝 |
| **G11** | 全部自动化测试通过 | **PASS** | 251 passed / 1 skipped |
| **G12** | W1.7/W1.7-R 保护 | **PASS** | W1.7 blob 不变；`reports/w1_7_review/` 未出现在修改列表 |
| **G13** | 无未经授权实验 | **PASS** | 无 `results/runs/`；守卫抛 `ExperimentNotAuthorised`；授权 NOT_GRANTED |
| **G14** | Git 工作区范围 | **PASS** | 仅允许路径被修改；revision hash 已记录且协议可验证 |

完整证据：`results/preregistration/preregistration_verification_v1_1.json`。

---

## 3. 交付物

| 编号 | 交付物 | 路径 | 状态 |
|---|---|---|---|
| D1 | 研究目标（修订） | `docs/PAPER1_RESEARCH_OBJECTIVES.md` | 完成 |
| D2 | 实验设计（修订） | `docs/EXPERIMENT_DESIGN.md` | 完成 |
| D3 | 预注册（修订） | `docs/PAPER1_EXPERIMENT_PREREGISTRATION.md` | 完成 |
| D4 | 协议真源（修订） | `configs/protocol/paper1_prereg_v1.yaml` + `.revision.sha256` | 完成 |
| D5 | 验收报告 | 本文件 | 完成 |
| D6 | 独立审查报告 | `docs/PREREGISTRATION_REVISION_AUDIT.md` | 完成 |
| D7 | 修订前保护基线 | `results/preregistration/revision_baseline.json` | 完成 |
| D8 | 自动测试与一致性审计结果 | `results/preregistration/preregistration_revision_audit.json`、`preregistration_verification_v1_1.json` | 完成 |
| D9 | 协议验证结果 | `results/preregistration/protocol_validation_v1_1.json` | 完成 |
| D10 | Git 提交 | **2a21241**（origin/master 同步） | 完成 |

---

## 4. R1 结果（三层定义与 B1/B2 评分逻辑）

1. **三层定义数学化并冻结**：marginal（自身历史）、conditional-response（其他变量 + 联合历史）、
   relational（$d(\hat G_t, G_{ref})$）。判别示例表给出"平移型 vs 斜率型"异常的三层响应。
2. **B1/B2 边界**：B1 层级固定为 `conditional`，禁止称为关系异常，其增益禁止作为 H2 证据；
   B2 为唯一 relational 评分器，不读取 A1/A2/B1 分数或残差。
3. **组体系**：A1 / A2（唯一主要单变量对照）/ A_cap（容量匹配）/ B1 / B2 / C1 / C2 / D / E。
4. **RQ2 核心比较**：B2 vs A2，且必须同时报告 B2 vs A_cap、B2 vs D、B2 vs E；四项不得互相替代。
5. **B2 边际污染诊断**：标准化前后、稳健估计器（R-S/R-WINS）、控制边际评分、固定边际破坏关系、
   条件关系分析；五项均写入 YAML 与 D2。
6. **负对照**：D1 块内列置换、D2 错误边参考、D3 时间错位、D4 边权重排、D4' 固定边际循环移位、
   E 随机关系图（边数/容量匹配），每项记录"保留/破坏"元数据。

---

## 5. R2 结果（H1–H4 假设与统计）

| 假设 | 主比较 | 支持门槛 |
|---|---|---|
| H1 | 块间 $S_{H1}$ vs 循环移位零分布 | ≥3/5：置换 p<0.05、q95<观测、Cliff's δ≥0.33 |
| H2-A | B2 vs A2 | ≥3/5：Holm p<0.05 且未调整 CI 下界>0 |
| H2-D | B2 vs D | 同上 |
| H2-E | B2 vs E | 同上 |
| H2-CAP | B2 vs A_cap | 同上 |
| H2 总体 | 四项全过 + 无隐藏 FPR + 无泄漏 + 可识别 + seed 可重复 | 全部满足 |
| H3 | $AP(32\cup512)-\max(AP(32),AP(512))$ | ≥3/5 CI 下界>0 |
| H4 | $AP(32\cup128\cup512)-AP(32\cup512)$ | ≥3/5 CI 下界>0 |

统计：配对时间块 bootstrap 5000；块长按数据集冻结（10/10/10/32/28）；Holm 族内校正；未调整 CI
明确标注；Cliff's δ + win/tie/loss。门禁：H1 失败 → 停止关系建模；H2 失败 → 保留单变量，
H3/H4 降级，不进入 RQ5。

---

## 6. R3 结果（事件、Baseline、协议一致性）

1. **事件级评价接口**：`src/evaluation/event_eval.py` 实现事件提取、报警合并（gap≤5）、一对一匹配
   （重叠或 ≤100 steps 延迟）、延迟、recall/precision、事件级 bootstrap；`point_adjust=false`；
   事件数<5 仅描述性。测试覆盖单事件单/多报警、跨事件、前/后报警、无报警、边界、间隔恰等阈值、
   空集合等。
2. **Baseline 主比较对象冻结**：A2 唯一主要单变量对照；A_cap 容量匹配；26 种历史 Baseline 仅作背景，
   不重跑、不用于选择 A 组。
3. **历史运行构成更正**：430 = 55 个确定性组合×1 seed + 75 个神经/深度组合×5 seed（130 组合），
   **不是** 26×5×5=650。
4. **分位数审计**：430/430 存储阈值与 `method="linear"` 精确一致（higher 仅 20/430）；
   Paper 1 只用 linear，旧 P1 `higher` 模块不混用。
5. **B2 窗口**：RQ2 固定 128 steps，不依据结果改窗口；RQ3/RQ4 使用 32/128/512 网格，128 为中间跨度。
6. **H1 时间块与置换**：10 个连续非重叠块、整数边界覆盖全部 Fit 行、余数归末块、平均块长范围
   [500, 80000]；独立循环移位 [block_len, n_fit−block_len]、5000 次、种子 2027、wrap-around。
7. **Bootstrap 依赖结构**：校准分数 ACF 中位去相关长度 msl/smap/psm 1、swat 32、wadi 28；
   测试期 ACF 显著更长（psm 中位 1010、swat/wadi 达 5000 上限）→ 已作为限制披露。
8. **低 FPR 可识别性**：`α×ESS ≥ 10` 为报告门槛而非达标保证；不可识别时报告 NOT_IDENTIFIABLE，
   不宣称该工作点，不得用 AP 掩盖实际 FPR。

---

## 7. 验证数字

| 项目 | 数值 | 来源 |
|---|---|---|
| 协议校验 | 51/51 | `protocol_validation_v1_1.json` |
| 一致性审计 | 29/29 | `preregistration_revision_audit.json` |
| 验收门 | 15/15 | `preregistration_verification_v1_1.json` |
| 单元测试 | 251 passed / 1 skipped | pytest |
| 分位数审计 | linear 430/430 | `revision_baseline.json` |
| 历史构成 | 55×1 + 75×5 = 430 | 同上 |
| 正式运行 | 0 | 同上 + G13 |

---

## 8. 保护声明

1. **W1.7 原始证据**：4 个文件 blob 与基线一致（`docs/W1_7_ERRATA.md` §0 记录值）。
2. **W1.7-R 原始审查**：`reports/w1_7_review/` 未修改（G12 检查）。
3. **历史 Baseline 与数据**：未重跑、未修改、未重新切分；只读取已存评分与 canonical 数组。
4. **`final_freeze.json`**：保持 `OPEN_EXTERNAL`，未恢复、未提交、未接受其未提交修改。
5. **未训练模型**：`results/runs/` 不存在；守卫拒绝正式实验调用。

---

## 9. 未解决事项

| # | 事项 | 状态 | 影响 |
|---|---|---|---|
| U1 | 协议最终封印 | `DEFERRED_PENDING_REVIEW` | ChatGPT 复审通过后执行 `validate_protocol.py --seal` |
| U2 | `final_freeze.json` 处置 | `OPEN_EXTERNAL` | 需原项目负责人三选一；不阻塞本轮 |
| U3 | 测试期分数长相关（PSM/SWaT/WADI） | 已披露 | 块 bootstrap 可能低估；写入论文 Limitations |
| U4 | 完整英文版文档 | 待办（本轮中文主稿 + 英文摘要） | 评审通过后生成 |
| U5 | 关系评分器 O(T·W) 复杂度 | 已知工程待办 | 正式实验前向量化；不影响协议 |
| U6 | RQ5（概率评分） | 未授权/未预注册 | 另行提交方案 |

**是否存在影响封印的问题？** 三层定义、H2 统计、事件评价与协议真源均无未解决问题；
U1/U2 属流程状态，U3 属已披露统计限制。因此本轮**不判定 NOT_READY_FOR_SEAL**，
但封印必须等待 ChatGPT 复审。

---

## 10. 授权状态与下一步

* **`governance.experiment_authorisation = NOT_GRANTED`**（未改变，代码层强制）。
* 允许：预注册文档、代码框架、单元测试、只读审计。
* 禁止：正式模型训练、H1–H4 实验、W2、新增正式结果生成。
* 下一步：
  1. 将本修订（D1–D10）提交 ChatGPT 复审；
  2. 复审通过后：执行最终封印 → 重新验证 → 提交正式实验启动申请；
  3. 项目负责人处理 `final_freeze.json`。

---

## 11. 复核命令

```powershell
$env:PYTHONUTF8=1
cd D:\第三篇论文\P1_Multiscale_Stability

python scripts\build_revision_baseline.py          # 修订基线（历史分位数/构成/ACF）
python scripts\validate_protocol.py                # 协议校验（revision hash）
python scripts\audit_preregistration_consistency.py# 五文件一致性审计
python -m pytest tests -o addopts=""               # 251 passed / 1 skipped
python scripts\verify_preregistration.py           # G0–G14 验收
```
