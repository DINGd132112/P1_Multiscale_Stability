# W1.1/W1.2 — Local dataset inventory and version confirmation

Generated from an actual recursive scan of the local data roots (no assumptions about
directory layout). Every file was hashed with SHA-256 and attributed by content.

## 1. Scan roots

| path | exists | role |
|---|---|---|
| `D:\第三篇论文\data\data\raw` | False | named by execution order |
| `D:\第三篇论文\data\data\processed` | False | named by execution order |
| `D:\第三篇论文\data` | True | actual scan root |

- files scanned: **155**
- total size: **4.811 GB**
- formats: {'json': 38, 'npy': 33, 'none': 2, 'csv': 81, 'py': 1}
- duplicate content groups: **2**

### Duplicate copies found

| sha256 (prefix) | copies |
|---|---|
| `aeb7e0319433be99` | `D:/第三篇论文/data/canonical/swat/train.npy`<br>`D:/第三篇论文/data/processed/swat/swat/train.npy` |
| `7eb70257593da06f` | `D:/第三篇论文/data/processed/.gitkeep`<br>`D:/第三篇论文/data/raw/.gitkeep` |

## 2. Files per target dataset

| dataset | files | raw | processed/derived |
|---|---|---|---|
| SWaT | 10 | 3 | 7 |
| PSM | 9 | 3 | 6 |
| MSL | 9 | 3 | 6 |

Raw files (authoritative inputs; opened read-only):

- `data/raw/swat/test.csv`
- `data/raw/swat/test_label.csv`
- `data/raw/swat/train.csv`
- `data/raw/psm/test.csv`
- `data/raw/psm/test_label.csv`
- `data/raw/psm/train.csv`
- `data/raw/msl/test.csv`
- `data/raw/msl/test_label.csv`
- `data/raw/msl/train.csv`

## 3. Version confirmation

| dataset | status | vars | train rows | test rows | SHA-256 recorded | version ambiguity |
|---|---|---|---|---|---|---|
| SWaT | **CONFIRMED** | 51 | 495000 | 449919 | yes | none — one raw copy per dataset |
| PSM | **CONFIRMED** | 25 | 132481 | 87841 | yes | none — one raw copy per dataset |
| MSL | **CONFIRMED** | 55 | 58317 | 73729 | yes | none — one raw copy per dataset |

### Identity checks (content-based, not filename-based)

**SWaT** — provenance: iTrust Secure Water Treatment testbed (SUTD, Singapore); 51 physical sensor/actuator tags; distributed as train/test CSV without timestamps

| check | expected | actual | ok |
|---|---|---|---|
| train_rows == 495000 | 495000 | 495000 | True |
| test_rows == 449919 | 449919 | 449919 | True |
| n_features == 51 | 51 | 51 | True |

**PSM** — provenance: eBay pooled server metrics (PSM, as used in TSAD literature); 25 anonymised feature_0..feature_24 columns; distributed as train/test CSV without timestamps

| check | expected | actual | ok |
|---|---|---|---|
| train_rows == 132481 | 132481 | 132481 | True |
| test_rows == 87841 | 87841 | 87841 | True |
| n_features == 25 | 25 | 25 | True |

**MSL** — provenance: NASA Mars Science Laboratory telemetry distributed via the Telemanom release; 55 anonymised col_0..col_54 columns; distributed as train/test CSV without timestamps

| check | expected | actual | ok |
|---|---|---|---|
| train_rows == 58317 | 58317 | 58317 | True |
| test_rows == 73729 | 73729 | 73729 | True |
| n_features == 55 | 55 | 55 | True |

## 4. Timestamps

None of the three distributed CSV copies contains a timestamp column. Therefore:

- duplicate timestamps, out-of-order timestamps and cross-file continuity are **NOT_EVALUABLE**;
- the sampling interval is **documented but not measured**;
- all duration statements in this project are inferred and are labelled as such.

| dataset | documented interval | duration inferred | verified from data |
|---|---|---|---|
| SWaT | 1 s | 5.729 d | False |
| PSM | 60 s | 92.001 d | False |
| MSL | 60 s | 40.498 d | False |
