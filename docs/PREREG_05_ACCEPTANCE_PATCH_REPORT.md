# PREREG-05 Acceptance Patch 报告

**阶段：** P1-NRS-PREREG-05（Acceptance Patch，非新科学协议版本）
**修订基线：** `314d060`（PREREG-04 / protocol v1.3.0）
**协议版本：** `p1-nrs-prereg-v1.3.0`（Acceptance Patch；未升级到 v1.4.0）
**旧 revision hash：** `62bdf4c288b0e0d22e13c1e88dc93baf44cbd0987c6b283fa09a5e5ff61df01d`
**新 revision hash：** `1a877df9993a67f73f0478ace93876c58a4a53f4be098f492f355ba65e4e55e6`
**封印：** `DEFERRED_PENDING_REVIEW`（未执行 `--seal`）
**授权：** `NOT_GRANTED`
**G18：** `BLOCKED_PENDING_OWNER_DECISION`
**最终状态：** **`REVISION_COMPLETE_PENDING_OWNER_DECISION_AND_CHATGPT_REVIEW`**

---

## 1. 修改前发现的问题

| # | 问题 | 严重性 | 发现方式 |
|---|---|---|---|
| 1 | H1 p 值分母使用 `1 + vals.size`（有效次数），部分置换失败时与固定 5000/2027 定义不一致 | P0 | 独立复审 + 代码检查 |
| 2 | `evaluate_non_inferiority` 允许空 margin；Python `all([])==True` 可产生错误 PASS | P0 | 独立复审 + 代码检查 |
| 3 | FPR 指标完整性未强制（可只传一个指标） | P0 | 独立复审 |
| 4 | H1 正式入口 `evaluate_stability` 接受 `n_permutations`/`seed` 覆盖 | P0 | 代码检查 |
| 5 | D/E 聚合未强制 42–46 五个 Seed 完整 | P1 | 代码检查 |
| 6 | YAML/D2/D3/protocol.py/validate_protocol.py/FPR 文档文件头残留旧版本 | P1 | 文件头检查 |
| 7 | 语义审计未覆盖版本元数据 | P0 | 审计覆盖检查 |
| 8 | absolute FPR 与 burden per 10,000 的线性等价关系未在文档/代码中明确约束 | P1 | 统计定义检查 |

## 2. 每个问题的代码修改位置

| # | 修改位置 |
|---|---|
| 1 | `src/relationships/stability.py`：`_evaluate_stability_impl` 严格分支；`p_value_denominator`；`evaluate_stability` 固定 5001；失败即 NOT_IDENTIFIABLE |
| 2 | `src/evaluation/noninferiority.py`：`_validate_margin`；`evaluate_non_inferiority` 空/不完整/非法 margin → `INVALID_CONFIGURATION` |
| 3 | 同上：`REQUIRED_FPR_METRICS = {abs, rel, burden, block_max}`；`all()` 前先校验四项齐全 |
| 4 | `src/relationships/stability.py`：正式入口签名不含 `n_permutations`/`seed`；从 YAML 读取并校验；`evaluate_stability_testonly` 仅测试路径 |
| 5 | `src/evaluation/statistics.py`：`REQUIRED_SEEDS`、`IncompleteSeedSetError`、`validate_seed_set`、`aggregate_seed_ap_deltas_by_seed`、`paired_block_bootstrap_seed_aggregated_delta_by_seed` |
| 6 | YAML 头部、`docs/PAPER1_RESEARCH_OBJECTIVES.md`、`docs/EXPERIMENT_DESIGN.md`、`docs/PAPER1_EXPERIMENT_PREREGISTRATION.md`、`docs/FPR_NONINFERIORITY_DESIGN.md`、`docs/SEED_AND_STATISTICAL_UNIT_AUDIT.md`、`docs/CAPACITY_MATCHING_AUDIT.md`、`src/protocol.py`、`scripts/validate_protocol.py` |
| 7 | `scripts/verify_acceptance_patch_05.py`（S01–S30 实际断言 + G36–G47） |
| 8 | `_validate_margin` 强制 `burden == 10000 * abs`（rtol 1e-9）；YAML `unit_consistency_rule`；FPR 文档 §10 |

## 3. 修改前后的具体行为区别

| 场景 | 修改前 | 修改后 |
|---|---|---|
| 4999/5000 置换有效 | 用 5000 作分母计算 p 值（静默） | `NOT_IDENTIFIABLE`，`empirical_p=null`，记录 5000/4999/1 |
| 5000/5000 有效 | 分母 5001 | 分母固定 5001 |
| 空 margin `{}` | `all([])` 可能 PASS | `INVALID_CONFIGURATION` |
| 只给一个指标 | 该指标通过即 PASS | `INVALID_CONFIGURATION` |
| 未知指标 | `ValueError` 抛出 | `INVALID_CONFIGURATION`（非 PASS） |
| NaN/Inf/负界值 | 可能参与比较 | `INVALID_CONFIGURATION` |
| `margin_burden != 10000*margin_abs` | 未检查 | `INVALID_CONFIGURATION` |
| H1 正式入口传 `n_permutations=100` | 接受覆盖 | 签名不存在该参数；测试须用 `evaluate_stability_testonly` |
| D/E 只给 3 个 Seed | 生成"完整"聚合 | `INCOMPLETE_SEED_SET`，不生成主结果 |
| 版本文件头 | v1.1/v1.2/PREREG-02/03 | v1.3.0 + PREREG-05 Acceptance Patch |

## 4. H1 p 值分母的最终定义

\[
p = \frac{1 + \#\{null_b \ge observed\}}{5001}
\]

条件：请求 5000 次、有效 5000 次、失败 0 次。任一失败 → `NOT_IDENTIFIABLE`，不计算正式 p 值，
不返回正式效应量；记录 requested/effective/failed/seed/block_len/shift_min/shift_max/失败原因。
代码：`src/relationships/stability.py`；YAML `p_value_denominator: 5001`、`all_permutations_required: true`。

## 5. FPR 四项必要指标的最终决策规则

\[
PASS = PASS_{abs} \land PASS_{rel} \land PASS_{burden} \land PASS_{block\_max}
\]

每个指标：`U_{0.95}(metric) <= margin_metric`。四项必须全部配置且全部通过。
状态优先级：`BLOCKED_PENDING_OWNER_DECISION`（margin=None）→ `INVALID_CONFIGURATION` →
`NOT_IDENTIFIABLE` → `FAIL` → `PASS`。点估计通过、非显著差异、删除失败指标均不得 PASS。

## 6. absolute/burden 单位一致性处理

`burden = 10000 × ΔFPR`，两者是同一统计量的不同单位；配置必须满足
`margin_burden == 10000 * margin_abs`（rtol 1e-9，atol 1e-9），否则
`INVALID_CONFIGURATION`。二者不得被报告为两份独立证据。

## 7. D/E 五 Seed 完整性处理

`REQUIRED_SEEDS = (42,43,44,45,46)`；`validate_seed_set` 拒绝缺失、重复、额外 Seed →
`INCOMPLETE_SEED_SET`；正式聚合/自助入口为 `*_by_seed` 映射接口；聚合顺序仍为
per-seed ΔAP 后取均值；Bootstrap 同一时间块索引作用于标签、参照与全部五个 Seed；
`n_statistical_units = 1`。

## 8. 文件版本元数据修订清单

| 文件 | 修订 |
|---|---|
| `configs/protocol/paper1_prereg_v1.yaml` | 文件头 v1.3.0 / PREREG-05；`acceptance_patch: PREREG-05`；`revision_of_hash` 指向旧 v1.3.0 hash；H1 分母/失败规则；FPR 四项/校验/单位规则；D/E required_seeds |
| `docs/PAPER1_RESEARCH_OBJECTIVES.md` | 标题 v1.3；阶段 PREREG-05；协议 v1.3.0 |
| `docs/EXPERIMENT_DESIGN.md` | 标题 v1.3；阶段 PREREG-05 |
| `docs/PAPER1_EXPERIMENT_PREREGISTRATION.md` | 标题 v1.3；前置版本 v1.2.0；修订基线 314d060；阶段 PREREG-05 |
| `docs/FPR_NONINFERIORITY_DESIGN.md` | 头部 PREREG-05 / v1.3.0 |
| `docs/SEED_AND_STATISTICAL_UNIT_AUDIT.md` | 头部 PREREG-05 / v1.3.0 |
| `docs/CAPACITY_MATCHING_AUDIT.md` | 头部 PREREG-05 / v1.3.0 |
| `src/protocol.py` | 模块说明 v1.3.0 / PREREG-05 |
| `scripts/validate_protocol.py` | 文件说明 v1.3.0 / PREREG-05；新增 `--record-hash`（只记录 revision hash，不封印） |

## 9. 新增测试和原有测试的实际输出

| 项目 | 结果 |
|---|---|
| 完整 pytest | **355 passed / 1 skipped / 0 failed**（`355 passed, 1 skipped in 8.53s`） |
| H1 协议测试（含失败注入） | `test_h1_circular_shift_protocol.py`：19 项通过 |
| FPR 测试 | `test_noninferiority_bootstrap.py`：30 项通过（含空/缺项/NaN/单位不一致/点估计通过上界失败） |
| D/E Seed 完整性 | `test_seed_completeness.py`：11 项通过 |
| 版本元数据 | `test_version_metadata.py`：9 项通过 |
| 语义审计 | **S01–S30：30/30 PASS** |
| 协议验证 | **103/103 PASS**（`validate_protocol.py --record-hash`，非 `--seal`） |

`1 skipped` 为既有跳过项（RQ5/神经模型相关，预注册阶段不引入），本轮未取消、未隐藏。

## 10. G36–G47 逐项验收

| Gate | 内容 | 状态 | 证据 |
|---|---|---|---|
| G36 | H1 p 值分母 | **PASS** | YAML 5001；全部 5000 有效；4999→NOT_IDENTIFIABLE |
| G37 | FPR 空 margin 防护 | **PASS** | `{}`→INVALID_CONFIGURATION，non_inferior=None |
| G38 | FPR 四项指标完整性 | **PASS** | 缺一项→INVALID_CONFIGURATION |
| G39 | FPR 单侧上界决策 | **PASS** | 点估计通过、U95 超界→FAIL |
| G40 | absolute/burden 一致性 | **PASS** | 150 vs 100→INVALID；100 通过校验 |
| G41 | H1 正式入口保护 | **PASS** | 签名无覆盖参数；实际读取 5000/2027；分母 5001 |
| G42 | D/E 五 Seed | **PASS** | 42–46 完整；缺失/重复/额外→INCOMPLETE_SEED_SET |
| G43 | 文档版本一致性 | **PASS** | D1/D2 v1.3；D3 PREREG-05 |
| G44 | 语义审计 | **PASS** | S01–S30 = 30/30 |
| G45 | 完整测试 | **PASS** | 355 passed / 1 skipped / 0 failed |
| G46 | Git 交付 | **PASS** | 远程分支存在且为本地祖先；工作区干净（`rev-list` 证据） |
| G47 | 治理保护 | **PASS** | NOT_GRANTED；未封印；G18 BLOCKED；0 运行；守卫拒绝 |
| **G18** | FPR 非劣界 | **BLOCKED_PENDING_OWNER_DECISION** | `margin=null`，需负责人冻结 |

## 11. 新协议 hash

**`1a877df9993a67f73f0478ace93876c58a4a53f4be098f492f355ba65e4e55e6`**

历史 hash 保留：v1.1.0 `574df167…`、v1.2.0 `6ac5c0fe…`、PREREG-04 v1.3.0 `62bdf4c2…`（`.retired` 文件）。
封印状态保持 `DEFERRED_PENDING_REVIEW`；未创建 v1.3.0 的 `.sealed.sha256`。

## 12. 本地 Git commit

* 分支：`p1-nrs-acceptance-patch-05`
* commit 1：`fix: close prereg v1.3 acceptance gaps`
* commit 2：`docs: complete prereg v1.3 acceptance audit`
* 具体 SHA 见 `results/preregistration/preregistration_acceptance_patch_v1_3.json` 的
  `current_commit` 与 Git 日志。

## 13. GitHub 远程分支和 commit

* 远程分支：`origin/p1-nrs-acceptance-patch-05`
* 本地 HEAD 与远程 HEAD 的同步证据记录在验收 JSON `gates.G46.evidence`（`git ls-remote` 输出）。
* **未合并到 `master`**，等待负责人与 ChatGPT 最终复审后再决定。

## 14. 工作区状态

验收脚本运行时 `git status --porcelain` 为空（干净）；远程分支与本地 HEAD 一致
（`remote_head` 为本地 HEAD 或本地 HEAD 的祖先，无分叉）。

## 15. 尚未解决的问题

| # | 事项 | 状态 | 影响 |
|---|---|---|---|
| 1 | FPR 非劣界 | `BLOCKED_PENDING_OWNER_DECISION` | H2 总体不可最终判定；阻塞封印 |
| 2 | `final_freeze.json`（外部项目 manifest） | `OPEN_EXTERNAL` | 不阻塞 P1 预注册；需负责人处置 |
| 3 | 测试期长相关 | 已披露限制 | bootstrap 解释需在论文说明 |
| 4 | wall-clock/内存容量 | `PENDING_AUTHORISED_EXPERIMENT` | 需授权实验 |
| 5 | 完整英文版 | 待复审后生成 | 形式交付 |

## 16. 是否存在任何意外实验运行

**没有。** 无 `results/runs` 记录；未训练模型；未执行 H1–H4、W2、430 条 Baseline；
未生成正式 Test 结果；未修改 `experiment_authorisation`、`seal_status`、G18 或
`final_freeze.json` 的外部决策状态。仅运行单元测试、合成数据测试、协议验证与静态审计。

---

**最终状态：`REVISION_COMPLETE_PENDING_OWNER_DECISION_AND_CHATGPT_REVIEW`**
（不是 `PROTOCOL_SEALED`，不是 `EXPERIMENT_AUTHORISED`。）
