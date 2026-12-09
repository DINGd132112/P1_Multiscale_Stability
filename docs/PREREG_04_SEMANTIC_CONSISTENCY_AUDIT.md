# PREREG-04 语义一致性审计（SEMANTIC CONSISTENCY AUDIT）

**阶段：** P1-NRS-PREREG-04（W6）
**协议：** `p1-nrs-prereg-v1.3.0` · hash `ce2e8697…` → 最终 `62bdf4c2…`（见验证 JSON）
**方法：** 17 项跨层检查（研究定义 / YAML / Python 行为 / 文档 / 测试），执行数值与行为断言，
不是关键词搜索；证据 `results/preregistration/preregistration_semantic_audit_v1_3.json`
**结果：** **17 / 17 PASS**
**日期：** 2026-12-09

---

## 1. 审计矩阵

| 编号 | 审计项目 | 研究定义 | YAML | Python | 文档 | 测试 |
|---|---|---|---|---|---|---|
| S01 | H1 分块 | 一致 | 一致 | 一致（103→[10,10,10,11,10,10,11,10,10,11]） | 一致 | PASS |
| S02 | H1 移位范围（两端包含） | 一致 | 一致 | 一致（`h1_shift_range(1000,100)=(100,900)`） | 一致 | PASS |
| S03 | H1 置换次数/种子（5000/2027） | 一致 | 一致 | 一致（常量与签名默认值） | 一致 | PASS |
| S04 | Seed 统计单位 | 一致 | 一致（dataset） | 一致（非独立样本） | 一致 | PASS |
| S05 | D/E AP 聚合顺序 | 一致 | 一致（per_seed_delta_then_mean） | 一致（`aggregate_seed_ap_deltas`） | 一致 | PASS |
| S06 | Bootstrap 配对 | 一致 | 一致 | 一致（`bootstrap_contract`） | 一致 | PASS |
| S07 | FPR 非劣性（单侧上界） | 一致 | 一致（alpha=0.05, margin=null） | 一致（`paired_block_bootstrap_fpr`） | 一致 | PASS |
| S08 | A_cap 四维容量 | 一致 | 一致 | 一致（`capacity_profile`） | 一致 | PASS |
| S09 | 事件匹配 | 一致 | 一致（命中窗口） | 一致（最大基数+最小延迟） | 一致 | PASS |
| S10 | Cliff's δ | 一致 | 一致（NOT_ESTIMABLE） | 一致（`paired_effect_summary`） | 一致 | PASS |
| S11 | H2 四项比较 | 一致 | 一致（四族，left=B2） | 一致 | 一致 | PASS |
| S12 | H3/H4 分工 | 一致 | 一致（RQ3=[H3], RQ4=[H4]） | 一致 | 一致 | PASS |
| S13 | 版本与哈希 | 一致 | 一致（v1.3.0） | 一致（hash 可复算） | 一致 | PASS |
| S14 | 实验授权保护 | 一致 | 一致（NOT_GRANTED） | 一致（守卫拒绝、0 运行） | 一致 | PASS |
| S15 | 无遗留 H1 默认值 | — | 一致 | 一致（无 500 / `[1,n-1]`） | — | PASS |
| S16 | D2/D3 正文无冲突旧定义 | — | — | — | 一致 | PASS |
| S17 | 跨数据集 W/T/L 与方向一致性 | 一致 | 一致 | 一致 | 一致 | PASS |

## 2. 关键行为断言（摘录）

* `h1_partition(103,10)["lengths"] == [10,10,10,11,10,10,11,10,10,11]`；
* `h1_shift_range(1000,100) == (100, 900)`；`n_fit<=2*block_len` 抛 `NOT_IDENTIFIABLE`；
* `inspect.signature(circular_shift_null).parameters["n_permutations"].default == 5000`，
  `seed` 默认 2027；源码中不存在 `n_reps: int = 500` 或 `rng.integers(1, n)`；
* `aggregate_seed_ap_deltas(0.7,[0.6,0.5])["aggregation_order"] == "per_seed_delta_then_mean"`，
  `n_statistical_units == 1`；
* `paired_effect_summary({"x":0.1})["cliffs_delta_status"] == "NOT_ESTIMABLE"`；
* `paired_block_bootstrap_fpr` 为唯一 FPR 检验入口，`margin=None` → `BLOCKED_PENDING_OWNER_DECISION`；
* `match_events` 命中窗口与最大基数匹配一致；`bootstrap_contract` 类型一致。

## 3. 发现的额外不一致（已修复）

| # | 问题 | 修复 |
|---|---|---|
| 1 | YAML `candidate_schemes` 用长名（absolute_delta…），代码用短名（abs…） | 增加 `metric_keys` 映射；验证脚本比较映射键 |
| 2 | 文档正文旧句 "Cliffs delta over seed-level paired differences" / "delta <= margin" | 正文改为 v1.3 定义（D1 §12.7、D2 §18、D3 RV-20） |
| 3 | v1.2.0 revision hash 被 v1.3.0 覆盖风险 | 保留为 `.v1.2.0.revision.sha256.retired`；v1.1.0 亦保留 |

## 4. 审计结论

* 研究定义、YAML、Python 行为、文档与测试在 17 个核心项上一致；
* 未发现"仅改文档不改代码"或"仅改代码不改协议"的情况；
* 未发现通过放宽测试获得 PASS 的行为（测试断言均为行为性断言）；
* 协议哈希可复算，历史版本保留；
* G18（FPR 非劣界）仍为 `BLOCKED_PENDING_OWNER_DECISION`，不因本次一致性通过而改变。

**W6 结论：PASS（工具性一致性）；协议仍等待 ChatGPT 复审与负责人决定。**
