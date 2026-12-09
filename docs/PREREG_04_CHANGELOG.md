# PREREG-04 修改日志（CHANGELOG）

**阶段：** P1-NRS-PREREG-04
**基线：** `bc6e3c4`（协议 v1.2.0）
**分支：** `p1-nrs-prereg-04`
**协议：** v1.2.0（`6ac5c0fe…`）→ **v1.3.0**（`62bdf4c2…`）
**最终状态：** `REVISION_COMPLETE_PENDING_OWNER_DECISION_AND_CHATGPT_REVIEW`
**日期：** 2026-12-09

---

## 1. 修订清单

| 编号 | 类型 | 修订 | 修改文件 | 测试/证据 |
|---|---|---|---|---|
| P0-1 | H1 循环移位 | 删除 500 次默认与 `[1,n-1]` 范围；固定 5000/2027；移位 `UniformInteger[block_len, n_fit-block_len]` 两端包含；`n_fit<=2*block_len` 拒绝；运行记录字段 | `src/relationships/stability.py`、YAML `rq1_circular_shift`、D2 §18.1、D3 RV-17 | `test_h1_circular_shift_protocol.py`（11 项）、G28 |
| P0-2 | FPR 非劣性 | 点估计比较改为**单侧配对时间块 Bootstrap 上界**（alpha=0.05）；四种指标；block-max 每次重采样重算；状态优先级 BLOCKED/NOT_IDENTIFIABLE/FAIL/PASS | `src/evaluation/noninferiority.py`、YAML `fpr_non_inferiority.statistical_test`、D2 §18.2、D3 RV-18、`FPR_NONINFERIORITY_DESIGN.md` §10 | `test_noninferiority_bootstrap.py`（15 项）、G29 |
| P0-3 | 文档正文同步 | D2/D3 正文更新到 v1.3 定义（不再只追加记录）：H1、Seed 单位、D/E 聚合、事件、A_cap、FPR、效应量 | `docs/EXPERIMENT_DESIGN.md` §18、`docs/PAPER1_EXPERIMENT_PREREGISTRATION.md` RV-17…23 | 语义审计 S01–S17、G32 |
| P1-1 | D/E Seed 聚合 | 冻结为**先逐 seed 计算 AP 差值再取平均**；Bootstrap 同一索引作用于标签/参照/全部五个 seed；`n_statistical_units=1` | `src/evaluation/statistics.py`、YAML `seed_aggregation`、D2 §18.3、D3 RV-19 | `test_seed_aggregation.py`（7 项）、G30 |
| P1-2 | 效应量 | 数据集层 Cliff's δ 判 **NOT_ESTIMABLE**；主效应改为配对 ΔAP + CI + 跨数据集 W/T/L + 方向一致性；禁止用 bootstrap/seed 计算 δ | `src/evaluation/statistics.py`、YAML `effect_size_policy`、`EFFECT_SIZE_AND_PAIRED_UNIT_AUDIT.md` | `test_effect_size_statistics.py`（7 项）、G31 |
| H | 版本/哈希 | v1.2.0 → v1.3.0；新 hash；v1.1.0/v1.2.0 历史 hash 保留为 `.retired` | YAML、`*.retired` 文件 | G34 |
| A | 审计/验收 | 语义一致性审计 17 项；G28–G35 验收；v1.3 协议验证 95 项 | `scripts/audit_preregistration_04_semantics.py`、`scripts/verify_preregistration_04.py` | `preregistration_semantic_audit_v1_3.json`、`preregistration_verification_v1_3.json` |

## 2. 未改动（保护）

* 研究问题、三层定义、B1/B2 边界、H2 四项必要比较、H3/H4 分工；
* 5 个数据集、FB v1.1 90/10 切分、数据指纹、历史 Baseline；
* W1.7 / W1.7-R 原始证据；
* `governance.experiment_authorisation = NOT_GRANTED`；
* `protocol.seal_status = DEFERRED_PENDING_REVIEW`；
* `final_freeze.json = OPEN_EXTERNAL`；
* G18 仍为 `BLOCKED_PENDING_OWNER_DECISION`。

## 3. 版本与哈希

| 项目 | 值 |
|---|---|
| v1.1.0 hash（保留） | `574df16703a043da31801575d6e67bfa73ad41a8a0259577af5378ceeeb7a9fe` |
| v1.2.0 hash（保留） | `6ac5c0feaee3b87079100c38a68cf9848a649cce53554429923d701225afffdf` |
| **v1.3.0 hash（生效）** | **`62bdf4c288b0e0d22e13c1e88dc93baf44cbd0987c6b283fa09a5e5ff61df01d`** |
| revision hash 文件 | `configs/protocol/paper1_prereg_v1.revision.sha256` |
| 历史文件 | `.v1.0.0.sealed.sha256.retired`、`.v1.1.0.revision.sha256.retired`、`.v1.2.0.revision.sha256.retired` |
| 封印 | 未执行 `--seal` 之外的最终封印；`seal_status = DEFERRED_PENDING_REVIEW` |

## 4. 验证结果

| 项目 | 结果 |
|---|---|
| 协议验证（v1.3） | **95/95** |
| 语义一致性审计 | **17/17** |
| 完整 pytest | **321 passed / 1 skipped** |
| G28–G35 | **9 PASS + 1 BLOCKED（G18）+ 0 FAIL** |
| 正式运行记录 | 0 |

## 5. 未解决事项

1. FPR 非劣界未冻结（G18 BLOCKED）→ H2 总体不可最终判定；
2. `final_freeze.json` 仍 `OPEN_EXTERNAL`；
3. 测试期长相关限制已披露，但无法在预注册阶段消除；
4. wall-clock/内存容量数值需授权实验；
5. 完整英文版文档待复审后生成。
