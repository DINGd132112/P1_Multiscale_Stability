# A_cap 容量匹配审计（CAPACITY MATCHING AUDIT）

**编号：** R5 交付物 · `docs/CAPACITY_MATCHING_AUDIT.md`
**阶段：** P1-NRS-PREREG-05 Acceptance Patch（协议 v1.3.0）
**状态：** 静态审计完成；wall-clock 数值标记为待授权实验
**日期：** 2026-12-09

---

## 1. 原始问题

v1.1.0 仅写 "A2 widened to match B2 parameter count within ±10%"。但 B2 的候选估计器包括
Pearson/Spearman/偏相关/Ridge-VAR，它们的参数量、统计自由度、计算复杂度并不等价；
对 Pearson 相关矩阵来说"可训练参数"为零，强行为它匹配参数量等于制造虚假模型。

---

## 2. 四个必须分开的维度（v1.2 冻结）

| 维度 | 定义 | B2（关系估计器） | A2（单变量 ridge AR） | A_cap（匹配单变量） |
|---|---|---|---|---|
| 可训练参数量 | 真正存在的模型参数 | Pearson/Spearman/偏相关/Winsorized = **0**；Ridge-VAR = `p²L + p` | `p × L`（每变量 L 个系数） | 通过增加 L/特征扩宽至目标 |
| 有效自由度 | 估计器统计复杂度 | 相关类 `p(p−1)/2`；Ridge-VAR 系数数（上界） | `p × L` | 调整 L 使自由度匹配 |
| 计算预算 | 关系估计次数、窗口、CPU/GPU 时间 | `n_windows` 次关系矩阵估计 × 窗口 | 每变量一次闭式求解 | 同量级；记录实际耗时 |
| 输入信息 | 变量数、历史窗口、观测数 | 全部变量、窗口 W=128 | 全部变量可见但只建模目标 | 与 A2 相同 |

**禁止**把四者合并成一个"模型容量"数字。审计输出：`src/relationships/capacity.py`。

---

## 3. 匹配判定规则

1. 若 B2 有可训练参数（Ridge-VAR）：
   * 参数量目标 = B2 参数量 ±10%；
   * A_cap 通过增大 L 或特征扩宽实现；
   * 若无法进入 ±10% → `H2-CAP = NOT_IDENTIFIABLE`。
2. 若 B2 为闭式估计器（Pearson/Spearman/Partial/Winsorized）：
   * 不做参数匹配（0 参数无法"匹配"）；
   * 改为匹配**有效自由度 + 计算预算 + 输入信息**；
   * 明确声明：**不能排除估计器族差异**；`H2-CAP` 的解释范围相应收窄。
3. 若任何维度无法建立合理匹配 → `H2-CAP = NOT_IDENTIFIABLE`，不得包装成已排除。

---

## 4. 本阶段可给出的数值（静态/解析）

| 项目 | B2 | A2 | A_cap |
|---|---|---|---|
| 参数量（p=10, L=16） | Pearson 类：0；Ridge-VAR：10×10×16+10 = 1610 | 10×16 = 160 | 依匹配目标而定 |
| 有效自由度（p=10） | Pearson 类：45；Ridge-VAR：1610（上界） | 160 | 通过 L 调整 |
| 关系估计次数 | `n_windows` | 每变量一次 | 同量级 |
| 输入信息 | 全变量 + W=128 | 全变量可见、仅建模自身 | 同 A2 |
| wall-clock | **PENDING_AUTHORISED_EXPERIMENT** | 同左 | 同左 |

**说明：** 本轮禁止正式训练/正式数据推理，因此不填报任何实测耗时或内存；只给出解析计数。
任何需要正式数据运行才能得到的容量数值，必须标记 `PENDING_AUTHORISED_EXPERIMENT`。

---

## 5. A_cap 的科学定位与限制

* A_cap 用于检验"B2 的增益是否可能仅由容量解释"；
* **A_cap 不能证明已排除所有计算复杂度、统计自由度和估计器差异**；
* 对闭式关系估计器，H2-CAP 只能支持"在自由度/计算/输入匹配下仍成立"这一较弱结论；
* 若 B2 使用 Ridge-VAR（有参数），则要求参数量 ±10% 匹配，否则 H2-CAP 不可识别。

---

## 6. 代码与测试

* `src/relationships/capacity.py`：参数计数、有效自由度、计算代理、输入信息、匹配判定；
* 协议：`research.groups_capacity.dimensions`、`matching_rule`、`a_cap_not_identifiable_rule`、
  `prohibition`（禁止虚构参数）；
* 测试：`tests/test_noninferiority_capacity.py`（计数、profile、闭式估计器判定、Ridge-VAR 需扩宽）；
* 正式实验前，需在运行记录中登记每组实际参数量/自由度/耗时/内存。

## 7. 未解决限制

1. wall-clock 与内存需要授权实验才能测量；
2. 闭式估计器与参数化模型之间的"容量"不可完全等价，只能声明匹配了哪些维度；
3. 若未来 B2 改为可训练深度模型，必须重新预注册容量匹配规则。
