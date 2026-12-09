# final_freeze.json 责任与状态审查

**文件性质：** 外部治理事项记录（append-only）。
**被审查对象：** `D:/第三篇论文/manifests/final_freeze.json`（**属于另一个项目** TSAD-Benchmark-Research，不是 P1 项目）。
**结论：** 该文件存在**预先存在的未提交修改**，来源可定位到原项目自身的 W7 冻结流程（提交 `9031ae7` 后数秒），**与 W1.7 / W1.7-R 无关**。本次审查**不恢复、不提交、不采纳**该修改；在获得原项目负责人确认前，**不得**把该文件声明为"已完成最终冻结验收"。
**状态：** `OPEN_EXTERNAL`（外部待处理，不阻塞 Paper 1 预注册）
**日期：** 2026-12-09

---

## 1. 事实认定

| 项目 | 值 | 方法 |
|---|---|---|
| 文件路径 | `D:/第三篇论文/manifests/final_freeze.json` | 直接检查 |
| Git 工作区状态 | ` M manifests/final_freeze.json`（已跟踪、已修改、未暂存） | `git status --porcelain` |
| HEAD（原项目） | `9031ae7` — "W7 complete: independent verification PASS (R05/R06/R06b), final freeze manifest, acceptance COMPLETE, progress/task logs finalised" | `git log` |
| HEAD 中的 blob | `92f68b7cc815a1771ba15f0b10bd830717314029` | `git rev-parse HEAD:manifests/final_freeze.json` |
| 工作区 blob | `b2dfecfbdf0f883db7d41252398823b4ef999ec1` | `git hash-object manifests/final_freeze.json` |
| 工作区文件 mtime | **2026-12-09 07:35:41** | 文件系统时间戳 |
| 引入该文件的提交时间 | 2026-12-09 **07:35:36**（`9031ae7`） | `git show -s --format=%ci` |
| W1.7-R 审查开始时间 | 2026-12-09 **12:54:54**（`reports/w1_7_review/.review_started_at`） | 审查标记文件 |

**时间线：** 提交 `9031ae7`（07:35:36）写入该文件的旧版本 → 约 5 秒后（07:35:41）有人在**提交之后**修改了工作区文件、且**未再次提交** → 5 小时后 W1.7-R 审查开始（12:54:54）。因此修改**早于**本次审查，**不是** W1.7 或 W1.7-R 造成的。

## 2. 修改内容（完整 diff）

```diff
@@ -1,7 +1,8 @@
 {
   "project": "TSAD-Benchmark-Research",
   "freeze_utc": "2026-12-09T07:40:00Z",
-  "git_commit": "879f400",
+  "reviewed_code_commit": "879f400",
+  "freeze_commit": "9031ae7",
   "status": "COMPLETE",
   "protocol_version": "1.1",
   "datasets": ["msl", "smap", "psm", "swat", "wadi"],
```

仅两行字段变化：
* `git_commit: 879f400` 被替换为 `reviewed_code_commit: 879f400`；
* 新增 `freeze_commit: 9031ae7`。

## 3. 影响评估

| 维度 | 影响 | 依据 |
|---|---|---|
| 数据 | **无** | 该文件是冻结清单（JSON 元数据），不参与任何数据读取路径 |
| 模型 | **无** | 无代码读取该文件（全项目检索仅 `PROGRESS.md`、`ACCEPTANCE.md` 两处**文本引用**） |
| 实验协议 | **无** | 协议由 `src/datasets/loader.py`、`src/calibration/thresholds.py`、`src/scoring/runner.py` 的常量驱动；该文件不被执行代码读取（见 W1.7-R5） |
| 实验结果 | **无** | 430 条评分、指标、聚合表均不依赖该文件 |
| 冻结声明的**语义** | **有（仅元数据）** | 修改把"单一 git_commit"拆为"被审查代码提交 879f400"与"冻结提交 9031ae7"，语义上更准确 |
| 冻结声明的**版本化状态** | **有（治理问题）** | 修正只存在于工作区，**未提交**；`9031ae7` 中的版本仍是旧的单字段形式，且 `freeze_commit: 9031ae7` 是自引用——该提交里的文件并不包含此字段 |

## 4. 负责人确认状态

按任务要求，应向原项目负责人确认修改来源与意图。本次为自动化执行阶段，**无法在本轮获得负责人的明确确认**。因此：

* 不假设该修改"有效"；
* 不自行恢复（`git checkout`）；
* 不自行提交到原项目；
* 不将其纳入任何冻结版本声明；
* 不将修改归咎于 W1.7-R（时间线已证明无关）。

**待办（需负责人决定，三选一）：**

| 选项 | 操作 | 后果 |
|---|---|---|
| A. 保留并提交 | 由原项目负责人在该项目内提交该修改 | 冻结清单与 `9031ae7` 不一致的问题被正式记录；需同步更新 `PROGRESS.md`/`ACCEPTANCE.md` 的引用语义 |
| B. 恢复 | 由原项目负责人执行 `git restore manifests/final_freeze.json` | 冻结清单与提交保持一致（回到单字段形式） |
| C. 重新冻结 | 在原项目内做一次新的冻结提交，写入最终字段 | 最干净，但需原项目负责人授权 |

## 5. 对 Paper 1 预注册的影响

* **不阻塞。** Paper 1 的预注册只依赖 P1 项目自身的数据协议、评价协议与已经完成的 W1.7/W1.7-R 证据；该文件属于另一个项目的冻结清单。
* **不得引用为已验收。** 本阶段任何文档不得声称 TSAD-Benchmark-Research 的"最终冻结验收"已完成；引用该 430 条基线时，只能引用其已提交的评分与指标（W1.7-R4 已证明其可追溯性），并注明该清单存在一项外部待处理的元数据修改。
* 该事项以 `OPEN_EXTERNAL` 状态登记，待负责人处理后更新本文件（append-only）。

## 6. 验收自检

| 验收条件 | 结果 |
|---|---|
| 确认修改文件的 Git diff | 通过（§2 完整 diff） |
| 确认修改时间与对应提交 | 通过（§1：07:35:41 vs 提交 07:35:36，HEAD=9031ae7） |
| 检查是否影响数据/模型/协议/结果 | 通过（§3：均无影响，仅元数据语义） |
| 询问原项目负责人 | **未能完成**（自动化阶段不可交互）→ 记录为待确认 |
| 根据负责人决定保留/提交/恢复 | **未执行**（无授权，按任务禁止自行处理） |
| 不假设有效、不自行恢复、不归咎 W1.7-R、不纳入冻结版本 | 全部遵守 |
| 记录为外部治理遗留问题、不阻塞预注册 | 通过（`OPEN_EXTERNAL`） |
