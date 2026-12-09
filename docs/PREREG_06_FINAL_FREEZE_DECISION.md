# PREREG-06 final_freeze.json 负责人决定记录（GOVERNANCE, append-only）

**任务：** P1-NRS-PREREG-06
**日期：** 2026-12-09
**决定人：** 项目负责人（经任务书转述）
**记录对象：** `D:/第三篇论文/manifests/final_freeze.json`（属于 TSAD-Benchmark-Research 项目，
不是 P1 项目文件）

---

## 1. 负责人决定

> **保留现有 final_freeze.json 内容，并将其作为历史冻结记录保留。**

执行解释（本轮严格遵守）：

1. 读取文件内容与 Git 状态并记录（本文件 §2、§3）。
2. 对文件内容计算 SHA-256 并记录。
3. 不恢复旧版本（不执行 `git restore` / `git checkout`）。
4. 不擅自改写历史冻结内容。
5. 不删除 `OPEN_EXTERNAL` 历史标记。
6. 不擅自提交、覆盖或丢弃该外部文件的工作区修改。
7. 本条决定独立记录于本治理文件；P1 仓库不将该外部文件纳入提交。

## 2. 冻结状态记录（执行时实测）

| 项目 | 值 |
|---|---|
| 文件路径 | `D:/第三篇论文/manifests/final_freeze.json` |
| SHA-256 | `F90FFF26F9E0058AF432E2A9DB3B6CEB53B8BB0825B2F3E2FF652CDFB07087AB` |
| 外部仓库 Git 状态 | ` M manifests/final_freeze.json`（已修改、未暂存，保持原样） |
| 外部仓库 HEAD | `9031ae7`（TSAD-Benchmark-Research，保持原样） |
| HEAD 中的 blob | `92f68b7cc815a1771ba15f0b10bd830717314029`（保持原样） |
| P1 记录文件 | `docs/FINAL_FREEZE_STATUS.md`（状态仍为 `OPEN_EXTERNAL`） |
| P1 协议字段 | `final_freeze` 外部状态不由 P1 代码读取；P1 未修改该文件 |

## 3. 与 PREREG-05 状态的关系

* `final_freeze.json` 仍为外部项目的历史冻结记录，P1 不将其声明为"已完成最终冻结验收"。
* 该决定**不改变** P1 协议封印状态：`seal_status = DEFERRED_PENDING_REVIEW`。
* 该决定**不改变**正式实验授权：`experiment_authorisation = NOT_GRANTED`。
* 该决定**不改变** `G18 = BLOCKED_PENDING_OWNER_DECISION`（FPR 非劣界仍待负责人冻结）。

## 4. 可复核命令（append-only 记录）

```text
Get-FileHash "D:/第三篇论文/manifests/final_freeze.json" -Algorithm SHA256
git -C "D:/第三篇论文" status --porcelain manifests/final_freeze.json
git -C "D:/第三篇论文" rev-parse HEAD:manifests/final_freeze.json
```

**结论：** 按负责人决定保留现状，P1 不修改、不恢复、不提交该外部文件；本记录作为
PREREG-06 治理证据。
