# PREREG-04 基线审计（BASELINE AUDIT）

**阶段：** P1-NRS-PREREG-04（W0）
**日期：** 2026-12-09
**状态：** 完成；W0 通过后进入 W1

---

## 1. Git 基线

| 项目 | 值 |
|---|---|
| 仓库 | `https://github.com/DINGd132112/P1_Multiscale_Stability` |
| 基线分支 | `master` |
| 基线 HEAD / origin/master | `bc6e3c46d168444b1a77af9afc1d449cd5752c40`（一致） |
| 工作区 | 干净（0 项未提交） |
| 修订分支 | `p1-nrs-prereg-04`（从 `bc6e3c4` 建立） |
| 历史提交保护 | `dc58a34`、`2a21241`、`bc6e3c4` 均保留，不覆盖 |

## 2. 文件清单（修订前）

| 文件 | 作用 |
|---|---|
| `configs/protocol/paper1_prereg_v1.yaml` | 协议真源（v1.2.0） |
| `src/protocol.py` | 唯一协议读取/校验/守卫 |
| `src/relationships/stability.py` | H1 分块、循环移位零分布 |
| `src/evaluation/event_eval.py` | 事件评价 |
| `src/evaluation/statistics.py` | Bootstrap、Holm、效应量 |
| `src/evaluation/noninferiority.py` | FPR 非劣性（v1.2 为点估计比较） |
| `docs/PAPER1_RESEARCH_OBJECTIVES.md`、`EXPERIMENT_DESIGN.md`、`PAPER1_EXPERIMENT_PREREGISTRATION.md` | 研究定义与预注册 |

## 3. 协议版本与哈希（修订前）

| 项目 | 值 |
|---|---|
| 协议版本 | `p1-nrs-prereg-v1.2.0` |
| revision hash | `6ac5c0feaee3b87079100c38a68cf9848a649cce53554429923d701225afffdf` |
| 历史 hash | v1.0.0 `c088ae42…58bf`（retired）、v1.1.0 `574df167…a9fe`（retired） |
| seal_status | `DEFERRED_PENDING_REVIEW` |
| G18 | `BLOCKED_PENDING_OWNER_DECISION` |

## 4. 治理状态

* `governance.experiment_authorisation = NOT_GRANTED`；
* `final_freeze.json = OPEN_EXTERNAL`；
* 正式运行记录 0 条；无 H1–H4、无 W2、无训练；
* 守卫 `assert_experiment_authorised` 正常拒绝正式实验调用。

## 5. 当前已知问题（本轮整改对象）

| 编号 | 问题 | 证据 |
|---|---|---|
| P0-1 | H1 循环移位代码默认 500 次、范围 `[1, n-1]`，与 YAML 的 5000 次、`[block_len, n_fit-block_len]` 不一致 | `src/relationships/stability.py` 旧签名 |
| P0-2 | FPR 非劣性只比较点估计 `ΔFPR <= margin`，没有置信上界统计检验 | `src/evaluation/noninferiority.py` |
| P0-3 | `EXPERIMENT_DESIGN.md`、`PAPER1_EXPERIMENT_PREREGISTRATION.md` 正文残留 v1.1 定义（只追加了修订记录） | 文档正文 |
| P1-1 | D/E 五 Seed 的 AP 聚合与 Bootstrap 顺序未冻结（先平均分数还是先算差值） | YAML 与统计设计 |
| P1-2 | Cliff's δ 的统计单位不严谨（单配对差只能产生 ±1；bootstrap/seed 非独立样本） | `statistics.py`、YAML |

## 6. 本轮允许修改的文件范围

* 协议：`configs/protocol/paper1_prereg_v1.yaml`（升级 v1.3.0，保留历史 hash）；
* 代码：`src/relationships/stability.py`、`src/evaluation/noninferiority.py`、
  `src/evaluation/statistics.py`、`src/protocol.py`；
* 脚本：`scripts/validate_protocol.py`、新增审计/验收脚本；
* 测试：新增 `test_h1_circular_shift_protocol.py`、`test_noninferiority_bootstrap.py`、
  `test_seed_aggregation.py`、`test_effect_size_statistics.py`，并修正受影响的既有测试；
* 文档：`EXPERIMENT_DESIGN.md`、`PAPER1_EXPERIMENT_PREREGISTRATION.md` 正文同步；新增本审计、
  `EFFECT_SIZE_AND_PAIRED_UNIT_AUDIT.md`、`PREREG_04_SEMANTIC_CONSISTENCY_AUDIT.md`、
  `PREREG_04_CHANGELOG.md`、`PREREG_04_FINAL_REPORT.md`。

**不得修改：** W1.7/W1.7-R 证据、430 条历史评分、数据切分、`final_freeze.json`、历史协议版本、
既有审计记录。

## 7. W0 结论

基线明确、工作区干净、治理状态正确、历史版本可追溯、已知问题清单完整。**W0 PASS**，进入 W1。
