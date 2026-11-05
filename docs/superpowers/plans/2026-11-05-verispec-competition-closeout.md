# VeriSpec 竞赛收尾改进方案（2026-11-05 起）

> 本文件是收尾阶段唯一推进依据。所有“已完成/未完成”以本文件勾选状态 + 可重跑命令为准，不以口头描述为准。
>
> 关联：[EVAL.md](../../EVAL.md)、[ASSURANCE 设计](../../adr/0006-verifiability-first.md)、
> [第二域迁移](../../adr/0008-second-domain-as-migration-proof.md)、
> [VeriSpec 技术方案](../../proposal/VeriSpec-技术方案.md)。

## 一、目标与边界

在不扩大到“完整协议验证”的前提下，把项目从：

> 单个 `cellBarredNTN` 语义规则的可行性演示

升级为：

> 能编译取值语义、字段层级和时序依赖三类规范约束，并交付保证边界与反例的测试意图编译器。

必须同时补齐三项证据：

- **创新通用性**：证明不是单字段硬编码；
- **实用性证据**：证明能减少工程师定位和修正时间；
- **外部可信度**：至少完成一次独立盲审。

固定定位（对外统一表述）：

> VeriSpec 是进入 TTCN-3 和协议仿真之前的规范一致性编译与质量门禁。

明确不做：完整协议状态机、定时器语义、TTCN-3 可执行性、全量 ASN.1 编解码。

---

## 二、三项核心改进

### 改进一：R5 层级归属校验

当前符号表只判断“字段存在”，不能判断“字段出现在哪一层”。首批覆盖三个真实缺陷：

1. `ue-Identity` 必须位于 `PagingRecord`，不能作为 `Paging` 顶层 IE。
2. `ntn-Config` 属于 `SIB19`，不能放入 NR `SIB1`。
3. `freqBandIndicatorNR` 属于 `SIB1`/`SIB4` 的 `frequencyBandList` 结构，不能直接作为 `SIB4` 顶层 IE。

输出示例：

```text
已证伪：字段存在，但层级归属错误

声明路径：
Paging.ue-Identity

规范允许路径：
Paging.pagingRecordList[].PagingRecord.ue-Identity

反例：
若 ue-Identity 位于 Paging 顶层，生成的结构无法映射到 TS 38.331 ASN.1。
```

验收：

- [ ] 至少构造 4 个层级错误样本，全部检出。
- [ ] 至少 2 个合法嵌套控制样本，零误报。
- [ ] 错误信息同时给出“声明路径、允许路径、反例”。
- [ ] 无法判定层级时返回“证据不足”，不得默认通过。

### 改进二：R6 依赖与顺序校验

覆盖“每个消息和字段都合法，但整体测试流程仍然错误”的问题。只做两个确定性切片。

**R6-A 前置顺序**（首批）：

- `Paging` before `SIB25`
- `Paging` before `SIB4`

**R6-B 必要内容依赖**（首批）：

- 测试目的明确涉及小区重选时，生成结果必须包含对应消息或字段集合。
- 缺少证据时返回“证据不足”，不得判错，也不得默认通过。

输出示例：

```text
生成流程：SIB25 → Paging
规范约束：Paging → SIB25
                ↑ 顺序冲突
```

验收：

- [ ] 至少 4 个顺序/依赖错误样本全部检出。
- [ ] 至少 2 个合法控制样本零误报。
- [ ] “证据不足”与“已证伪”分开返回。
- [ ] 同一 `st` 内的并行步骤不算顺序冲突。

### 改进三：语义规则数据驱动

新增规则优先通过约束文件配置，不修改校验器主流程。统一最小 JSON 格式：

```json
{
  "id": "NTN-CELL-BARRED-001",
  "family": "value_behavior",
  "scope": { "case": "6.7.1.3", "field": "cellBarredNTN" },
  "when": { "value": "barred" },
  "assert": { "expected_behavior": "no_camping" },
  "source": { "spec": "TS 38.523-1", "clause": "6.7.1.3" },
  "unverified": ["timer_behavior", "complete_protocol_sequence"]
}
```

三类约束：

| family | 含义 | 对应规则 |
|---|---|---|
| `value_behavior` | 取值与预期行为一致 | R4（现有实现保留，后续迁移） |
| `field_hierarchy` | 字段必须位于正确消息和嵌套路径 | R5（新增） |
| `ordering_dependency` | 事件顺序与必要依赖 | R6（新增） |

验收：

- [ ] 新增规则优先改约束文件，不改校验器主流程。
- [ ] 每条规则记录规范条款、适用范围、未验证边界。
- [ ] 约束无法适用时返回“证据不足”。

---

## 三、评测体系

### 1. 三层数据集

| 数据集 | 用途 | 规模 | 位置 |
|---|---|---|---|
| 开发集 | 编写规则和单元测试 | 每类 4 缺陷 + 2 控制 | `data/semantic_set/dev/` |
| 冻结留出集 | 防止按答案调规则 | 每类至少 3 样本 | `data/semantic_set/holdout/` |
| 外部盲审集 | 验证真实工程价值 | 10–20 个独立标注样本 | `data/semantic_set/external/` |

开发集与留出集物理分开。留出集在规则实现前冻结；运行后不得修改答案迁就结果。
若本轮无法做到“实现前冻结”，必须在报告中如实标注，不得声称预注册。

### 2. 指标

不再只报告“通过多少用例”，改为：

- 缺陷检出率；
- 控制样本误报率；
- 范围内检出率；
- 证据不足召回情况；
- 人工独立定位耗时；
- 使用 VeriSpec 后的修正耗时；
- 评审者是否误认为“完整协议已经验证”。

### 3. 最低验收门槛

内部确定性样本：

- 三类语义缺陷合计至少 12 个；
- 预期缺陷检出率 100%；
- 控制样本至少 6 个；
- 控制样本误报率 0%。

外部盲审：

- 至少 1 名通信测试工程师，目标 3 名；
- 范围内错误检出率不低于 80%；
- 不出现“评审者误认为完整协议已验证”的严重误导；
- 至少完成一次从错误定位到修正再校验的完整任务。
- 外部结果不理想也要保留并披露，不能只选择成功样本。

---

## 四、产品界面

### Case 页面固定四块

1. **主结论**：范围内已验证 / 已证伪 / 证据不足。
2. **已检查**：具体规则、规范来源、检查结果。
3. **冲突反例**：错误声明、正确约束、最小反例。
4. **仍未验证**：时序、定时器、完整流程等边界。

R5/R6 用路径或时间线表达：

```text
生成流程：SIB25 → Paging
规范约束：Paging → SIB25
                ↑ 顺序冲突
```

### Eval 页面按规则族展示

| 规则族 | 缺陷数 | 检出 | 控制样本 | 误报 |
|---|---|---|---|---|
| 取值—行为 | 4 | 4 | 2 | 0 |
| 层级归属 | 4 | 4 | 2 | 0 |
| 顺序依赖 | 4 | 4 | 2 | 0 |

不得只显示一个合并后的高分。

---

## 五、竞赛表达

最终只保留三个创新点：

1. **规范约束编译**：把 3GPP 自然语言条款编译为可执行的取值、层级和时序约束，而不是只让大模型仿写测试步骤。
2. **模型与裁决器分离**：模型只能生成和修正，不能修改裁决规则，也不能自证正确。
3. **保证边界随结果交付**：每次结论同时给出已检查项、冲突反例和未验证内容，避免局部无报错被包装成整体合规。

结束语：

> 我们不承诺模型永远正确，而是让它的每个结论都可检查、可证伪、有边界。

---

## 六、90 秒演示脚本

| 时间 | 内容 | 要点 |
|---|---|---|
| 0–15s | 展示问题 | 打开结构合法但语义写反的测试意图：`cellBarredNTN = barred`，`Expected: UE camps on the cell`；说明 JSON Schema 与字段存在性检查都会通过 |
| 15–40s | 展示证伪 | 运行 VeriSpec → “已证伪：barred 与 camps on the cell 冲突；反例：barred 应禁止驻留” |
| 40–60s | 展示通用性 | 切换两个错误：Paging 的 `ue-Identity` 层级错误；Paging 与 SIB25 顺序错误；强调三类不同约束 |
| 60–75s | 展示修正闭环 | 一键修正并重新校验 → “范围内已验证” |
| 75–90s | 展示边界 | 页面仍显示“仍未验证：完整协议时序 / 定时与超时 / TTCN-3 可执行性” |

---

## 七、五天实施顺序（含仓库落点）

### 第 1 天：冻结范围与样本

- [x] 确定三类规则定义（见 `tools/rules/`）。
- [x] 冻结开发集与留出集（`data/semantic_set/dev|holdout`）。
- [x] 固定竞赛宣称边界（本文件“一、目标与边界”）。
- [x] 产出 12 个缺陷样本 + 6 个控制样本（开发集：R4/R5/R6 各 4 缺陷 + 2 控制）。

### 第 2 天：完成 R5

- [x] 符号表保留嵌套路径（以 `tools/rules/hierarchy.json` 的 `allowed_paths` 为准，IR 用 `path` 字段声明层级）。
- [x] 实现层级归属校验（`tools/constraints.py`）。
- [x] 生成路径反例（detail 同时给出声明路径、允许路径、反例）。
- [x] 完成对应单元测试（`tests/test_constraints.py`）。

### 第 3 天：完成 R6

- [x] 实现最小顺序和依赖约束。
- [x] 区分“已证伪”和“证据不足”。
- [x] 完成顺序时间线输出与测试。

### 第 4 天：产品与评测闭环

- [x] Case 页面：`assurance` 已通用渲染 R5/R6 的 checked/unverified/conflicts（无需改前端结构）。
- [x] Eval 页面：按规则族展示 dev/holdout 分表（`webapp/views/EvalView.tsx`）。
- [x] 运行开发集、留出集、两域回归。
- [x] 更新竞赛方案中的指标和架构图（markdown + DOCX/PDF 已重建，14 页）。
- [x] 录制 90 秒演示初稿脚本（`docs/DEMO-90S.md`；实拍待录）。

### 第 5 天：外部盲审与材料冻结

- [ ] 按现有任务单完成至少一次 20 分钟盲审。
- [ ] 记录原始耗时、失败点和经确认评价。
- [ ] 修正文案中可能造成过度承诺的部分。
- [ ] 冻结 DOCX、PDF、演示视频和评测报告。

---

## 八、当前实现落点

| 能力 | 现状 | 目标 |
|---|---|---|
| R1 消息存在性 | `tools/validate.py` | 保留 |
| R2 字段归属 | `tools/validate.py` | 保留 |
| R3 TP 引用 | `tools/validate.py` | 保留 |
| R4 取值—行为 | `tools/semantic.py` + `tools/rules/value_behavior.json` | 已规则文件化 |
| R5 层级归属 | `tools/constraints.py` + `tools/rules/hierarchy.json` | 已完成 |
| R6 顺序/依赖 | `tools/constraints.py` + `tools/rules/ordering.json` | 已完成 |
| 保证边界 | `tools/assurance.py`（R1–R6，三态） | 已完成 |
| 评测 | `tools/semantic_set_eval.py`（R4/R5/R6 分表） | 已完成 |

约束结果统一返回三种状态：

- `verified`：范围内已验证；
- `conflict`：已证伪，附反例；
- `insufficient`：证据不足，附缺失证据说明。

任何 `insufficient` 不得计入通过率。

---

## 九、进展记录

### 2026-11-05

已完成：

- `tools/constraints.py`：数据驱动约束引擎，支持 `field_hierarchy` / `ordering_dependency`，三态返回。
- `tools/rules/hierarchy.json`、`tools/rules/ordering.json`：R5/R6 规则文件。
- `tools/validate.py`：接入 R5/R6；`tools/stage_tools.py` 严格度扩展到 R1–R6。
- `tools/assurance.py`：checked/unverified 覆盖 R5/R6，新增整体 `insufficient` 状态。
- `tools/build_semantic_set.py` + `data/semantic_set/{dev,holdout}`：开发集 19 个样本（12 缺陷 + 6 控制 + 1 证据不足），留出集 12 个样本。
- `tools/semantic_set_eval.py`：按规则族输出检出、误报、证据不足。
- `tests/test_constraints.py`：20 项语义/约束测试通过。
- `webapp/views/EvalView.tsx`：新增三类规则族 dev/holdout 分表；缺陷规则条增加 R5/R6。
- `docs/superpowers/specs/2026-11-05-verispec-closeout-spec.md`：收尾实现规格（规则格式、三态、样本、UI、DoD）。
- `docs/DEMO-90S.md`：90 秒演示脚本。
- `docs/proposal/VeriSpec-技术方案.md` 与 `tools/build_proposal.py`：R1–R6、三类分层指标、边界同步；DOCX/PDF 已重建（14 页）。
- `tools/rules/value_behavior.json`：R4 规则文件化，统一走 `constraints.evaluate`；解析仍复用 `semantic.py`。
- `tools/blindset_new_rules.py`：R5/R6 对原真实错误集的事后诊断；原 16/19 口径不变，R6 额外覆盖 B18/B19，B17 仍未覆盖。
- `tests/test_secret_store.py`：隔离宿主 `PROXY_MANAGED` keyring 环境，全量测试可全绿。

实测：

```text
[dev]
  value_behavior       defects 4/4  controls 2 (FP 0)
  field_hierarchy      defects 4/4  controls 2 (FP 0)
  ordering_dependency  defects 4/4  controls 2 (FP 0)  insufficient 1/1
[holdout]
  value_behavior       defects 3/3  controls 1 (FP 0)
  field_hierarchy      defects 2/2  controls 1 (FP 0)  insufficient 1/1
  ordering_dependency  defects 3/3  controls 1 (FP 0)
```

两域回归：`rrc-gold violations=0`、`rrc-defects 31/31`、`ml L1=1.0`。

诚实边界：

- 留出集与开发集在同一天、同一规则实现过程中编写，**不是实现前预注册**；本轮未据此调参，但证据强度弱于真正的盲留出。对外只能表述为“独立样本”，不能称“预注册留出集”。
- R5 只判定声明了路径的 IR；只给叶子名的输入返回“证据不足”，不猜层级。
- R6 只覆盖 `Paging` 与 `SIB25`/`SIB4` 的配置切片及 `6.7.1.5/6.7.1.6` 的异频重选依赖，不代表完整协议时序。
- 真实错误集原口径仍为 16/19；R6 事后诊断额外覆盖 B18/B19，但标注在 R6 之前固定，不追认进原口径；B17 的 direction 错误仍未覆盖。
- Eval 页面分族展示已完成；竞赛材料已同步并重建；90 秒脚本已落盘。外部盲审与实拍仍未完成。
