# PREREG-07 验收报告（ACCEPTANCE REPORT）

**阶段：** P1-NRS-PREREG-07 · W5
**分支：** `p1-nrs-prereg-07`
**协议：** `p1-nrs-prereg-v1.3.0`，hash `ea2a57f397c72a48b46d0695a7439dd4524d1a175b8aeb5afe3c9628918bf701`
**日期：** 2026-12-09
**机器证据：** `results/prereg07/acceptance.json`、`results/prereg07/*.json`、`results/runs/*/run.json`
**最终状态：** `TRAINING_STAGE_COMPLETE_PENDING_TEST_AUTHORIZATION`

---

## 1. 交付摘要

| 项目 | 结果 |
|---|---|
| 数据集 | **5/5**：SWaT、PSM、MSL、SMAP、WADI 全部完成训练阶段运行 |
| 训练环境 | RTX 5080（CUDA 12.8，PyTorch 2.7 cu128）；全部 run `device=cuda` |
| 模型组 | A1、A2、A_cap、B1、B2、C1、C2 + D1、D2、D3、D4、D4′、E（19 组） |
| 多尺度 | B2 @ 32/128/512；H3/H4 校准集冻结秩融合 |
| D/E Seed | 42–46 五个真实 Seed，未复制 |
| H1 | **5/5**：5000/5000 有效、0 失败、分母 5001、p 均为 2.0e-4 |
| 独立复算 | **5/5 PASS**（GPU vs CPU B2 max abs diff ≤ 8.1e-7） |
| Test 访问 | **0**（所有训练与 H1 记录 `test_accessed=false`） |
| 协议溯源 | 六个历史版本 hash 全部“声明=独立复算”；五个运行全部匹配当前 hash |
| final_freeze | 指纹 `f90fff26…`；负责人“保留”决定已记录，P1 未修改 |
| 测试 | 详见 G86 |
| Git | 专用分支已提交并推送 |

## 2. 五数据集 H1（Fit）

| 数据集 | status | p | 观测 S_H1 | 零 q95 | block_len | 秒 |
|---|---|---|---:|---:|---:|---:|
| SWaT | OK | 2.0e-4 | 0.5725 | 0.1435 | 28404 | 747.8 |
| PSM | OK | 2.0e-4 | 0.8172 | 0.5857 | 7949 | 114.7 |
| MSL | OK | 2.0e-4 | 0.4705 | 0.2584 | 3499 | 157.9 |
| SMAP | OK | 2.0e-4 | 0.6333 | 0.2237 | 8111 | 119.9 |
| WADI | OK | 2.0e-4 | 0.5468 | 0.0560 | 47074 | 918.7 |

WADI 的 H1 采用线程池并行执行冻结统计量；shift 表与串行 RNG 序列逐项核对，
记录于 h1.json 的 `execution.mode=thread_pool`、`shift_table_matches_serial=true`。
不改变检验定义（10 块、5000 次、seed 2027、分母 5001）。

## 3. 验收 gates G71–G88

| Gate | 内容 | 状态 | 证据 |
|---|---|---|---|
| G71 | PREREG-06 历史结果保护 | **PASS** | 三个原始 run 的 run.json/diagnostics 与提交 `5aa4624` 逐字节一致 |
| G72 | SMAP 数据核验 | **PASS** | 身份/指纹/标签对齐/canonical 哈希一致 |
| G73 | WADI 数据核验 | **PASS** | 身份/指纹/标签逐元素 0 差异/canonical 哈希一致 |
| G74 | 五数据集 GPU 训练 | **PASS** | 5 runs，RTX 5080，CUDA |
| G75 | 模型覆盖一致 | **PASS** | 19 组全覆盖 |
| G76 | D/E 五 Seed | **PASS** | `control_seeds=[42..46]` 五数据集 |
| G77 | 多尺度 | **PASS** | B2 32/128/512 + H3/H4 |
| G78 | H1 五数据集 | **PASS** | 5/5 OK，5000/5000，分母 5001 |
| G79 | 独立复算 | **PASS** | 5/5，max diff ≤ 8.1e-7 |
| G80 | 五数据集汇总 | **PASS** | `five_dataset_comparison.csv`、`training_summary.json` |
| G81 | B2 风险披露 | **PASS** | `PREREG_07_B2_SCIENTIFIC_RISK.md`，未改方法 |
| G82 | 协议溯源 | **PASS** | 历史 hash 全部一致；运行匹配当前 hash |
| G83 | final_freeze | **PASS** | SHA-256 已归档，决定已记录 |
| G84 | Test 隔离 | **PASS** | 全部 `test_accessed=false` |
| G85 | 治理保护 | **PASS** | NOT_GRANTED / 未封印 / G18 BLOCKED |
| G86 | 自动化测试 | 见 acceptance.json | pytest |
| G87 | Git 同步 | 见 acceptance.json | 分支推送、工作区干净 |
| G88 | 验收报告 | **PASS** | 本文件 |

（最终以 `results/prereg07/acceptance.json` 为准。）

## 4. 关键科学发现（如实披露）

* B2 与 D2（错误参考图）的秩相关：SWaT 0.995、PSM 0.982、WADI 0.996、MSL 0.851、
  **SMAP −0.644**；
* B2 与 D3（时间错位）：0.961 / 0.844 / 0.521 / 0.648 / 0.995；
* B2 与 E（随机图）：0.738 / 0.246 / 0.781 / −0.641 / 0.945；
* B2 与 D4′（固定边际破坏）：五个数据集均接近 0（0.005、−0.032、0.077、−0.048、−0.056）；
* 结论：B2 对跨变量时间对齐敏感，但“敏感 ≠ 特异”；在三个数据集上错误参考/随机图仍高度
  复现 B2 评分。**正式 H2-D/H2-E 可能失败；不得修改负对照、比较族或评分来规避。**

## 5. 未完成 / BLOCKED

| 事项 | 状态 | 原因 |
|---|---|---|
| 正式 Test 评价（AP/AUROC/事件） | **NOT_RUN** | Test 未授权 |
| H2-A/D/E/CAP、H3、H4 | **NOT_RUN** | 需要 Test 标签与正式授权 |
| FPR 非劣界 | **BLOCKED_PENDING_OWNER_DECISION** | margin=null（G18） |
| 协议封印 | `DEFERRED_PENDING_REVIEW` | 未执行 |
| 事件评价在 Test 上的实际运行 | 未运行 | Test 未授权；接口已就绪 |

## 6. 交付物

文档：`PREREG_07_BASELINE_AUDIT.md`、`PREREG_07_DATA_RECOVERY.md`、
`PREREG_07_TRAINING_REPORT.md`、`PREREG_07_B2_SCIENTIFIC_RISK.md`、
`PREREG_07_PROTOCOL_PROVENANCE.md`、`PREREG_07_FINAL_FREEZE_RECORD.md`、
`PREREG_07_FPR_DECISION_MATERIAL.md`、`PREREG_07_TEST_AUTHORIZATION_REQUEST.md`、
本验收报告。

结果：`results/prereg07/data_recovery.json`、`data_fingerprints.json`、
`training_summary.json`、`five_dataset_comparison.csv`、`b2_diagnostic_summary.json`、
`protocol_provenance.json`、`final_freeze_fingerprint.json`、`acceptance.json`、
`prereg06_reaudit.json`、`recompute_summary.json`。

代码：SMAP/WADI 数据规格与 raw_io 适配、分块 B1 Gram、并行 H1、数据恢复/审计/汇总/验收脚本、
新增 2 个测试文件。

## 7. 最终状态

```text
TRAINING_STAGE_COMPLETE_PENDING_TEST_AUTHORIZATION
```

**不是** `EXPERIMENT_AUTHORISED`，**不是** `PROTOCOL_SEALED`；
`G18 = BLOCKED_PENDING_OWNER_DECISION`；`final_freeze.json` 保留原状。
请负责人先冻结 FPR 非劣界并处理正式授权，再提交 ChatGPT 复审。
