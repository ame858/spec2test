"""事后诊断：R5/R6 在原真实错误集上的额外覆盖。

不修改 annotations.json，也不改变原始 16/19 口径。原始标注在 R5/R6 实现前固定，
因此这里只回答“新规则额外命中了哪些原范围外错误”，不把结果追认成原口径的检出。

用法：
    python tools/blindset_new_rules.py
输出：
    results/blindset/new_rules.json
    results/blindset/new_rules.md
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import constraints
import validate

ANNOT_LOCAL = os.path.join(ROOT, "data", "blindset", "annotations.json")
REAL_LOCAL = os.path.join(ROOT, "data", "blindset", "real")
ANNOT = ANNOT_LOCAL if os.path.exists(ANNOT_LOCAL) else os.path.join(
    ROOT, "results", "blindset", "annotations.json")
REAL = REAL_LOCAL if os.path.isdir(REAL_LOCAL) else os.path.join(
    ROOT, "results", "blindset", "real")
SYMS = os.path.join(ROOT, "data", "symbols", "rrc_symbols.json")
OUT = os.path.join(ROOT, "results", "blindset")


def _hit(violations, detect):
    if not detect:
        return None
    for v in violations:
        if v.get("rule") == detect.get("rule") and v.get("path") == detect.get("path"):
            return v
    return None


def _relevant(item, conflicts):
    """事后判断新规则冲突是否对应本条标注，而不是同一文件里的另一处错误。"""
    text = item.get("error") or ""
    for c in conflicts:
        cid = c.get("id") or ""
        if cid.startswith("ORD-") and "Paging" in text and any(
                k in text for k in ("之后", "顺序", "先发")):
            return True
        if cid.startswith("DEP-") and "SIB4" in text:
            return True
    return False


def main():
    ann = json.load(open(ANNOT, encoding="utf-8"))
    syms = json.load(open(SYMS, encoding="utf-8"))
    cache = {}
    rows = []
    for group in ("core", "edge_cases"):
        for item in ann.get(group, []):
            path = os.path.join(REAL, item["file"])
            if path not in cache:
                ir = json.load(open(path, encoding="utf-8"))
                cache[path] = {
                    "violations": validate.validate(ir, syms),
                    "new_rules": [c for c in constraints.evaluate(ir)
                                  if c.get("status") == "conflict"
                                  and c.get("rule") in ("R5", "R6")],
                }
            data = cache[path]
            official = _hit(data["violations"], item.get("detect"))
            new_rules = data["new_rules"]
            relevant = _relevant(item, new_rules)
            if official:
                status = "already_detected"
            elif relevant:
                status = "new_rule_only"
            elif new_rules:
                status = "unrelated_new_hit"
            else:
                status = "still_missed"
            rows.append({
                "id": item.get("id"),
                "group": group,
                "case": item.get("case"),
                "file": item.get("file"),
                "in_scope": item.get("in_scope"),
                "error": item.get("error"),
                "official_detected": bool(official),
                "new_rule_conflict_in_file": bool(new_rules),
                "new_rule_relevant": relevant,
                "status": status,
                "new_rule_conflicts": [
                    {"rule": c.get("rule"), "id": c.get("id"), "path": c.get("path"),
                     "detail": c.get("detail")}
                    for c in new_rules
                ],
            })

    core = [r for r in rows if r["group"] == "core"]
    new_only = [r for r in core if r["status"] == "new_rule_only"]
    unrelated = [r for r in core if r["status"] == "unrelated_new_hit"]
    unresolved = [r for r in core if not r["official_detected"] and not r["new_rule_relevant"]]
    report = {
        "protocol": "post_hoc_diagnostic",
        "note": ("原始 annotations.json 在 R5/R6 之前固定；本报告只做事后诊断，"
                 "不修改原 16/19 口径。新规则冲突只有在与本条标注语义相关时才计入新命中；"
                 "同一文件里的无关冲突单列。"),
        "summary": {
            "core_total": len(core),
            "official_detected": sum(1 for r in core if r["official_detected"]),
            "new_rule_only": len(new_only),
            "unrelated_new_hits": len(unrelated),
            "annotated_error_unresolved": len(unresolved),
            "new_rule_files": sorted({r["file"] for r in new_only}),
        },
        "rows": rows,
    }
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, "new_rules.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)

    lines = [
        "# R5/R6 事后诊断（不属于原 16/19 口径）",
        "",
        report["note"],
        "",
        "| 口径 | 数量 |",
        "|---|---|",
        "| 原标注核心错误 | %d |" % len(core),
        "| 原口径检出 | %d |" % report["summary"]["official_detected"],
        "| R5/R6 额外命中（条） | %d |" % len(new_only),
        "| R5/R6 额外命中（文件去重） | %d |" % len(report["summary"]["new_rule_files"]),
        "| 同文件无关冲突 | %d |" % len(unrelated),
        "| 标注错误仍未被相关规则覆盖 | %d |" % len(unresolved),
        "",
        "## 额外命中明细",
        "",
        "| id | 用例 | 文件 | 错误 | 新规则冲突 |",
        "|---|---|---|---|---|",
    ]
    for row in new_only:
        detail = "；".join("%s %s" % (c["rule"], c["detail"]) for c in row["new_rule_conflicts"])
        lines.append("| %s | %s | %s | %s | %s |" % (
            row["id"], row["case"], row["file"], row["error"], detail))
    if unrelated:
        lines += ["", "## 同文件无关冲突（不计入新命中）", ""]
        for row in unrelated:
            lines.append("- %s：%s（R5/R6 命中同一文件的另一处问题，未覆盖本条标注）"
                         % (row["id"], row["error"]))
    with open(os.path.join(OUT, "new_rules.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")

    print(json.dumps(report["summary"], ensure_ascii=False))


if __name__ == "__main__":
    main()
