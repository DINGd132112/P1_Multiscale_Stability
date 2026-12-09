# PREREG-07 协议 Hash 与数据指纹溯源（PROTOCOL PROVENANCE）

**阶段：** P1-NRS-PREREG-07 · W4
**证据：** `results/prereg07/protocol_provenance.json`、`results/prereg07/data_fingerprints.json`
**日期：** 2026-12-09

---

## 1. 当前协议

| 项目 | 值 |
|---|---|
| 版本 | `p1-nrs-prereg-v1.3.0` |
| 文件 | `configs/protocol/paper1_prereg_v1.yaml` |
| 文件 SHA-256 | `d1e8604da4477fdd2588a6d0692199c335118d85c489ce9b1f4d493dff921089` |
| 协议 Hash（规范化 JSON） | `ea2a57f397c72a48b46d0695a7439dd4524d1a175b8aeb5afe3c9628918bf701` |
| 校验 | `load_protocol(verify=True)` 通过；`validate_protocol.py` 通过 |
| Git HEAD（生成时） | `5aa4624` |

## 2. 协议 Hash 历史（Git 实证，全部“声明=独立复算”）

| 提交 | 协议版本 | 声明 Hash | 独立复算 | 说明 |
|---|---|---|---|---|
| `15fa498` | v1.3.0 | `ea2a57f3…` | 一致 | **H1 输入锁定**提交（0f0497d 的父提交），当前生效 |
| `57dfbd7` | v1.3.0 | `1a877df9…` | 一致 | PREREG-05 Acceptance Patch 的代码提交 |
| `a545c14` | v1.3.0 | `62bdf4c2…` | 一致 | PREREG-04 修订提交 |
| `bc6e3c4` | v1.2.0 | `6ac5c0fe…` | 一致 | PREREG-03 |
| `2a21241` | v1.1.0 | `574df167…` | 一致 | PREREG-02 |
| `fdc78c67` | v1.0.0 | `c088ae42…` | 一致 | PREREG-01 |

**结论：** `1a877df9…` 与 `ea2a57f3…` 都真实存在，但它们指向**不同内容**：
`15fa498` 在 PREREG-05 提交之后追加了 H1 输入锁定（协议字段变化），因此当前仓库协议 Hash 为
`ea2a57f3…`。PREREG-05 报告引用 `1a877df9…` 是其完成时的历史事实，不修改历史记录；
本轮所有新运行以当前 `ea2a57f3…` 为准。

## 3. 运行记录与协议 Hash 的对应

| 运行 | 数据集 | protocol_hash | 是否等于当前 | git_commit（运行时代码） |
|---|---|---|---|---|
| `prereg06_swat_w128…745523_0002` | SWaT | `ea2a57f3…` | 是 | `0f0497d` |
| `prereg06_psm_w128…801016_0001` | PSM | `ea2a57f3…` | 是 | `0f0497d` |
| `prereg06_msl_w128…237850_0000` | MSL | `ea2a57f3…` | 是 | `0f0497d` |
| `prereg06_smap_w128…111514_0000` | SMAP | `ea2a57f3…` | 是 | `5aa4624` |
| `prereg06_wadi_w128…858540_0000` | WADI | `ea2a57f3…` | 是 | `5aa4624` |

运行记录中的 `config_hash` 是 **training scope 配置文件** 的哈希（PREREG-06 期间为
`86f19d79…`，PREREG-07 更新 scope 后新增 SMAP/WADI 运行为 `6596e6ce…`），不是协议 Hash；
两者在 run.json 中分别记录，不混淆。

## 4. 数据指纹

`data_fingerprints.json` 记录五个数据集的原始 CSV SHA-256、原始文件大小、P1 processed npz
SHA-256/大小，以及 npz 内的预处理与切分元数据。

| 数据集 | raw train SHA-256（前 16） | processed npz SHA-256（前 16） | processed 大小 |
|---|---|---|---:|
| SWaT | 见文件 | `7441238999d3…` | 见文件 |
| PSM | 见文件 | `14b08db307af…` | 见文件 |
| MSL | 见文件 | `3c310441e0cd…` | 见文件 |
| SMAP | `1ff0876185e9a046` | `7c70af7783adf6b8` | 642,030 B |
| WADI | `a278ae880b115f4e` | `f04aa452d3baeea8` | 22,583,893 B |

完整 SHA-256、大小、路径与 split 行数见 JSON。SMAP/WADI 的原始哈希与父工作区 canonical
元数据一致（W1 已核验；WADI 标签为内嵌列，逐元素比较 0 差异）。

## 5. 必需字段核查

五个 run.json 均包含：`protocol_version`、`protocol_hash`、`git_commit`、`data_fingerprint`、
`config_hash`、`seed`、`dataset`、`experiment_group`、`run_id`、`device`、`test_accessed`。
缺少任一字段的运行不得进入正式汇总（验收脚本 G75/G82 检查）。

## 6. 结论

协议 Hash、Git 历史、运行记录与数据指纹之间的对应关系已建立；历史 Hash 与当前 Hash 的差异
来源已定位（H1 输入锁定提交），未改写任何历史记录，未伪造运行使用当前协议。
