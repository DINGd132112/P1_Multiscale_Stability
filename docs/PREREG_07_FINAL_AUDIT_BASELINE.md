# PREREG-07 最终准入核验 · 初始状态与历史证据快照（W0）

**任务：** P1-NRS-PREREG-07-FINAL-AUDIT · W0
**快照时间：** 2026-12-09T23:40:41+08:00（本审计产生任何提交之前）
**分支：** `p1-nrs-prereg-07-final-audit`（自 `p1-nrs-prereg-07` = `71b3359` 建立）
**机器可读：** [`results/prereg07/final_audit_baseline.json`](../results/prereg07/final_audit_baseline.json)
**生成脚本：** [`scripts/prereg07_final_audit_snapshot.py`](../scripts/prereg07_final_audit_snapshot.py)

> 本快照早于本次审计产生的任何提交。审计的后续提交只是追加的文档/证据提交，
> 不修改 `f92f1e3`、`4823c53`、`89702c6`、`71b3359` 四个原始提交。

---

## 1. Git 状态（审计起点）

| 项 | 值 |
|---|---|
| 当前分支 | `p1-nrs-prereg-07-final-audit`（审计新建，起点 = `p1-nrs-prereg-07`） |
| 审计起点 HEAD | `71b3359db2b69a4502271dd95fe1d556e20323bb` |
| 远程 `origin/p1-nrs-prereg-07` | `71b3359db2b69a4502271dd95fe1d556e20323bb`（与本地一致） |
| 远程 `origin/master` | `314d060eb3a71fd418f1655b3b6c264ae59e6324` |
| 远程 `origin/p1-nrs-model-training-06` | `5aa462459a2bfdb902fefa30c4f8d2c94c3d49fd` |
| 工作区 | 干净（`git status --porcelain` 为空） |
| `master` | `314d060`（未合并、未改动） |

## 2. 四个原始提交（角色区分）

| 提交 | 完整 SHA | 角色 | 时间（+08:00） | 主题 |
|---|---|---|---|---|
| `f92f1e3` | `f92f1e37ce603ee280a0ae38b70d5af66c84a547` | 实验数据恢复 | 2026-12-09T22:47:44 | PREREG-07: restore and validate SMAP WADI data |
| `4823c53` | `4823c534919ba6d3b1311e33925bc5db1d47e749` | **实验结果产生提交**（五数据集训练阶段运行） | 2026-12-09T22:47:49 | PREREG-07: complete five-dataset training coverage |
| `89702c6` | `89702c6ed666c78c998be402713ff7ea8245e7a0` | **验收证据产生提交**（溯源/风险/验收报告） | 2026-12-09T22:47:54 | PREREG-07: provenance risk audit and acceptance report |
| `71b3359` | `71b3359db2b69a4502271dd95fe1d556e20323bb` | **最终文档补记提交**（推送后验收状态） | 2026-12-09T22:48:19 | docs: record PREREG-07 acceptance status after branch push |

三者角色不同：实验结果、验收证据、最终文档不可统一称为“实验提交”。

## 3. 关键文件指纹（快照时）

| 文件 | SHA-256 | 字节 |
|---|---|---:|
| `configs/protocol/paper1_prereg_v1.yaml` | `d1e8604da4477fdd2588a6d0692199c335118d85c489ce9b1f4d493dff921089` | 30,989 |
| `configs/training_scope.yaml` | `78acd086d97f2feb97fb8ad7fece44d8e1ccad84d5116baef7962d6b6bf93c20` | 1,138 |
| `src/data/splits.py` | `ac72e10ac4efa47d46d9f6e5e9717ddfee12626fe1ac5771e4913e42903b8898` | 3,455 |
| `src/data/dataset.py` | `d866feae33fc5a19e00a7165a28bbe7b0ff57a91ceeba6b2b2f459c57726f5f3` | 7,748 |
| `src/training/pipeline.py` | `ba0f056bd0f2d5a33580f69210581e49b6c0999cf6902d8365346debc4fa50dd` | 22,110 |
| `src/training/h1.py` | `b52d31e928a16e533f7c434e0e03a6c6e8737124a04d109c5326f3a49ec7de6f` | 2,730 |
| `src/protocol.py` | `e6651d3c9abd65b4343e6eff91a3e24ad4f9f7eaa71cf51fe5d6a85be446a3bb` | 11,347 |
| `results/prereg07/acceptance.json` | 见机器可读 JSON | — |
| `results/prereg06/acceptance.json` | 见机器可读 JSON | — |
| `results/preregistration/data_fingerprints.json` | `3fae47410019decf345998b53775bcfb3ffdf412e44b124c3558068b1c1cb077` | 12,565 |
| 五份 `results/runs/prereg06_*/run.json` | 见机器可读 JSON | — |
| 五份 `results/prereg06/h1/*/h1.json` | 见机器可读 JSON | — |

完整清单（20 个关键文件 + 5 份运行记录 + 5 份 H1 记录，共 30 项，含 SHA-256 与字节数）
见 `results/prereg07/final_audit_baseline.json` 的 `files` 字段。

## 4. 授权与治理状态（快照时）

| 项 | 值 |
|---|---|
| 协议版本 | `p1-nrs-prereg-v1.3.0` |
| 协议 hash | `ea2a57f397c72a48b46d0695a7439dd4524d1a175b8aeb5afe3c9628918bf701` |
| 协议状态 | `REVISION_PENDING_CHATGPT_REVIEW` |
| `seal_status` | `DEFERRED_PENDING_REVIEW` |
| `experiment_authorisation` | `NOT_GRANTED` |
| G18（FPR 非劣性） | `BLOCKED_PENDING_OWNER_DECISION` |
| FPR margin | `null` |
| 训练授权 | `GRANTED_FOR_TRAINING_VALIDATION`（`configs/training_scope.yaml`） |

## 5. 已有验收结果（快照时，保持原样）

`results/prereg07/acceptance.json`：**G71–G88 共 18 个 gate，0 FAIL / 0 BLOCKED**，
`final_status = TRAINING_STAGE_COMPLETE_PENDING_TEST_AUTHORIZATION`。

**该历史结论只在 G71–G88 的检查范围内成立**：这 18 个 gate 没有任何一项检查
“协议切分 vs 实际执行切分”。本次最终审计新增 G89 记录该冲突（详见
[`docs/PREREG_07_SPLIT_PROVENANCE_AUDIT.md`](PREREG_07_SPLIT_PROVENANCE_AUDIT.md)），
并且**不重写**该历史 JSON（append-only）。

## 6. Test 隔离状态（快照时）

| 项 | 值 |
|---|---|
| 训练运行记录 | 5 份，全部 `test_accessed=false` |
| H1 记录 | 5 份，全部 `test_accessed=false` |
| 本次审计读取 Test 数组/标签 | **否** |
| 正式 Test 评价 | 未运行 |
| H2–H4 | 未运行 |

## 7. 范围与限制

**在范围内：** 只读检查代码、协议、配置、运行记录、缓存元数据、H1 记录、历史审计与 Git 历史；
新增 G89–G93 验收门与审计文档；生成机器可读证据。

**不在范围内：** 读取 Test 数组/标签；重跑训练/H1/D/E/独立复算；修改协议、模型、负对照、比较族、
历史记录、`final_freeze.json`、`master`；授予 Test 授权或填写 FPR margin。

## 8. 历史保护

* 四个原始提交在审计中只读引用，`G91` 会自动校验其存在与 `master` 未移动；
* 历史运行/H1/验收 JSON 不被覆盖；
* 审计提交只做追加（新文件或明确的最小文档修订），不 `rebase`、不 `reset`、不 `amend` 历史。

**快照结论：审计起点状态完整、干净、可追溯。**
