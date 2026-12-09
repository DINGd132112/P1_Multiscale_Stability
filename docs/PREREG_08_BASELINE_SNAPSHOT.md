# PREREG-08 基线快照（W0）

**任务：** P1-NRS-PREREG-08 · W0（冻结当前审计基线）
**分支：** `p1-nrs-prereg-08`（自 `p1-nrs-prereg-07-final-audit` = `7645fd2` 建立）
**日期：** 2026-12-10
**机器可读：** [`results/prereg08/baseline_snapshot.json`](../results/prereg08/baseline_snapshot.json)
**生成脚本：** [`scripts/prereg08_baseline_snapshot.py`](../scripts/prereg08_baseline_snapshot.py)

> 本快照只读，未修改协议、代码、缓存、运行记录或历史结果；未读取 Test 数组/标签。

---

## 1. Git 与历史保护

| 项 | 值 |
|---|---|
| 基准分支 | `p1-nrs-prereg-07-final-audit` |
| 基准 HEAD | `7645fd2ace6a462f5d2c38234191fcb6b7b0d1d2` |
| 新工作分支 | `p1-nrs-prereg-08`（起点 = 基准 HEAD） |
| 起点工作区 | 干净（创建本快照脚本前 `git status --porcelain` 为空） |
| 远程 `origin/p1-nrs-prereg-07-final-audit` | `7645fd2`（与本地一致） |
| 远程 `origin/p1-nrs-prereg-07` | `71b3359`（历史状态，保持不动） |
| 远程 `origin/master` | `314d060`（不合并、不改动） |

**历史保护策略（append-only）：**

* PREREG-06/07 全部运行记录、原始 NPZ、H1 JSON、历史报告**不删除、不覆盖**；
* 新训练运行使用新的 `run_id`，不占用旧目录；
* 旧 60/20/20 缓存保留（不同 cache key），新 90/10 缓存另存；
* `p1-nrs-prereg-07`、`p1-nrs-prereg-07-final-audit`、`master` 是三个不同历史状态，不混淆。

## 2. 协议与治理状态

| 项 | 值 |
|---|---|
| 协议版本 | `p1-nrs-prereg-v1.3.0` |
| 协议 hash | `ea2a57f397c72a48b46d0695a7439dd4524d1a175b8aeb5afe3c9628918bf701` |
| 协议 YAML SHA-256 | `d1e8604da4477fdd2588a6d0692199c335118d85c489ce9b1f4d493dff921089` |
| `seal_status` | `DEFERRED_PENDING_REVIEW` |
| `experiment_authorisation` | `NOT_GRANTED` |
| G18（FPR 非劣性） | `BLOCKED_PENDING_OWNER_DECISION` |
| FPR margin | `null` |
| `final_freeze.json` | 未修改（指纹 `f90fff26…` 记录于 PREREG-07） |

## 3. 五数据集指纹与缓存完整性

| 数据集 | 原始 train SHA-256（前 16） | 处理缓存 | 缓存 SHA-256（前 16） | 与记录一致 |
|---|---|---|---|---|
| SWaT | `e7cc334f37517ed3` | `swat_a2d8c9a8b82f5c30.npz` | `7441238999d3c0dc` | 是 |
| PSM | `cc871dc50ee23084` | `psm_ef3e2792770c575e.npz` | `14b08db307afebbc` | 是 |
| MSL | `8ceba1249a40c90c` | `msl_7c067433b93ef5b9.npz` | `3c310441e0cd588b` | 是 |
| SMAP | `1ff0876185e9a046` | `smap_283a88e0805baa35.npz` | `7c70af7783adf6b8` | 是 |
| WADI | `a278ae880b115f4e` | `wadi_ef807175220a024f.npz` | `f04aa452d3baeea8` | 是 |

完整原始 CSV SHA-256、文件大小、处理缓存 SHA-256 与预注册切分边界见
`baseline_snapshot.json` 的 `fingerprints` 字段。

## 4. PREREG-06/07 运行清单

| 数据集 | run_id | train/val/calib | 训练秒 | GPU 峰值 MB | `split_id` 字段 |
|---|---|---:|---:|---:|---|
| MSL | `prereg06_msl_w128__20261209T191205_237850_0000` | 34,990 / 11,663 / 11,664 | 5.455 | 1,623.6 | 无 |
| PSM | `prereg06_psm_w128__20261209T191210_801016_0001` | 79,489 / 26,496 / 26,496 | 3.680 | 1,623.6 | 无 |
| SMAP | `prereg06_smap_w128__20261209T214426_111514_0000` | 81,110 / 27,037 / 27,036 | 5.476 | 745.8 | 无 |
| SWaT | `prereg06_swat_w128__20261209T191214_745523_0002` | 284,040 / 94,680 / 94,680 | 27.643 | 1,623.6 | 无 |
| WADI | `prereg06_wadi_w128__20261209T214533_858540_0000` | 470,743 / 156,914 / 156,914 | 130.124 | 3,921.3 | 无 |

* 五份运行记录均 `test_accessed=false`、`protocol_hash=ea2a57f3…`，但**均缺少 `split_id / fit_rows / calibration_rows / test_rows`**；
* 另有一个**中止的 WADI 运行目录** `results/runs/prereg06_wadi_w128__20261209T214436_686413_0000`（无 `run.json`、0 MB），记录为 incomplete，不计入正式运行；
* 结果产物：`results/runs` 共 81.7 MB，`data/processed` 共 52.0 MB，`results/prereg07` 共 478.5 MB（含 WADI 临时 fit 矩阵缓存 `wadi_fit_f64.npy`，gitignored）。

## 5. 历史 H1 结果（60% Fit 上产生，保留）

| 数据集 | n_fit | p | observed | null q95 | block_len | 秒 | 执行 |
|---|---:|---:|---:|---:|---:|---:|---|
| SWaT | 284,040 | 2.0e-4 | 0.5725 | 0.1435 | 28,404 | 747.8 | 串行 |
| PSM | 79,489 | 2.0e-4 | 0.8172 | 0.5857 | 7,949 | 114.7 | 串行 |
| MSL | 34,990 | 2.0e-4 | 0.4705 | 0.2584 | 3,499 | 157.9 | 串行 |
| SMAP | 81,110 | 2.0e-4 | 0.6333 | 0.2237 | 8,111 | 119.9 | 串行 |
| WADI | 470,743 | 2.0e-4 | 0.5468 | 0.0560 | 47,074 | 918.7 | 线程池 8 |

五份记录均 5000/5000 有效、0 失败、分母 5001、seed 2027、`test_accessed=false`。

## 6. 验收状态（快照时）

### 6.1 原有 G71–G88（PREREG-07，原样保留）

`results/prereg07/acceptance.json`：18 个 gate，**0 FAIL / 0 BLOCKED**，
`final_status = TRAINING_STAGE_COMPLETE_PENDING_TEST_AUTHORIZATION`。
该结论不含“协议切分 vs 实际执行”的检查。

### 6.2 最终审计 G89–G93

`results/prereg07/final_audit_acceptance.json`：

| Gate | 状态 |
|---|---|
| **G89 协议切分一致性** | **FAIL**（C2/C4/C8 FAIL；C5/C6 BLOCKED） |
| G90 WADI H1 执行一致性 | PASS |
| G91 Git 证据链 | PASS |
| G92 FPR 决策材料 | PASS（材料完整，≠ G18 PASS） |
| G93 Test 授权申请 | PASS（申请完整，≠ 授权） |

`final_status = TRAINING_STAGE_BLOCKED_AUDIT_REQUIRED`。

### 6.3 G89 FAIL 原始证据（摘要）

* C2：实现默认 `fit_frac=0.6, val_frac=0.2`，协议声明 0.9/0.0；
* C4：五数据集实际缓存切分为 60/20/20，与协议 90/10 边界不符；
* C8：五数据集 H1 的 `n_fit` 等于 60% Fit 行数；
* C5/C6：运行记录缺少 `split_id / fit_rows / calibration_rows / test_rows`，无法自证切分。

完整证据：`results/prereg07/g89_split_consistency.json`。

## 7. Test 隔离状态

| 项 | 值 |
|---|---|
| 训练运行记录 | 5 份，全部 `test_accessed=false` |
| H1 记录 | 5 份，全部 `test_accessed=false` |
| 本快照读取 Test 数组/标签 | **否** |
| 正式 Test 授权 | `NOT_GRANTED` |
| H2–H4 | 未运行 |

## 8. W0 验收

| 检查 | 结果 |
|---|---|
| 工作区干净（起点） | ✓ |
| 本地与远程审计分支一致 | ✓（`7645fd2`） |
| 新建 `p1-nrs-prereg-08` 分支 | ✓ |
| 历史结果、NPZ、H1 JSON 完整保留 | ✓ |
| 协议/模型未修改 | ✓ |
| 快照 JSON 生成 | ✓ |
| 未访问 Test | ✓ |

**W0 = PASS。** 进入 W1（只读切分审计与负责人决策材料）。
