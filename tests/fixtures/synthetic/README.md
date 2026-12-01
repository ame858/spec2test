# 合成夹具（synthetic fixtures）

本目录是 `scripts/verify_domains.py` 双域回归的**无版权合成夹具**，用于在
CI 等环境缺少 `data/` 真实素材时跑通三项等价确定性检查。

## 域对应关系

| 夹具子目录 | 代码 `domain_id` | 工单/规范称谓 | 对应真实素材 |
| --- | --- | --- | --- |
| `rrc/` | `rrc` | `nr_ntn` / NR NTN RRC | `data/symbols/rrc_symbols.json`、`data/gold_ir/`、`data/defects/` |
| `ml/` | `ml` | `ts_28_105` / TS 28.105 | `data/symbols/ml_symbols.json`、`data/out/ml/ml.1.json` |

> 域 id 以 `tools/domains.py` 注册表为准：`rrc` 与 `ml`。

## 版权与脱敏声明

- 两组夹具的条款编号、消息/IOC 名、字段/属性名、取值与措辞**全部为自拟虚构**，
  不复制、不引用任何真实 3GPP 规范原文或 ASN.1/信息模型定义。
- 文本文件（`clause.txt`、`asn1.txt`）头部均带有 `SYNTHETIC FIXTURE` 标注；
  JSON 夹具的 `meta.note` / `source` 字段同样标明合成来源。
- 仅用于本地与 CI 的确定性回归，不代表任何真实规范含义，无版权风险。

## 目录与文件结构

```
tests/fixtures/synthetic/
├── README.md
├── rrc/                            # domain_id = rrc（NR NTN RRC）
│   ├── clause.txt                   # 极简虚构条款文本（synthetic 标注）
│   ├── asn1.txt                     # 极简虚构 ASN.1 片段，IE 与条款文本一致
│   ├── symbols.json                 # 符号表（schema 对齐 data/symbols/rrc_symbols.json）
│   ├── gold_ir/
│   │   └── gold_synth_rrc.json      # 合规、0 违规的预期 IR
│   └── defects/
│       └── defect_D1.json           # 刻意违规 IR（R1 未知消息 + R2 未知字段）
└── ml/                             # domain_id = ml（TS 28.105）
    ├── clause.txt                   # 极简虚构条款文本（synthetic 标注）
    ├── asn1.txt                     # 极简虚构信息模型片段，属性与条款文本一致
    ├── symbols.json                 # 符号表（schema 对齐 data/symbols/ml_symbols.json）
    └── gold_ir/
        └── synth_ml_1.json          # 合规、0 违规且 L1=1.0 的预期 IR
```

### JSON 结构口径

- `symbols.json` 顶层字段与真实符号表一致：`meta`、`messages`、
  `known_uncovered`、`global_identifiers`、`all_definitions`、
  `all_defined_names`；`ml` 组另含 `non_message_patterns` 与
  `manual_review_by_message`。
- 每个消息/IOC 条目含 `kind`、`definition`、`fields`（`ml` 组另含 `paths`）。
- 预期 IR 结构对齐真实产物：`case_id`、`tp[]`（`index/given/when/then/ok`）、
  `steps[]`（`st/actor|direction/message/tp|tp_ref/verdict`）、`messages[]`
  （`message/derivation_path/ies[].name/value/condition`）。
- 期望值由人工写成固定内容；回归只做确定性校验，不让脚本推理生成期望值。

## 用法

`scripts/verify_domains.py` 的数据来源解析优先级：

1. `--fixtures-dir <path>`：完全使用指定夹具目录跑三项等价检查，不读 `data/`；
2. 否则数据根取 `--data-dir <path>` 或环境变量 `VERISPEC_DATA_DIR`，
   默认仓库根下 `data/`；素材齐全跑真实回归，检测不到则**自动回退**到
   本目录（`tests/fixtures/synthetic/`），不跳过、不报错。

示例：

```powershell
# 本地有 data/：裸调用跑真实回归（行为与旧版一致）
py -3.12 scripts/verify_domains.py

# 仅用夹具跑三项等价检查
py -3.12 scripts/verify_domains.py --fixtures-dir tests/fixtures/synthetic

# 模拟 CI 无 data/：把数据根指向不存在路径，裸调用自动回退到夹具
py -3.12 scripts/verify_domains.py --data-dir <nonexistent-path>
# 或
$env:VERISPEC_DATA_DIR = "<nonexistent-path>"; py -3.12 scripts/verify_domains.py
```

三项检查口径：

- `rrc-gold`：夹具 gold IR 经 `tools/validate.py` 校验，0 违规；
- `rrc-defects`：夹具 `defects/` 下每份 IR 至少被检出一条违规；
- `ml-revalidate`：夹具 ml IR 经符号表校验 0 违规，且按 ml 域主体/方向口径
  计算 L1=1.0（与 `run_one.py --revalidate` 的评分口径等价；夹具模式下为
  进程内确定性校验，不启动子进程、不调用模型、不读写 `data/`）。
