# PREREG-06 验收报告（ACCEPTANCE REPORT）

**阶段：** P1-NRS-PREREG-06 · W5
**分支：** `p1-nrs-model-training-06`
**基线：** `0f0497df09f2dee8cc49b4b10533d5b80c03a531`
**协议：** `p1-nrs-prereg-v1.3.0`（仓库 hash `ea2a57f397c72a48b46d0695a7439dd4524d1a175b8aeb5afe3c9628918bf701`）
**日期：** 2026-12-09
**机器证据：** `results/prereg06/acceptance.json`、`results/runs/*/run.json`、
`results/prereg06/recompute_summary.json`、`results/prereg06/summary_tables.md`

---

## 1. 验收结论

**Stage-1 训练闭环完成；正式 Test 与 H2–H4 仍被治理状态阻塞。**

* GPU 训练：3 个数据集 × 19 个组 × 五 Seed 负对照，全部在 RTX 5080 上完成；
* Test 隔离：所有运行 `test_accessed=false`，训练视图不含 Test 数组；
* 治理状态：`experiment_authorisation=NOT_GRANTED`、`seal_status=DEFERRED_PENDING_REVIEW`、
  `G18=BLOCKED_PENDING_OWNER_DECISION`、外部 `final_freeze.json` 保留；
* 发现并修复 3 个实现/数值缺陷；发现 1 个重大科学风险（B2 特异性不足）。

## 2. 验收 gates

| Gate | 内容 | 状态 | 证据 |
|---|---|---|---|
| G60 | GPU 训练运行 | **PASS** | 3 runs，`device=cuda`，RTX 5080 |
| G61 | Stage-1 数据集 SWaT/PSM/MSL | **PASS** | 三数据集各 1 run |
| G62 | A/B/C/D/E + 多尺度覆盖 | **PASS** | 19 组含 D1/D2/D3/D4/D4′/E、32/128/512、H3/H4 |
| G63 | 运行溯源字段完整 | **PASS** | run.json 含 §12 全部字段 |
| G64 | Test 隔离 | **PASS** | 全部 `test_accessed=false`；训练视图无 Test |
| G65 | 正式授权未改变 | **PASS** | NOT_GRANTED / G18 BLOCKED / 未封印 |
| G66 | H1（Fit，5000/5001） | **PASS** | 三数据集 p=2.0e-4，5000/5000 有效，0 失败 |
| G67 | 独立复算（GPU vs CPU ≤1e-4） | **PASS** | 3/3，max diff ≤ 8.1e-7 |
| G68 | 必需文档 | **PASS** | 6 份 PREREG-06 文档 + 外部冻结决定 |
| G69 | 完整测试 | 见 acceptance.json | pytest |
| G70 | Git 分支交付 | 见 acceptance.json | `p1-nrs-model-training-06` |

（最终状态由 `scripts/verify_prereg06.py` 生成；本表在提交前以其 JSON 为准。）

## 3. 训练结果摘要

| 数据集 | runs | 组 | 关键诊断 |
|---|---:|---:|---|
| SWaT | 1 | 19 | B2 KS=0.035；D2/D3/E 与 B2 相关 0.995/0.961/0.738；D4′≈0.005 |
| PSM | 1 | 19 | B2 KS=0.082；D2/D3/E 0.982/0.844/0.246；D4′≈−0.032 |
| MSL | 1 | 19 | B2 KS=0.344；D2/D3/E 0.851/0.521/0.781；D4′≈0.077 |

H1（Fit）：SWaT p=2.0e-4（观测 0.5725 / q95 0.1435）、PSM p=2.0e-4（0.8172 / 0.5857）、
MSL p=2.0e-4（0.4705 / 0.2584）；三数据集均 5000/5000 有效、分母 5001、0 失败，
支持 Stage-1 数据集内的关系稳定性（RQ1）。

## 4. 已修复缺陷

1. A2 误用全变量滞后（与 B1 完全相同）→ 改为严格自身滞后设计；
2. A_cap/B1 Gram 矩阵按目标重复计算 → 共享 Gram + 多右端求解；
3. GPU 评分 float32 精度不足 → 窗口内 float64 标准化，max diff 降至 1.6e-6。

## 5. 阻塞与未完成事项

| 事项 | 状态 | 影响 |
|---|---|---|
| 正式 Test 评价 | `NOT_GRANTED` | 不能计算 AP/AUROC/事件指标；H2–H4 未运行 |
| H2-A/D/E/CAP、H3、H4 | **NOT_RUN** | 依赖 Test 标签与正式授权 |
| FPR 非劣性 | `BLOCKED_PENDING_OWNER_DECISION` | margin=null；不得生成 PASS |
| SMAP/WADI | 本地无数据文件 | stage-2 未运行；不得宣称五数据集泛化 |
| 神经模型（RQ5） | 延期 | 本轮为闭式模型 + GPU 批量评分 |
| B2 特异性风险 | 未解决 | D2/D3/E 与 B2 高相关，需 Test 阶段四族检验 |

## 6. 最终状态

```text
TRAINING_STAGE1_COMPLETE_PENDING_CHATGPT_REVIEW
```

**不是** `EXPERIMENT_AUTHORISED`，**不是** `PROTOCOL_SEALED`；
`G18 = BLOCKED_PENDING_OWNER_DECISION`；`final_freeze.json` 外部状态保持 `OPEN_EXTERNAL`。
