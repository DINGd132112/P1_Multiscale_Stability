# PREREG-07 final_freeze 记录（FINAL FREEZE RECORD）

**阶段：** P1-NRS-PREREG-07 · W4
**证据：** `results/prereg07/final_freeze_fingerprint.json`
**日期：** 2026-12-09

---

## 1. 负责人决定（沿用 PREREG-06）

> **保留现有 `final_freeze.json` 内容，并将其作为历史冻结记录保留。**
> 不恢复、不覆盖、不重新生成、不删除 `OPEN_EXTERNAL` 历史标记。

本轮不重新讨论该决定。

## 2. 文件指纹（本轮实测）

| 项目 | 值 |
|---|---|
| 路径 | `D:/第三篇论文/manifests/final_freeze.json` |
| 存在 | 是 |
| SHA-256 | `f90fff26f9e0058af432e2a9db3b6ceb53b8bb0825b2f3e2ff652cdfb07087ab` |
| 大小 | 3300 字节 |
| 外部仓库 HEAD | `9031ae7d91435e5078137f3da1039543f0efd314` |
| 外部仓库 Git 状态 | `M manifests/final_freeze.json`（保持原样，未提交/未恢复） |
| P1 是否修改 | **否** |
| 决定记录 | `docs/PREREG_06_FINAL_FREEZE_DECISION.md`（append-only 治理文件） |
| 本轮决定记录 | 本文件（新增） |

## 3. 与 PREREG-06 记录的一致性

PREREG-06 记录的 SHA-256 为 `F90FFF26F9E0058AF432E2A9DB3B6CEB53B8BB0825B2F3E2FF652CDFB07087AB`
（大写），本轮实测为同一值（小写）。文件大小与外部 Git 状态一致，说明该历史冻结记录在
PREREG-07 期间未被改动。

## 4. 对 P1 的影响

* 不改变 `seal_status = DEFERRED_PENDING_REVIEW`；
* 不改变 `experiment_authorisation = NOT_GRANTED`；
* 不改变 `G18 = BLOCKED_PENDING_OWNER_DECISION`；
* 不阻塞本轮五数据集训练（该文件属于另一个项目的冻结清单，P1 代码不读取它）。

## 5. 可复核命令

```bash
Get-FileHash "D:/第三篇论文/manifests/final_freeze.json" -Algorithm SHA256
git -C "D:/第三篇论文" status --porcelain manifests/final_freeze.json
git -C "D:/第三篇论文" rev-parse HEAD
```
