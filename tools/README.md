# tools 目录

按“是否被主链直接导入”分组，避免把一次性脚本误当成产品代码。

## 主链（scripts / 测试直接导入）

| 文件 | 作用 |
|---|---|
| `gen_steps.py` | 步骤生成 |
| `gen_ie.py` | IE 字段生成与 R2 反馈 |
| `repair_steps.py` | 按违规定向修复步骤 |
| `validate.py` | R1–R6 确定性校验入口 |
| `constraints.py` | R4/R5/R6 数据驱动约束引擎 |
| `semantic.py` | R4 取值—行为解析 |
| `assurance.py` | 保证范围与三态结论 |
| `score.py` | L1/L3 评分 |
| `domains.py` | 域注册表 |
| `skills.py` | 技能加载 |
| `stage_tools.py` | HTTP 与 MCP 共用的阶段工具 |
| `llm.py` | 模型调用与缓存 |

## 评测 / 构建（显式命令运行）

`inject.py`、`blindset.py`、`blindset_new_rules.py`、`semantic_eval.py`、
`semantic_set_eval.py`、`build_semantic_set.py`、`build_symbols.py`、
`pdf_steps.py`、`pdf_ie.py`、`build_ir.py`、`gold_ir.py`、`ir.py`、`steps.py`、
`leaf_ies.py`、`build_proposal.py`、`build_proposal_figures.py`。

## 一次性 / 实验脚本（保留备查，不在主链）

`probe.py`、`test_llm.py`、`test_normalize.py`、`regen_ie.py`、
`reeval_candidates.py`、`extract_cases.py`、`build_ctx_ml.py`、`lte_subset.py`、
`baseline.py`、`baseline_structured.py`、`abstain_report.py`、`explain.py`、
`check_consistency.py`。

新增规则优先改 `tools/rules/*.json`，不要往 `validate.py` 里加 `if`。
