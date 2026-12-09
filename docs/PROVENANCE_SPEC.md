# 实验溯源规范（PROVENANCE SPEC）

**版本：** `p1-prov-spec-v1.0`
**绑定：** `configs/protocol/paper1_prereg_v1.yaml`（`p1-nrs-prereg-v1.0.0`）
**实现：** `src/protocol.py`、`src/provenance.py`
**校验：** `scripts/validate_protocol.py`、`scripts/validate_data.py`
**状态：** 冻结（随预注册生效；正式实验尚未授权）

本规范定义**每一次正式运行必须携带的元数据、其计算方式、拒绝规则与核验流程**。目标是消除 W1.7-R5
发现的两类缺陷：协议版本无法从运行记录核验、运行记录缺少数据指纹与代码提交。

---

## 1. 协议真源与哈希

| 项目 | 规定 |
|---|---|
| 真源文件 | `configs/protocol/paper1_prereg_v1.yaml` |
| 单一读取者 | `src/protocol.py`（其他代码不得自行解析 YAML） |
| `protocol_version` | 语义化版本字符串；任何内容变更必须递增 |
| `protocol_hash` 计算 | 对该文档的 canonical JSON（`json.dumps(sort_keys=True, separators=(",",":"))`）取 SHA-256，**计算前把 `protocol.protocol_hash` 置为 null**（自引用屏蔽） |
| 封印文件 | `configs/protocol/paper1_prereg_v1.sealed.sha256`，内容为上述哈希的十六进制串 |
| 封印命令 | `python scripts/validate_protocol.py --seal` |
| 校验行为 | `src.protocol.load_protocol(verify=True)`：字段缺失、哈希不符、sidecar 不符 → 抛 `ProtocolError` |
| 变更流程 | 递增版本 → 重新封印 → 在预注册文档"偏离记录"中登记 → 旧版本结果不得与新版本静默合并 |

**被弃用的做法：** 全量基线项目的 `configs/protocol/eval.yaml` 从未被任何代码读取、其哈希也从未写入运行
记录（W1.7-R5）。本项目**不得**沿用该模式；预注册协议必须由代码读取、由哈希封印、由运行记录引用。

---

## 2. 数据指纹（data_fingerprint）

| 项目 | 规定 |
|---|---|
| 数据单位 | 每个数据集的 canonical 数组：`train.npy`、`test.npy`、`test_label.npy` |
| 数组指纹 | 对 `(dtype, shape, C-order bytes)` 取 SHA-256（`src/provenance.dataset_fingerprint` 所用方法） |
| 切分指纹 | Fit / Calibration / Test 的行边界（`start`, `stop`, `rows`）与切分规则文本 |
| 数据集指纹 | 对 `{dataset, train_array_sha256, test_array_sha256, test_label_array_sha256, split, protocol}` 的 canonical JSON 取 SHA-256 |
| 记录清单 | `results/preregistration/data_fingerprints.json`（由 `scripts/build_data_fingerprints.py` 生成） |
| 采集时机 | 预注册阶段一次；正式实验前必须复核一次（`scripts/validate_data.py`） |
| 不一致处理 | 指纹不一致 → **拒绝运行**，按 `docs/PAPER1_EXPERIMENT_PREREGISTRATION.md` 的偏离流程处理 |

**禁止**把"文件路径"当作数据指纹；路径相同不代表内容相同。

---

## 3. 运行记录（run record）

### 3.1 必需字段（缺一不可，缺失即拒绝标记为 completed）

| 字段 | 计算/来源 |
|---|---|
| `protocol_version` | 协议文档 `protocol.protocol_version` |
| `protocol_hash` | §1 计算的哈希 |
| `git_commit` | 运行开始时 `git rev-parse HEAD` |
| `data_fingerprint` | §2 的数据集指纹 |
| `config_hash` | 该次运行完整配置（YAML 解析后的 dict）canonical JSON 的 SHA-256 前 16 位 |
| `seed` | 整数随机种子（确定性方法固定 42） |
| `dataset` | 数据集名 |
| `split_id` | 切分标识（本项目固定 `FB_v1.1_90_10`） |
| `fit_rows`、`calibration_rows`、`test_rows` | 实际使用行数（由切分边界计算，非估计） |
| `device` | `cuda` 或 `cpu`（本阶段正式训练必须为 `cuda`） |
| `torch_version`、`cuda_version` | 运行时读取 |
| `started_utc`、`finished_utc` | UTC ISO-8601 |
| `status` | `running` / `completed` / `failed`（`failed` 必须附 `failure_reason`） |

### 3.2 建议字段

`model_version`、`model_weight_sha256`、`score_file_sha256`、`failure_reason`、
`protocol_yaml_sha256`、`extra`（任意补充信息）。

### 3.3 拒绝规则

`src.provenance.validate_record` 返回问题列表；`write_record(..., require_complete=True)` 在存在问题时
抛 `IncompleteRecordError`。**任何脚本不得绕过该检查把运行标记为 completed。**

### 3.4 记录位置与格式

| 项目 | 规定 |
|---|---|
| 单次记录 | `results/runs/<run_id>.json`（原子写入：临时文件 + `os.replace`） |
| 追加账本 | `results/runs/ledger.jsonl`（append-only，永不覆盖） |
| 重复检测 | 账本按 `(protocol_hash, dataset, config_hash, seed)` 判重；重复执行必须显式 `allow_duplicate=True` 并在 `extra` 说明 |
| 结果文件 | 原始分数/指标文件一经写入不得静默覆盖；重算必须写入新的 `run_id` |

---

## 4. 与任务书要求的字段对照

| 任务书要求 | 本规范落点 |
|---|---|
| `protocol_version` / `protocol_hash` | §1、§3.1 |
| `git_commit` / `data_fingerprint` / `config_hash` / `seed` | §1–§3 |
| 模型版本、开始/结束时间、设备、PyTorch/CUDA、数据集名、切分标识、Fit/Calibration/Test 样本数 | §3.1–§3.2 |
| 模型权重哈希、原始分数文件哈希、执行状态、失败原因 | §3.2–§3.3 |
| 缺少必要字段拒绝标记为正式完成 | §3.3 |
| 协议哈希可独立验证 | §1（`validate_protocol.py`） |
| 数据指纹与运行记录一致 | §2 + `validate_data.py` |
| 同一配置重复运行可识别 | §3.4 账本判重 |
| 不同协议版本结果不得静默合并 | §1（版本递增 + 禁合并） |
| 测试集不得参与训练/调参/阈值 | 协议 `data.split_definition.forbidden_uses` + 运行记录 `split_id` |

---

## 5. 核验流程（每次正式实验前）

```powershell
python scripts\validate_protocol.py            # 字段/一致性/哈希
python scripts\validate_data.py                # 指纹/切分/标签完整性
python -m pytest tests\test_protocol.py tests\test_provenance.py -o addopts=""
```

三者全部通过，且 `governance.experiment_authorisation == "GRANTED"`，才允许运行正式实验。
本阶段（预注册）该字段为 `NOT_GRANTED`，`src.protocol.assert_experiment_authorised` 会拒绝任何正式实验调用。

---

## 6. 未决事项

| 事项 | 状态 |
|---|---|
| 协议版本是否由 ChatGPT 批准冻结 | 待审（`FROZEN_PENDING_REVIEW`） |
| `paper1_prereg_v1.sealed.sha256` 是否在评审后重新封印 | 评审通过后执行一次 |
| 模型权重哈希采用 state_dict 级还是文件级 | 暂定文件级 `sha256_file`；正式实验前确认 |
