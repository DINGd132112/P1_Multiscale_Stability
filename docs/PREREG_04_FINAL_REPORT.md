# PREREG-04 最终报告（FINAL REPORT）

**阶段：** P1-NRS-PREREG-04（定向执行定义整改）
**项目：** Paper 1 — Normal Multivariate Relational Stability and Relational Anomaly Evidence
**基线：** `bc6e3c4`（协议 v1.2.0）→ 修订分支 `p1-nrs-prereg-04`
**协议：** **v1.3.0**，hash `62bdf4c288b0e0d22e13c1e88dc93baf44cbd0987c6b283fa09a5e5ff61df01d`
**封印：** `DEFERRED_PENDING_REVIEW`（未最终封印）
**授权：** `NOT_GRANTED`
**日期：** 2026-12-09
**最终状态：** **REVISION_COMPLETE_PENDING_OWNER_DECISION_AND_CHATGPT_REVIEW**

---

## 1. 本轮具体修改了什么？

五项问题全部按 W1–W5 修改，并新增 W0/W6/W7 证据：

| 工作包 | 修改 |
|---|---|
| **W1 / P0-1** | H1 循环移位实现与协议一致：5000 次、seed 2027、`UniformInteger[block_len, n_fit-block_len]`（两端包含）、`n_fit<=2*block_len` 拒绝、运行记录字段；删除旧 500 次默认与 `[1,n-1]` 范围 |
| **W2 / P0-2** | FPR 非劣性改为**单侧配对时间块 Bootstrap 置信上界检验**（alpha=0.05，四种指标，block-max 每次重采样重算，状态优先级 BLOCKED/NOT_IDENTIFIABLE/FAIL/PASS） |
| **W3 / P1-1** | D/E 五 Seed：先逐 seed 计算 AP 差值再平均；Bootstrap 同一索引作用于全部 seed；`n_statistical_units=1` |
| **W4 / P1-2** | 数据集层 Cliff's δ 判 `NOT_ESTIMABLE`；效应报告改为 ΔAP + CI + W/T/L + 方向一致性 |
| **W5 / P0-3** | `EXPERIMENT_DESIGN.md`、`PAPER1_EXPERIMENT_PREREGISTRATION.md` **正文**同步 v1.3 定义（D2 §18、D3 RV-17…23），不再只追加记录 |
| **W6** | 语义一致性矩阵 S01–S17（17/17 PASS），执行数值/行为断言而非关键词 |
| **W7** | 协议升级 v1.3.0，保留 v1.1.0/v1.2.0 历史 hash；G28–G35 验收；治理状态保持 |

## 2. 原来的问题是否全部修复？

| 编号 | 问题 | 状态 | 证据 |
|---|---|---|---|
| P0-1 | H1 实现与 YAML 不一致 | **FIXED** | `test_h1_circular_shift_protocol.py` 11 项；G28 PASS |
| P0-2 | FPR 只有点估计比较 | **FIXED**（统计方法） | 单侧 U95 实现；`test_noninferiority_bootstrap.py` 15 项；G29 PASS |
| P0-3 | 两份文档正文残留旧定义 | **FIXED** | D2 §18、D3 RV-17…23；G32 PASS；S16 |
| P1-1 | D/E Seed 聚合顺序未冻结 | **FIXED** | `aggregate_seed_ap_deltas`；`test_seed_aggregation.py`；G30 PASS |
| P1-2 | Cliff's δ 统计单位不严谨 | **FIXED**（改为 NOT_ESTIMABLE + 替代效应报告） | `test_effect_size_statistics.py`；G31 PASS |

## 3. H1 是否与预注册完全一致？

**是。** YAML、代码、文档一致：10 块 floor 边界；5000 次置换；seed 2027；移位范围
`[block_len, n_fit-block_len]` 两端包含；`n_fit<=2*block_len` 报 `NOT_IDENTIFIABLE`；
运行记录包含请求/有效/失败次数、seed、block_len、shift_min、shift_max。
G28 PASS。

## 4. FPR 非劣性是否已经实现真正的统计检验？

**是（方法层面）。** 使用配对 non-overlapping block bootstrap（5000 目标次数），单侧 95%
置信上界：`U_{0.95}(metric) <= margin` 才判 PASS；四种指标独立配置、全部必要指标须通过；
block-max 每次重采样重算；`margin=null` → `BLOCKED_PENDING_OWNER_DECISION`；不可识别 →
`NOT_IDENTIFIABLE`；点估计低于界值、非显著差异、未配对 Bootstrap 均不得判 PASS。
**但 G18 仍为 `BLOCKED_PENDING_OWNER_DECISION`**：应用非劣界必须由项目负责人冻结，
本轮通过 G29 不代表 G18 通过。

## 5. D/E 五 Seed 的 AP 聚合顺序是否唯一？

**是。** `ΔAP_s = AP(B2) − AP(D_s)`，`ΔAP = mean_s(ΔAP_s)`；禁止先平均分数再算一个 AP；
Bootstrap 时同一组时间块索引作用于标签、B2 分数与全部五个 seed 分数；五个 seed 不增加
独立样本量（`n_statistical_units = 1`）。

## 6. Cliff's δ 是否仍然存在不合理的统计解释？

**不存在，因为已明确停用。** 数据集层只有一个确定性配对差，Cliff's δ 只能取 ±1；bootstrap
重采样与 seed 都不是独立观测，因此判 `NOT_ESTIMABLE`，改用 ΔAP + CI + 跨数据集 W/T/L +
方向一致性。H1 的置换零分布效应量单独标注为描述性。

## 7. 两份核心文档是否完全同步？

**是。** `EXPERIMENT_DESIGN.md` §18、`PAPER1_EXPERIMENT_PREREGISTRATION.md` RV-17…23 均为
v1.3 正文；`PAPER1_RESEARCH_OBJECTIVES.md` §12.7 同步效应量政策；SEED/FPR 审计文档补充 v1.3
更新；语义审计 S01–S17 全部通过。

## 8. 代码、YAML、文档、研究目标是否一致？

**是。** 语义一致性审计 17/17 PASS；协议验证 95/95；完整 pytest 321 passed / 1 skipped。
未发现"只改文档不改代码"或"只改代码不改协议"的情况。

## 9. 所有测试是否通过？

| 项目 | 结果 |
|---|---|
| pytest（完整） | **321 passed / 1 skipped**（0 failed） |
| 新增 H1 协议测试 | 11 passed |
| 新增 FPR Bootstrap 测试 | 15 passed |
| 新增 Seed 聚合测试 | 7 passed |
| 新增效应量测试 | 7 passed |
| 协议验证 | 95/95 |
| 语义一致性 | 17/17 |
| G28–G35 | 9 PASS + 1 BLOCKED（G18）+ 0 FAIL |

## 10. 新协议哈希是什么？

**`p1-nrs-prereg-v1.3.0`**：
`62bdf4c288b0e0d22e13c1e88dc93baf44cbd0987c6b283fa09a5e5ff61df01d`
（v1.1.0 `574df167…`、v1.2.0 `6ac5c0fe…` 均以 `.retired` 保留；
未执行最终封印，`seal_status = DEFERRED_PENDING_REVIEW`。）

## 11. 哪些问题仍然需要项目负责人决定？

| # | 事项 | 状态 | 影响 |
|---|---|---|---|
| 1 | **FPR 非劣界** | `BLOCKED_PENDING_OWNER_DECISION` | H2 总体不可最终判定；阻塞封印 |
| 2 | `final_freeze.json` 处置 | `OPEN_EXTERNAL` | 阻塞正式实验启动 |
| 3 | 测试期长相关（PSM/SWaT/WADI） | 已披露限制 | bootstrap 解释需在论文中说明 |
| 4 | wall-clock/内存容量 | `PENDING_AUTHORISED_EXPERIMENT` | 需授权实验测量 |
| 5 | 完整英文版文档 | 待复审后生成 | 形式交付 |

## 12. 当前是否允许正式实验？

**不允许。**
`governance.experiment_authorisation = NOT_GRANTED`；`seal_status = DEFERRED_PENDING_REVIEW`；
无正式运行记录；未执行 H1–H4、W2 或任何训练；`final_freeze.json` 仍待负责人处置。

## 13. 状态汇总（不得合并为"完成"）

| 状态 | 对象 |
|---|---|
| **PASS** | G28、G29（方法）、G30、G31、G32、G33、G34、G35；协议验证；语义审计；测试 |
| **BLOCKED_PENDING_OWNER_DECISION** | G18 / FPR 非劣界 |
| **NOT_ESTIMABLE** | 数据集层 Cliff's δ |
| **NOT_IDENTIFIABLE** | 低 FPR 工作点（若 α×ESS<10）；`n_fit<=2*block_len` 的 H1 |
| **PENDING_AUTHORISED_EXPERIMENT** | wall-clock/内存容量数值 |
| **OPEN_EXTERNAL** | `final_freeze.json` |
| **NOT_GRANTED** | 正式实验授权 |

## 14. 结论

PREREG-04 的技术整改已完成：H1 实现、FPR 统计检验、Seed 聚合顺序、效应量单位、文档正文
与协议真源全部一致；历史版本与证据受保护；治理状态未改变。**当前版本可提交 ChatGPT 独立
复审**；在负责人冻结 FPR 非劣界并处置 `final_freeze.json` 之前，不得封印、不得启动任何正式实验。

**最终状态：`REVISION_COMPLETE_PENDING_OWNER_DECISION_AND_CHATGPT_REVIEW`。**

---

## 15. Git 交付

| 项目 | 值 |
|---|---|
| 修订分支 | `p1-nrs-prereg-04` |
| 修订提交 | `a545c146d6739a8e8cac811afb45bd687b805432`（代码＋协议＋测试＋文档） |
| 基线 | `bc6e3c4`（PREREG-03） |
| 推送 | `master` 与 `p1-nrs-prereg-04` 同步到 `origin`（本文件补记提交后） |
| 工作区 | 干净 |
| 新协议 hash | `62bdf4c288b0e0d22e13c1e88dc93baf44cbd0987c6b283fa09a5e5ff61df01d` |
| 验证文件 | `results/preregistration/preregistration_verification_v1_3.json`（含 branch / base commit / modified files / gates） |
