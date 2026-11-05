# VeriSpec 收尾实现规格（2026-11-05）

> 上级计划：[2026-11-05-verispec-competition-closeout.md](../plans/2026-11-05-verispec-competition-closeout.md)
>
> 本文是“怎么实现”的规格；计划是“为什么/做到什么程度”。两者冲突时，以计划中的验收门槛为准。

## 1. 目标

把校验器从 R1–R3 的存在性检查，扩展为三类可执行规范约束：

| family | 规则 | 判据 | 状态 |
|---|---|---|---|
| `value_behavior` | R4 | 取值与预期 UE 行为一致 | 已实现（`tools/rules/value_behavior.json` 注册，`semantic.py` 解析） |
| `field_hierarchy` | R5 | 字段位于规范允许的消息与嵌套路径 | 已实现（`tools/constraints.py`） |
| `ordering_dependency` | R6 | 事件顺序与必要内容依赖 | 已实现（`tools/constraints.py`） |

所有结论只能落到三种状态：`verified` / `conflict` / `insufficient`。`not_applicable` 不进入统计。任何 `insufficient` 不得计入通过率。

非目标：完整协议状态机、定时器语义、TTCN-3 可执行性、全量 ASN.1 编解码。

## 2. 规则文件格式

位置：`tools/rules/*.json`（入库、可审阅）。可被环境变量 `VERISPEC_CONSTRAINTS` 指向其他目录覆盖。

文件可以是单条规则、规则数组，或 `{"rules": [...]}`。每条规则必须有 `id`、`family`、`source`；`unverified` 记录该规则未覆盖的边界。

### 2.1 `field_hierarchy`

```json
{
  "id": "HIER-PAGING-UE-IDENTITY-001",
  "family": "field_hierarchy",
  "scope": {"case": "*", "message": "Paging"},
  "field": "ue-Identity",
  "allowed_paths": ["Paging.pagingRecordList[].PagingRecord.ue-Identity"],
  "forbidden_paths": ["Paging.ue-Identity"],
  "counterexample": "...",
  "source": {"spec": "TS 38.331", "clause": "6.2.2"},
  "unverified": ["..."]
}
```

判定：

- IR 的 IE 声明路径取 `path` / `asn1_path`，或点分 `name`；只有叶子名 → `insufficient`。
- 路径归一：去数组下标、去 `-rNN`/`-vNNNN` 版本后缀、`PagingRecord` 视为结构包装层。
- 命中 `forbidden_paths` 或不在 `allowed_paths` → `conflict`，detail 必须同时包含**声明路径、允许路径、反例**。
- `scope.not_in_messages` 用于“字段只能出现在某消息”：出现在禁止消息 → `conflict`；未出现 → `verified`。

### 2.2 `ordering_dependency` / `kind = order`

```json
{
  "id": "ORD-PAGING-BEFORE-SIB25-001",
  "family": "ordering_dependency",
  "kind": "order",
  "scope": {"case": "6.7.1.10"},
  "first": "Paging",
  "then": ["SIB25"],
  "allow_same_step": true,
  "counterexample": "...",
  "source": {"spec": "TS 38.523-1", "clause": "6.7.1.10"},
  "unverified": ["..."]
}
```

- 时间线来自 `steps[].st` 与 `messages[].step`；消息名归一（`NR RRC:` 前缀、`SIB19`/`SystemInformationBlockType19`）。
- 两个消息都不存在 → `not_applicable`；只存在一个 → `insufficient`；后者早于前者 → `conflict`（detail 给时间线）。
- 同一 `st` 且 `allow_same_step=true` → `verified`；否则 `insufficient`。

### 2.3 `ordering_dependency` / `kind = require`

```json
{
  "id": "DEP-INTERFREQ-SIB4-001",
  "family": "ordering_dependency",
  "kind": "require",
  "scope": {"case": ["6.7.1.5", "6.7.1.6"]},
  "when": {"tp_mentions": ["reselect"], "evidence_mentions": ["sib4", "inter-frequency"]},
  "require": {"messages_all": ["SIB4"], "fields_any": ["dl-CarrierFreq"]},
  "source": {"spec": "TS 38.523-1", "clause": "6.7.1.5 / 6.7.1.6"}
}
```

- 没有 TP 文本 → `insufficient`。
- `tp_mentions` 未命中 → `not_applicable`。
- 命中触发词但 `evidence_mentions` 未命中 → `insufficient`（“请人工确认”）。
- 依赖集合缺失 → `conflict`；齐全 → `verified`。

## 3. 引擎与接线

### 3.1 `tools/constraints.py`

- `load_rules(directory=None)`：读取 `tools/rules/*.json`。
- `evaluate(ir, rules=None)`：每条规则返回一个 check；单条规则异常 → `insufficient`，不拖垮整次校验。
- `violations(checks)`：`conflict` → `{rule, path, detail, counterexample, constraint_id, declared_path, allowed_paths, timeline}`。
- `summary(checks)`：按 family 汇总 `checked/verified/conflict/insufficient`。

### 3.2 `tools/validate.py`

- 保持 R1/R2/R3 原逻辑。
- 末尾 `out.extend(constraints.violations(constraints.evaluate(ir)))`。
- 主流程不得为单条规则新增 `if`。

### 3.3 `tools/assurance.py`

- `checked`：R1–R3 + R4 语义 + R5/R6 `verified` 约束（含 `constraint_id`、`source`）。
- `unverified`：R4 未覆盖项 + R5/R6 `insufficient` + 完整时序/定时器。
- `conflicts`：来自传入 violations；额外冲突按 `constraint_id` 去重。
- 整体状态：`disproved`（有冲突）/ `insufficient`（全部适用约束都缺证据）/ `verified_within_scope`。

### 3.4 `tools/stage_tools.py`

- `STRICTNESS`：`strict` = R1–R6；`skip_lte_r2` = R1/R3–R6；`r1_only` = R1。
- `norm_strictness`：识别 `r1`…`r6`，未知输入按 `strict`（只会更严）。

## 4. 样本与评测

### 4.1 生成

`python tools/build_semantic_set.py` 从本地 `data/gold_ir/` 生成：

- `data/semantic_set/dev/`：R4 4 缺陷 + 2 控制；R5 4 + 2；R6 4 + 2；另 1 个 R6 证据不足。
- `data/semantic_set/holdout/`：R4 3+1；R5 2+1+1；R6 3+1。

样本是 `{id, family, expected, note, ir}`；`expected` 为 `conflict` / `control` / `insufficient`。
`data/` 不入库（ADR-0003），生成脚本入库。

### 4.2 指标

`python tools/semantic_set_eval.py` → `results/semantic/set_report.json`。

按 family 分别报告：

- 缺陷检出率 = `detected / defects`；
- 控制误报率 = `false_positives / controls`；
- 证据不足命中 = `insufficient_correct / insufficient_samples`。

不合并成一个总分；`insufficient` 不计入通过，也不计入误报。

### 4.3 验收

- 开发集：12 缺陷全部检出，6 控制零误报。
- 留出集：8 缺陷全部检出，3 控制零误报。
- 官方 gold：R5/R6 零违规。
- 诚实边界：留出集与开发集同日编写，不是预注册；对外只能称“独立样本”。

## 5. UI

- Case 页面固定四块：主结论、已检查、冲突反例、仍未验证。`CaseView.tsx` 已按 `assurance` 通用渲染。
- 冲突卡显示 `rule · path`、`detail`、`counterexample`；R6 的 `path` 即时间线。
- Eval 页面按 family 分表展示 dev/holdout，不允许只显示合并高分。

## 6. 竞赛材料

- `docs/proposal/VeriSpec-技术方案.md`：R1–R6、三类规则、分层样本指标、边界。
- `tools/build_proposal.py`：与 markdown 同步后重建 DOCX/PDF。
- `docs/DEMO-90S.md`：90 秒演示脚本。
- 外部盲审：按 `docs/proposal/专家盲审任务单与记录模板.txt` 执行；结果不理想也保留。

## 7. 完成定义（DoD）

- [x] 约束引擎与 R5/R6 规则文件。
- [x] R4 规则文件化并纳入统一三态（解析仍复用 `semantic.py`）。
- [x] 校验器、严格度、assurance 接线。
- [x] dev/holdout 样本与分族评测。
- [x] 真实错误集 R5/R6 事后诊断（原 16/19 口径不变）。
- [x] Case/Eval 页面。
- [x] 单元测试与两域回归（含 secret_store 环境隔离修复）。
- [x] 技术方案 markdown / DOCX / PDF 同步更新。
- [x] 90 秒演示脚本落盘（`docs/DEMO-90S.md`）。
- [ ] 至少一次外部盲审记录。
