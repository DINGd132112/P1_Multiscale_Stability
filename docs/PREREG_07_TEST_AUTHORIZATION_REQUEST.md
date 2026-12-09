# PREREG-07 正式 Test 授权申请材料（TEST AUTHORIZATION REQUEST）

**阶段：** P1-NRS-PREREG-07 · W5
**性质：** 授权申请材料；**本文件不构成 Test 授权，也不访问 Test**
**日期：** 2026-12-09

---

## 1. 十个准入问题的回答

| # | 问题 | 回答 | 状态 |
|---|---|---|---|
| 1 | 五个数据集是否完整？ | SWaT、PSM、MSL、SMAP、WADI 均完成训练阶段运行；SMAP/WADI 原始哈希与 canonical 一致，标签逐元素 0 差异 | **PASS** |
| 2 | 模型和负对照是否全部运行？ | 19 组（A1/A2/A_cap/B1/B2/C1/C2/D1/D2/D3/D4/D4′/E + 多尺度 + H3/H4 融合）在五个数据集上全部运行；D/E 五 Seed 42–46 真实运行 | **PASS** |
| 3 | H1 是否完成？ | SWaT/PSM/MSL/SMAP 已完成；WADI 以同一冻结统计量的并行执行完成（shift 表与串行 RNG 核对），结果见 `results/prereg06/h1/` 与 `acceptance.json` | 见 acceptance |
| 4 | B2 科学风险是否完整披露？ | 是。`docs/PREREG_07_B2_SCIENTIFIC_RISK.md` 披露 D2/D3/E 高相关及其数据集依赖；未修改 B2/负对照/比较族 | **PASS** |
| 5 | 协议 Hash 是否统一？ | 当前协议 `ea2a57f3…`；Git 历史六个版本 hash 全部“声明=独立复算”；全部运行记录使用当前 hash；PREREG-05 的 `1a877df9…` 为历史版本（H1 锁定前） | **PASS** |
| 6 | 数据指纹是否齐全？ | 五个数据集 raw CSV + P1 processed npz 的 SHA-256/大小/路径/切分已记录 | **PASS** |
| 7 | 事件评价接口是否可用？ | `src/evaluation/event_eval.py` 已存在并通过测试（命中窗口、最大匹配、最小延迟、全计数、事件 Recall Bootstrap）；未在 Test 上使用 | **PASS（接口就绪）** |
| 8 | FPR 非劣界是否已由负责人冻结？ | **没有。** `G18 = BLOCKED_PENDING_OWNER_DECISION`，`margin = null`；决策材料见 `docs/PREREG_07_FPR_DECISION_MATERIAL.md` | **BLOCKED** |
| 9 | final_freeze 是否完成指纹归档？ | 是。SHA-256 `f90fff26…`，外部仓库状态与负责人“保留”决定已记录 | **PASS** |
| 10 | 正式 Test 是否满足授权条件？ | **否。** 第 8 项未满足；且正式 H2–H4 尚未获得负责人/ChatGPT 授权 | **BLOCKED** |

## 2. 当前治理状态（不可由 DeepSeek 修改）

```text
experiment_authorisation = NOT_GRANTED
seal_status = DEFERRED_PENDING_REVIEW
G18 = BLOCKED_PENDING_OWNER_DECISION
margin = null
final_freeze.json = 保留（外部文件，OPEN_EXTERNAL 历史记录）
```

## 3. 申请执行的正式工作（一旦授权）

1. 在五个数据集上一次性运行正式 Test 评分（A/B/C/D/E 组，固定配置）；
2. H2-A / H2-D / H2-E / H2-CAP 四族比较（配对时间块 Bootstrap 5000、Holm、未调整 CI）；
3. H3（32 vs 512）与 H4（32+128+512 vs 32+512）配对差值检验；
4. FPR 四项非劣性单侧 U95 判定（需负责人冻结 margin 后才可判定 PASS/FAIL）；
5. 事件级评价（Recall/Precision/延迟，禁止 point-adjust）；
6. 结果、失败项与负对照如实报告，包括 H2 不成立的情况。

## 4. 申请前必须由负责人完成的事项

| 事项 | 负责人动作 |
|---|---|
| FPR 非劣界 | 提供绝对 FPR 容忍度（及 burden 一致性、可选 relative/block_max），并在 Test 前冻结 |
| 正式 Test 授权 | 将 `experiment_authorisation` 改为 GRANTED（或明确书面授权） |
| final_freeze | 已决定保留；无需进一步动作 |
| ChatGPT 复审 | 对 PREREG-05/06/07 技术整改与风险披露进行独立复审 |

## 5. 风险披露摘要（必须随授权申请提交）

* B2 与 D2/D3 的相关在 SWaT/PSM/WADI 接近 1，SMAP 为负相关；B2 的独立关系价值可能在 H2-D/E
  上不成立；
* Val 无标签，训练阶段不能给出任何 AP/AUROC；
* Calib→Val 校准迁移明显（KS 0.03–0.47），FPR 在 Test 上可能偏离目标；
* 即使授权，H2 也可能失败；失败必须作为有效研究结论报告，不得修改协议。

## 6. 结论

五数据集训练覆盖、B2 风险披露、协议/数据溯源、final_freeze 指纹与事件评价接口已就绪；
**唯一阻塞正式 Test 的治理条件是负责人冻结 FPR 非劣界与正式授权**。
在两者完成前，`test_accessed` 必须保持 `false`，不得计算任何 Test 指标。
