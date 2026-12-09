# PREREG-05 H1 入口修补与实验状态

日期 2026-12-09。工作目录为 `D:/第三篇论文/P1_Multiscale_Stability`，起始提交为 `99efdbc`，开始时工作区干净。

## R1 修补与验证

- H1 正式入口只接收 Fit 数据和关系估计器。它读取并校验协议中的 10 个分块、平均块长范围、5000 次置换和种子 2027。位移下界由分块计算，正式 p 值分母为 5001。需要可调参数的测试继续使用 `evaluate_stability_testonly`。
- 单次置换的估计或评分抛出异常、或统计量为非有限值时，记录从 1 起算的置换序号、原因和消息，然后完成其余置换。存在失败时返回 `NOT_IDENTIFIABLE`，p 值和效应量为空。观测统计量非有限时直接返回 `NOT_IDENTIFIABLE`。
- YAML 的研究阶段和 H1 模块说明已同步到 PREREG-05，协议版本仍为 `p1-nrs-prereg-v1.3.0`。本次 revision hash 为 `ea2a57f397c72a48b46d0695a7439dd4524d1a175b8aeb5afe3c9628918bf701`，前次记录见原验收报告。
- 完整 pytest 共 358 项通过，1 项因 CUDA 可用而跳过 CPU 回退测试。故障注入在合成输入上确认全部 5000 次置换均被尝试，其中 4998 次有效、2 次失败，失败记录完整且 p 值为空。协议检查 103/103，语义审计 30/30。

## R2 授权与训练准备

| 检查 | 结果 |
|---|---|
| 环境 | Python 3.9.13，11 项项目直接依赖与记录吻合。PyTorch 2.7.0.dev20250227+cu128 在 RTX 5080 上成功执行 CUDA 运算。共享环境的 `pip check` 报告 TSB-AD、Spyder、Numba 等包存在依赖问题。 |
| 数据准备 | MSL、SMAP、PSM、SWaT、WADI 的协议目录及训练、测试、标签文件均存在，五个数据集均有已存指纹记录。本轮检查文件存在性和指纹记录。 |
| 接口准备 | 核对既定 A1/A2/A_cap/B1/B2/C1/C2/D/E 组定义。评分、关系负对照、容量匹配、Seed 完整性和运行记录接口的 60 项合成数据测试通过。 |
| 正式实验 | `NOT_GRANTED`，授权守卫拒绝执行，正式运行记录为 0。 |
| G18 | `BLOCKED_PENDING_OWNER_DECISION`，FPR 非劣界为 `null`。 |
| 协议封印 | `DEFERRED_PENDING_REVIEW`。 |
| 外部冻结清单 | `final_freeze.json` 的处理状态为 `OPEN_EXTERNAL`。 |

## R3 交付记录

本轮交付代码、协议校验与回归证据。正式训练、原始评分、模型检查点、实验统计和复算报告均待实验授权。本轮保留了已有的训练产物和历次报告。

- [本轮协议验证 JSON](../results/preregistration/protocol_validation_v1_3_h1_lock.json)
- [本轮回归验收 JSON](../results/preregistration/preregistration_acceptance_v1_3_h1_lock.json)
- [前次 PREREG-05 验收报告](PREREG_05_ACCEPTANCE_PATCH_REPORT.md)
