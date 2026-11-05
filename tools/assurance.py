"""把校验结论转成有边界的保证范围。"""
import constraints
import semantic


BASE_CHECKS = [
    {"rule": "R1", "dimension": "消息存在性", "claim": "非跳过步骤中的消息名来自当前符号表"},
    {"rule": "R2", "dimension": "字段归属", "claim": "已覆盖消息中的字段属于对应消息"},
    {"rule": "R3", "dimension": "测试目的引用", "claim": "每个 TP 至少被一个步骤引用"},
]

BASE_UNVERIFIED = [
    {"dimension": "完整协议时序", "reason": "仅覆盖已配置的顺序切片，未建立完整状态机"},
    {"dimension": "定时与超时", "reason": "尚未校验定时器、等待窗口和边界值"},
]

# 与 stage_tools.STRICTNESS 对应；放在本模块避免循环导入。
_ENABLED = {
    "strict": {"R0", "R1", "R2", "R3", "R4", "R5", "R6"},
    "skip_lte_r2": {"R0", "R1", "R3", "R4", "R5", "R6"},
    "r1_only": {"R0", "R1"},
}

DIMENSIONS = {
    "field_hierarchy": "层级归属",
    "ordering_dependency": "顺序与依赖",
}


def _constraint_checks(ir, strictness, enabled_rules=None):
    keep = enabled_rules if enabled_rules is not None else _ENABLED.get(strictness, _ENABLED["strict"])
    # R4 由本模块的 semantic 段单独汇总，这里跳过避免重复计数。
    return [c for c in constraints.evaluate(ir)
            if c.get("rule") in keep and c.get("family") != "value_behavior"]


def build(ir, violations, strictness="strict", abstained=False, enabled_rules=None):
    if abstained:
        return {
            "status": "insufficient",
            "label": "证据不足",
            "summary": "输入不足，未形成字段级产物",
            "checked": [],
            "conflicts": [],
            "unverified": BASE_UNVERIFIED + [
                {"dimension": "消息与字段", "reason": "没有可校验的生成结果"},
            ],
        }

    sem_violations, sem = semantic.evaluate(ir)
    all_violations = violations or []
    conflicts = [
        {"rule": v.get("rule"), "path": v.get("path"), "detail": v.get("detail"),
         "counterexample": v.get("counterexample"),
         "constraint_id": v.get("constraint_id"),
         "declared_path": v.get("declared_path"),
         "allowed_paths": v.get("allowed_paths") or [],
         "timeline": v.get("timeline") or ""}
        for v in all_violations
    ]
    checked = list(BASE_CHECKS)
    unverified = list(BASE_UNVERIFIED)

    if sem.get("contracts"):
        complete_values = sem.get("matched_values") == sem.get("contracts")
        complete_behaviors = sem.get("matched_behaviors", 0) >= sem.get("contracts")
        if complete_values:
            checked.append({
                "rule": "R4",
                "dimension": "NTN 小区禁止语义",
                "claim": "cellBarredNTN 的缺失/notBarred/barred 与对应 TP 取值一致",
            })
        else:
            unverified.append({
                "dimension": "NTN 字段取值完整性",
                "reason": "只有 %d/%d 个 TP 能映射到字段取值" % (
                    sem.get("matched_values", 0), sem.get("contracts", 0)),
            })
        if not complete_behaviors:
            unverified.append({
                "dimension": "全部行为结论",
                "reason": "部分 TP 没有显式、可解析的行为断言",
            })
    else:
        unverified += [
            {"dimension": "字段取值语义", "reason": "当前域尚无适用的确定性语义规则"},
            {"dimension": "预期行为", "reason": "当前域尚无适用的行为判据"},
            {"dimension": "条件适用性", "reason": "尚未验证 optional/conditional 条件"},
        ]

    checks = _constraint_checks(ir, strictness, enabled_rules)
    known = {(v.get("constraint_id"), v.get("rule")) for v in all_violations}
    for check in checks:
        dimension = DIMENSIONS.get(check.get("family"), check.get("family"))
        if check.get("status") == "verified":
            checked.append({
                "rule": check.get("rule"),
                "dimension": dimension,
                "claim": check.get("detail") or "",
                "constraint_id": check.get("id"),
                "source": check.get("source") or {},
            })
        elif check.get("status") == "insufficient":
            unverified.append({
                "dimension": dimension,
                "reason": check.get("detail") or "证据不足",
                "rule": check.get("rule"),
                "constraint_id": check.get("id"),
            })
        elif check.get("status") == "conflict":
            key = (check.get("id"), check.get("rule"))
            if key not in known:
                conflicts.append({
                    "rule": check.get("rule"),
                    "path": check.get("path"),
                    "detail": check.get("detail"),
                    "counterexample": check.get("counterexample"),
                    "constraint_id": check.get("id"),
                    "declared_path": check.get("declared_path"),
                    "allowed_paths": check.get("allowed_paths") or [],
                    "timeline": check.get("timeline"),
                })

    applicable = [c for c in checks if c.get("status") != "not_applicable"]
    all_insufficient = bool(applicable) and all(
        c.get("status") == "insufficient" for c in applicable)
    rejected = bool(conflicts)
    if rejected:
        status, label = "disproved", "已证伪"
        summary = "发现 %d 条可复现冲突" % len(conflicts)
    elif all_insufficient:
        status, label = "insufficient", "证据不足"
        summary = "适用约束均缺少判定证据；未通过，也未证伪"
    else:
        status, label = "verified_within_scope", "范围内已验证"
        summary = "已通过 %d 项声明检查；仍有 %d 项未验证" % (len(checked), len(unverified))
    return {
        "status": status,
        "label": label,
        "summary": summary,
        "strictness": strictness,
        "checked": checked,
        "conflicts": conflicts,
        "unverified": unverified,
        "constraints": checks,
        "semantic": sem,
        "semantic_violations_seen": len(sem_violations),
    }

