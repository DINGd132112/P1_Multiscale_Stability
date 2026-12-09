# PREREG-08 正式 Test 准入就绪报告（W6.3）

**任务：** P1-NRS-PREREG-08 · W6
**性质：** 准入就绪评估；**不是授权**；不修改 `experiment_authorisation`
**日期：** 2026-12-10
**当前治理：** `experiment_authorisation = NOT_GRANTED`、`seal_status = DEFERRED_PENDING_REVIEW`、
`G18 = BLOCKED_PENDING_OWNER_DECISION`、`margin = null`、**Test 未访问、H2–H4 未运行**

---

## 1. 准入条件逐项核对（任务书 W6.3 九项）

| # | 条件 | 状态 | 证据 |
|---|---|---|---|
| 1 | G89 PASS | **满足** | `results/prereg08/g89_split_consistency.json`（C1–C11 全 PASS，owner=APPROVED_OPTION_A） |
| 2 | 五数据集正式 90/10 训练完成 | **满足** | `results/prereg08/training_summary.json`（5/5，`split_id=FB_v1.1_90_10`，fit/calib 行数逐一核对） |
| 3 | 五数据集 H1 完成 | **满足** | `results/prereg08/h1_summary.json`（5/5，p=2.0e-4，5000/5000，分母 5001） |
| 4 | 所有训练结果独立复算通过 | **满足** | `results/prereg08/recompute_summary.json`（5/5，GPU/CPU B2 max abs diff 3.15e-6 < 1e-4；融合复算 max diff 0） |
| 5 | Test 隔离检查通过 | **满足** | 5 训练 + 5 H1 记录全部 `test_accessed=false`；G103 PASS；未读取任何 Test 数组/标签 |
| 6 | 版本与协议 hash 一致 | **满足** | 协议 v1.3.0 `ea2a57f3…` 未修改；所有运行 `protocol_hash` 一致 |
| 7 | B2 科学风险完整披露 | **满足** | `docs/PREREG_08_B2_SCIENTIFIC_RISK.md`（五种数据集相关表、失败标准、未修改方法） |
| 8 | **G18 已由负责人决策** | **未满足** | `margin = null`、`G18 = BLOCKED_PENDING_OWNER_DECISION`；W5 只提供材料，未填写 |
| 9 | **正式协议完成所需审核** | **未满足** | ChatGPT 对本轮证据的复审尚未完成；协议仍 `REVISION_PENDING_CHATGPT_REVIEW` |

**结论：9 项中 7 项满足、2 项未满足 → 目前不能提交正式 Test 授权申请。**

## 2. 即使 9 项全部满足也不能由执行方授权

* `experiment_authorisation` 只能由负责人在独立授权文件中改为 `GRANTED`；
* 正式授权文件必须记录：授权人、授权时间、协议版本、协议 hash、允许数据集、
  允许比较族、允许统计检验、不得修改的内容；
* 无正式授权文件，不得运行 H2-A/H2-D/H2-E/H2-CAP、H3、H4，不得计算 Test 指标。

## 3. 剩余负责人动作

1. **确认并冻结 FPR 非劣界四项 margin**（G18），材料见
   [`docs/PREREG_08_FPR_DECISION_MATERIAL.md`](PREREG_08_FPR_DECISION_MATERIAL.md)；
2. **ChatGPT 复审** PREREG-08 证据（切分修正、五数据集训练、H1、复算、B2 风险、W5 研究）；
3. 完成上述两项后，由负责人签发独立的 **Test 授权文件**（不是本报告）。

## 4. 就绪但不构成授权的材料清单

* 切分决策与实现：`PREREG_08_SPLIT_DECISION_RECONCILIATION.md`、
  `PREREG_08_SPLIT_IMPLEMENTATION.md`；
* 训练与 H1：`PREREG_08_TRAINING_REPORT.md`、`PREREG_08_H1_REPORT.md`；
* 风险披露：`PREREG_08_B2_SCIENTIFIC_RISK.md`；
* 多尺度误报研究：`PREREG_08_MULTISCALE_FPR_DESIGN.md`、
  `PREREG_08_ADAPTIVE_CALIBRATION_AUDIT.md`；
* 机器可读：`results/prereg08/*.json`。

## 5. 明确禁止

* 不得把本报告读作 Test 授权；
* 不得用训练阶段诊断（B2 相关、H1）代替 H2 正式检验；
* 不得以“Gate 全部通过”为由自行修改治理字段或启动 Test。
