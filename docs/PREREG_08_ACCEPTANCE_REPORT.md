# PREREG-08 最终验收报告

**任务：** P1-NRS-PREREG-08（预注册切分纠正、五数据集正式重训练、H1 重算与动态误报预算研究）
**分支：** `p1-nrs-prereg-08`
**日期：** 2026-12-10
**协议：** `p1-nrs-prereg-v1.3.0`，hash `ea2a57f397c72a48b46d0695a7439dd4524d1a175b8aeb5afe3c9628918bf701`（**未修改**）
**切分：** `FB_v1.1_90_10`（Fit 90% / Calibration 10% / 无 Val），负责人批准 `APPROVED_OPTION_A`
**机器可读：** [`results/prereg08/acceptance.json`](../results/prereg08/acceptance.json)
**最终状态：** **`TRAINING_STAGE_COMPLETE_PENDING_CHATGPT_REVIEW`**

---

## 1. 总结

PREREG-08 修复了 PREREG-07 审计发现的 P0 切分不一致：

| 项目 | 修正前 | 修正后 |
|---|---|---|
| 协议声明 | FB v1.1 90/10 | 不变（v1.3.0，hash `ea2a57f3…`） |
| 代码默认切分 | 60/20/20（硬编码默认） | **协议驱动 90/10**（`protocol_split()` + `build_protocol_splits`） |
| 五数据集实际切分 | 60/20/20 | **90/10**（Fit/Calib 行数与目标逐一核对） |
| H1 输入 | 60% Fit | **90% Fit**（426,060 / 119,233 / 52,485 / 121,665 / 706,114） |
| G89 | FAIL | **PASS**（C1–C11 全通过） |

同时完成：五数据集 19 组模型训练（D/E 五真实 Seed）、五数据集 H1（5000/5000，p=2.0e-4）、
独立 GPU/CPU 复算（5/5 PASS，B2 max abs diff 3.15e-6）、B2 风险重审、多尺度 FPR/FAR 探索性研究、
正式 Test 准入就绪材料。

**Test 未访问、H2–H4 未运行、G18 未决策、授权未改变。**

## 2. 验收门 G94–G106

| Gate | 内容 | 状态 |
|---|---|---|
| G94 | 正式切分决策记录（负责人 APPROVED_OPTION_A） | **PASS** |
| G95 | 数据加载与协议一致性（G89 C1–C4） | **PASS** |
| G96 | 五数据集正式训练（90/10、GPU、test_accessed=false） | **PASS** |
| G97 | H1 五数据集重算（5000/5000、seed 2027、分母 5001、90% Fit） | **PASS** |
| G98 | D/E 五 Seed 完整性（42–46） | **PASS** |
| G99 | GPU/CPU 独立复算（5/5） | **PASS** |
| G100 | B2 负对照风险重新审计与披露 | **PASS** |
| G101 | 多尺度时间尺度可识别性（5 数据集，含 SMAP NOT_IDENTIFIABLE） | **PASS** |
| G102 | 动态 FPR/FAR 研究审计（三臂、无 Test） | **PASS** |
| G103 | Test 隔离（10 份记录全部 false） | **PASS** |
| G104 | 协议与 Git 溯源（原始提交未改写、master 未动） | **PASS** |
| G105 | 完整回归测试 | **PASS** |
| G106 | 最终验收报告 | **PASS** |

**G89 = PASS**（独立记录 `results/prereg08/g89_split_consistency.json`，不因 G94–G106 通过而自动改变）。

## 3. 五数据集正式训练（摘要）

| 数据集 | run_id | Fit | Calib | 训练秒 | 设备 |
|---|---|---:|---:|---:|---|
| SWaT | `prereg08_swat_w128__20261210T002614_693281_0000` | 426,060 | 47,340 | 20.3 | cuda |
| PSM | `prereg08_psm_w128__20261210T002635_101825_0001` | 119,233 | 13,248 | 2.4 | cuda |
| MSL | `prereg08_msl_w128__20261210T002637_566877_0002` | 52,485 | 5,832 | 2.7 | cuda |
| SMAP | `prereg08_smap_w128__20261210T002640_345718_0003` | 121,665 | 13,518 | 2.4 | cuda |
| WADI | `prereg08_wadi_w128__20261210T002643_329502_0004` | 706,114 | 78,457 | 85.4 | cuda |

19 组模型（A1/A2/A_cap/B1/B2/C1/C2/D1/D2/D3/D4/D4′/E/B2_w32/128/512/H3/H4），
D/E seeds 42–46 真实运行；无 Val 段，训练阶段诊断在 Calibration 上描述性报告。

## 4. H1（90% Fit）

| 数据集 | n_fit | block_len | observed | null q95 | p | 有效/失败 |
|---|---:|---:|---:|---:|---:|---|
| SWaT | 426,060 | 42,606 | 0.6117 | 0.0711 | 2.0e-4 | 5000/0 |
| PSM | 119,233 | 11,923 | 0.8186 | 0.5280 | 2.0e-4 | 5000/0 |
| MSL | 52,485 | 5,248 | 0.5157 | 0.2672 | 2.0e-4 | 5000/0 |
| SMAP | 121,665 | 12,166 | 0.6515 | 0.2010 | 2.0e-4 | 5000/0 |
| WADI | 706,114 | 70,611 | 0.6649 | 0.1108 | 2.0e-4 | 5000/0 |

结论边界：H1 只支持正常 Fit 关系结构的时间稳定性；**不**支持异常期变化、独立检测价值或 H2。

## 5. 科学风险（未修改方法）

90/10 下 B2 与 D2/D3/E 仍高度相关（SWaT 0.994/0.960/0.718、WADI 0.996/0.995/0.932、
PSM 0.993/0.834/−0.208、MSL 0.947/0.265/0.938；**SMAP −0.807/0.827/−0.949**），
D4′ 近 0。正确参考关系的独立检测价值仍未被证明，必须由 H2 四族正式 Test 裁决；
**不得**修改 B2/负对照/比较族，也不得把诊断写成 H2 证据。

## 6. 动态误报预算研究（W5）

* FPR 与 FAR 明确区分；14 个候选时间尺度；采样间隔来自文档，SMAP 无采样间隔 →
  所有物理尺度 `NOT_IDENTIFIABLE`；
* 可识别尺度：SWaT 4/14（选 15 min）、PSM 8/14（选 60 min）、MSL 7/14（选 60 min）、
  WADI 5/14（选 15 min）；
* 三个校准臂：A 固定阈值（已实现）、B 滚动正常校准（已实现，严格因果、无未来泄漏，含单元测试）、
  C 工况感知（无可靠工况标签 → `NOT_IDENTIFIABLE`，未虚构）；
* 结论：固定 FPR 不足以描述运维误报负担；时间尺度选择必须基于可识别性/尾部/块分辨率，
  **不得**选择 FPR 最低的尺度；W5 不改变 G18、不填写 margin。

## 7. 治理状态（未改变）

| 项 | 值 |
|---|---|
| `experiment_authorisation` | `NOT_GRANTED` |
| `seal_status` | `DEFERRED_PENDING_REVIEW` |
| `G18` / `margin` | `BLOCKED_PENDING_OWNER_DECISION` / `null` |
| 正式 Test 访问 | **0**（全部记录 `test_accessed=false`） |
| H2-A/D/E/CAP、H3、H4 | 未运行 |
| `final_freeze.json` | 未修改 |
| `master` | `314d060`（未合并、未移动） |
| 历史 PREREG-06/07 结果与缓存 | 完整保留（append-only） |

## 8. 仍然阻塞的事项

1. **G18 FPR margin 未冻结**（需负责人决策；W5 只提供材料）；
2. **ChatGPT 复审未完成**（协议仍 `REVISION_PENDING_CHATGPT_REVIEW`）；
3. 因此正式 Test 授权申请尚不能提交，`experiment_authorisation` 不能由执行方改变。

## 9. 交付物

* 文档：`PREREG_08_BASELINE_SNAPSHOT.md`、`PREREG_08_SPLIT_DECISION_RECONCILIATION.md`、
  `PREREG_08_SPLIT_IMPLEMENTATION.md`、`PREREG_08_TRAINING_REPORT.md`、`PREREG_08_H1_REPORT.md`、
  `PREREG_08_B2_SCIENTIFIC_RISK.md`、`PREREG_08_MULTISCALE_FPR_DESIGN.md`、
  `PREREG_08_ADAPTIVE_CALIBRATION_AUDIT.md`、`PREREG_08_FPR_DECISION_MATERIAL.md`、
  `PREREG_08_TEST_READINESS.md`、本报告；
* 机器可读：`results/prereg08/{baseline_snapshot,split_audit,split_decision,cache_build,
  training_summary,h1_summary,b2_diagnostic_summary,multiscale_fpr_summary,
  timescale_identifiability,recompute_summary,protocol_provenance,g89_split_consistency,
  acceptance}.json`、`multiscale_fpr_summary.csv`；
* 代码：协议驱动切分（`src/protocol.py`、`src/data/splits.py`、`src/data/dataset.py`）、
  G89 正式门（`src/audit/split_consistency.py`、`scripts/verify_prereg08_g89.py`）、
  H1 置换表与线程池（`src/relationships/stability.py`、`src/training/h1_parallel.py`）、
  多尺度 FPR 工具（`src/evaluation/multiscale_fpr.py`）、验收脚本（`scripts/verify_prereg08.py`）；
* 测试：`tests/test_prereg08_{split,training,h1,seed,fpr,online_calibration,governance}.py`
  （`pytest tests`：**437 passed / 1 skipped**）。
