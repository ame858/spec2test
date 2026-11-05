# R5/R6 事后诊断（不属于原 16/19 口径）

原始 annotations.json 在 R5/R6 之前固定；本报告只做事后诊断，不修改原 16/19 口径。新规则冲突只有在与本条标注语义相关时才计入新命中；同一文件里的无关冲突单列。

| 口径 | 数量 |
|---|---|
| 原标注核心错误 | 19 |
| 原口径检出 | 16 |
| R5/R6 额外命中（条） | 2 |
| R5/R6 额外命中（文件去重） | 2 |
| 同文件无关冲突 | 1 |
| 标注错误仍未被相关规则覆盖 | 1 |

## 额外命中明细

| id | 用例 | 文件 | 错误 | 新规则冲突 |
|---|---|---|---|---|
| B18 | 6.7.1.10 | 6.7.1.10_baseline.json | Paging 出现在 SIB25/SIB4 配置之后；gold 在 step 2 先发 Paging 通知系统信息变更 | R6 生成流程：SIB25(steps[3]) → Paging(steps[8])；规范约束：Paging → sib25；R6 生成流程：SIB4(steps[2]) → Paging(steps[8])；规范约束：Paging → sib4 |
| B19 | 6.7.1.5 | 6.7.1.5_product.json | 缺少 SIB4（gold 含 dl-CarrierFreq 与 cellReselectionPriority） | R6 测试目的要求 sib4 / dl-carrierfreq，但生成结果缺少：消息 sib4、字段之一 dl-carrierfreq |

## 同文件无关冲突（不计入新命中）

- B17：direction 取值 N/A，IR 只允许 S->U / U->S / none（R5/R6 命中同一文件的另一处问题，未覆盖本条标注）
