# PREREG-07 SMAP / WADI 数据恢复与核验（DATA RECOVERY）

**阶段：** P1-NRS-PREREG-07 · W1
**原则：** 只使用本地已有原始文件；不下载、不替换版本、不修改官方边界、不使用 Test 训练
**证据：** `results/prereg07/data_recovery.json`、`results/prereg07/data_fingerprints.json`
**日期：** 2026-12-09

---

## 1. 数据来源

P1 原始数据根目录为 `D:/第三篇论文/data/raw`（`src/data/specs.py::RAW_ROOT` 默认值）。
SMAP、WADI 的官方原始文件在父工作区中已存在：

| 数据集 | 训练文件 | 测试文件 | 标签 |
|---|---|---|---|
| SMAP | `data/raw/smap/train.csv` | `data/raw/smap/test.csv` | `data/raw/smap/test_label.csv`（独立文件） |
| WADI | `data/raw/wadi_official/WADI/WADI_train.csv` | `data/raw/wadi_official/WADI/WADI_test.csv` | **内嵌于官方 test CSV 的 `label` 列** |

本轮只读取这些本地文件，未重新下载、未使用网络替代版本。

## 2. P1 数据适配层（最小修改）

原 `src/data/specs.py` 只注册了 SWaT/PSM/MSL。本轮新增：

* `DatasetSpec.timestamp_column`：读取特征前删除时间戳列（WADI 的 `datetime`）；
* `DatasetSpec.label_in_test_column`：标签内嵌在官方 test CSV 时，从该列提取标签并从特征中删除；
* `DatasetSpec.drop_columns`：预留的额外非特征列；
* `src/data/raw_io.py`：在列结构校验前删除辅助列；WADI 标签从 test CSV 提取并检查二元性；
* 新增 SMAP、WADI 规格（列数、列名模式、行数、warmup=0、provenance）。

预处理仍复用 P1 冻结实现 `src/data/dataset.py::prepare_dataset`：
因果前向填充 → Fit-only z-score 标准化 → 60/20/20 Fit/Val/Calib 切分（与 SWaT/PSM/MSL 完全相同），
Test 仅做格式转换并保持隔离。**未修改**任何切分比例或预处理定义。

## 3. 身份与完整性核验

| 检查 | SMAP | WADI |
|---|---|---|
| 变量数 | 25 | 127 |
| 训练行数 | 135,183 | 784,571 |
| 测试行数 | 427,617 | 172,803 |
| 标签长度 = 测试行数 | 是（427617） | 是（172803） |
| 标签二元 | 是 | 是 |
| 正样本数 / 比例 | 54,696 / 12.79% | 9,977 / 5.77% |
| 训练 NaN | 0 | 3,138,318（缺失传感器单元，保留后按冻结规则因果填充） |
| 训练 Inf | 0 | 0 |
| 训练常数变量 | 1 个（index 16） | 30 个 |
| 测试 NaN | 0 | 691,458 |
| 测试常数变量 | 0 | 26 个 |
| 训练 absmax | 1.0 | 8293.78 |
| 测试 absmax | 1.0 | 8279.10 |
| 列顺序 train=test | 是 | 是 |
| 重复行抽样 | 无重复（数据量小，完整去重） | 未做完整去重（1.7×10⁵ 行 ×127 列；原始文件身份由 SHA-256 与 canonical 交叉确认） |

## 4. 指纹与 canonical 交叉核对

原始文件 SHA-256（完整值见 `data_fingerprints.json`）：

| 数据集 | train | test | label |
|---|---|---|---|
| SMAP | `1ff08761…d533` | `6e9afc43…b492` | `a7d9d6e5…6dd6` |
| WADI | `a278ae88…5120` | `f005cb4f…96a6` | 内嵌（无独立文件） |

与父工作区已存在的 canonical 元数据（`D:/第三篇论文/data/canonical/{smap,wadi}/meta.json`）
交叉核对：

| 检查 | SMAP | WADI |
|---|---|---|
| 原始 train SHA-256 匹配 | **是** | **是** |
| 原始 test SHA-256 匹配 | **是** | **是** |
| 原始 label SHA-256 匹配 | **是** | canonical 中为 null（内嵌） |
| 标签值逐元素比较 | **0 差异**（427,617 项） | **0 差异**（172,803 项） |
| 行数/列数匹配 canonical | 是 | 是 |
| 正样本计数匹配 canonical | 是（54,696） | 是（9,977） |

WADI 的标签列在官方 test CSV 中；canonical `label_sha256` 为 null，因此以**逐元素标签比较**
代替哈希比较，结果为 0 差异（记录于 `data_recovery.json` 的 `label_values_match`）。

## 5. 处理后的 P1 数组

| 数据集 | Fit | Val | Calib | Test | 处理文件 SHA-256 | 大小 |
|---|---:|---:|---:|---:|---|---:|
| SMAP | 81,110 | 27,037 | 27,036 | 427,617 | `7c70af77…` | 642,030 B |
| WADI | 470,743 | 156,914 | 156,914 | 172,803 | `f04aa452…` | 22,583,893 B |

`data_fingerprints.json` 同时记录 raw CSV 哈希、processed npz 哈希、大小与各 split 行数；
每个 split 数组的 SHA-256 记录在 `data_recovery.json` 中。

## 6. 与 W1/W1.7 审计记录的交叉核对

* P1 的 W1/W1.7 审计只覆盖 SWaT/PSM/MSL；SMAP/WADI 的独立权威记录是父工作区 canonical
  元数据（来自同为本地数据处理的 TSAD 基准项目）；
* 本轮以 canonical 元数据作为第三方交叉核对源，原始 CSV 哈希与行数全部一致；
* 未使用其他项目中未经指纹确认的数据：上述核对正是为了确认该 canonical 记录与 P1 读取的
  原始文件是同一份数据。

## 7. 结论

SMAP、WADI 本地恢复成功，身份、指纹、切分、标签对齐、缺失/常数/数值检查全部通过，
且与父工作区 canonical 记录一致。**W1 PASS**，允许进入 W2 训练。
