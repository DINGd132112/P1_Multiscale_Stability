# PREREG-03 修改日志（PREREGISTRATION REVISION 03 CHANGELOG）

**阶段：** P1-NRS-PREREG-03
**基线：** `dc58a34`（PREREG-02 HEAD）
**分支：** `p1-nrs-prereg-03`
**协议：** v1.1.0（`574df167…a9fe`）→ **v1.2.0**（新 hash 见 `protocol_validation_v1_2.json`）
**状态：** REVISION_COMPLETE_PENDING_OWNER_DECISION_AND_CHATGPT_REVIEW
**日期：** 2026-12-09

---

## 1. 修订清单

| 编号 | 类型 | 修订 | 修改文件 | 测试/证据 |
|---|---|---|---|---|
| R1 | P0 | H1 块划分：纯 floor 边界公式；删除"余数归最后一块"；103 行示例；NOT_IDENTIFIABLE 规则 | YAML `data.window_definition.rq1_block_partition`；D1 §12.1；D2 §17.1；`src/relationships/stability.py`（`h1_partition`/`h1_identifiability`/`block_slices` h1 模式） | `test_relationships.py::test_h1_partition_*`（100/101/103/107/999/1000）、`test_no_contradictory_remainder_claim_*` |
| R2 | P0 | Seed 与统计单位分离：主单位=数据集；不确定性=时间块 bootstrap；确定性组单 seed；D/E 多 seed 仅稳定性 | YAML `research.seed_and_statistical_unit`；D1 §12.2；D2 §17.2；`docs/SEED_AND_STATISTICAL_UNIT_AUDIT.md` | `validate_protocol` R2 检查；`test_controls_statistics` |
| R3 | P0 | 事件命中窗口 `[event_start, event_start+tol]`；事件后报警不计命中；最大基数+最小总延迟匹配；Recall-only bootstrap | YAML `evaluation.event_evaluation`；D1 §12.3；D2 §17.3；`src/evaluation/event_eval.py` | `test_event_eval.py`（边界、跨事件、最大匹配/贪心对照、brute-force 一致性、字段完整性） |
| R4 | P0 | FPR 非劣性框架与 A–E 联合决策；界值待负责人冻结 | YAML `evaluation.fpr_non_inferiority`；D1 §12.4；D2 §17.4；`src/evaluation/noninferiority.py`；`docs/FPR_NONINFERIORITY_DESIGN.md` | `test_noninferiority_capacity.py` |
| R5 | P0 | A_cap 四维容量匹配；闭式估计器仅自由度/计算/输入匹配；不可匹配时 H2-CAP = NOT_IDENTIFIABLE | YAML `research.groups_capacity`；`src/relationships/capacity.py`；`docs/CAPACITY_MATCHING_AUDIT.md` | `test_noninferiority_capacity.py` |
| N1 | P1 | Bootstrap 类型明确为 paired non-overlapping block bootstrap；目标/有效次数分离 | YAML `research.statistics.bootstrap_*`；D2 §17.6；`src/evaluation/statistics.py`（`bootstrap_contract`、`n_invalid_reps`） | `test_controls_statistics.py::test_bootstrap_*` |
| N2 | P1 | 事件报告：原始/合并/匹配/未匹配计数与明细 | YAML `evaluation.event_evaluation.required_*`；D2 §17.7；`event_metrics` | `test_event_eval.py::test_event_metrics_reports_all_counts` |

## 2. 未改动项（保护）

* 研究问题、三层定义、B1/B2 边界、H2 四条件、H3/H4 分工：**未改变**；
* 数据切分/预处理/历史 Baseline/W1.7/W1.7-R：**未改动**；
* `governance.experiment_authorisation = NOT_GRANTED`：**保持**；
* `final_freeze.json = OPEN_EXTERNAL`：**保持**；
* 协议封印：`DEFERRED_PENDING_REVIEW`（最终封印待 ChatGPT + 负责人）。

## 3. 版本与哈希

| 项目 | 值 |
|---|---|
| v1.1.0 hash（修订前） | `574df16703a043da31801575d6e67bfa73ad41a8a0259577af5378ceeeb7a9fe` |
| v1.2.0 hash（修订后） | 见 `results/preregistration/protocol_validation_v1_2.json` 的 `protocol_hash` |
| 旧 revision hash 文件 | 已保留为 `configs/protocol/paper1_prereg_v1.v1.1.0.revision.sha256.retired` |
| 新 revision hash 文件 | `configs/protocol/paper1_prereg_v1.revision.sha256` |
| 封印 | 暂缓（`DEFERRED_PENDING_REVIEW`） |

## 4. 未解决事项

1. **FPR 非劣界**：`BLOCKED_PENDING_OWNER_DECISION`（需负责人给出应用容忍度并冻结）；
2. `final_freeze.json`：`OPEN_EXTERNAL`（需负责人三选一）；
3. 测试期长相关对 bootstrap 的影响：已披露，作为论文限制；
4. 完整英文版文档：待复审后生成；
5. 关系评分器计算复杂度优化：正式实验前完成。
