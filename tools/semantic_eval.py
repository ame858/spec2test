"""旧版 R4 单切片评测：保留作历史对照，不覆盖正式 R4–R6 报告。"""
import copy
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import assurance
import semantic


SOURCE = os.path.join(ROOT, "data", "gold_ir", "6.7.1.3.json")
OUT = os.path.join(ROOT, "results", "semantic", "legacy_r4_report.json")


def _load():
    with open(SOURCE, encoding="utf-8") as f:
        return json.load(f)


def _cases():
    gold = _load()
    rows = [("valid_gold", False, gold, "官方答案，三态均正确")]

    for name, ie_index, value, note in (
        ("mut_absent_to_notbarred", 0, "notBarred", "字段合法，但缺失场景被改成 notBarred"),
        ("mut_notbarred_to_barred", 1, "barred", "字段合法，但可驻留场景被改成 barred"),
        ("mut_barred_to_notbarred", 2, "notBarred", "字段合法，但禁止驻留场景被改成 notBarred"),
    ):
        ir = copy.deepcopy(gold)
        ir["messages"][ie_index]["ies"][0]["value"] = value
        rows.append((name, True, ir, note))

    behavior = copy.deepcopy(gold)
    behavior["tp"][1]["then"] = "the UE considers the cell barred and no camping can take place"
    rows.append(("mut_behavior_reversed", True, behavior, "枚举值正确，但 TP2 预期行为写反"))

    unknown = copy.deepcopy(gold)
    unknown["messages"] = unknown["messages"][:2]
    rows.append(("boundary_missing_claim", False, unknown, "缺少第三个取值，应暴露为未验证而非伪造通过"))
    return rows


def main():
    rows = []
    for name, should_conflict, ir, note in _cases():
        violations, evidence = semantic.evaluate(ir)
        scope = assurance.build(ir, violations, "strict")
        detected = bool(violations)
        rows.append({
            "id": name,
            "kind": "defect" if should_conflict else "control",
            "note": note,
            "detected": detected,
            "expected_conflict": should_conflict,
            "correct": detected == should_conflict,
            "assurance_status": scope["status"],
            "violations": violations,
            "semantic": evidence,
            "unverified": scope["unverified"],
        })

    defects = [r for r in rows if r["kind"] == "defect"]
    controls = [r for r in rows if r["kind"] == "control"]
    report = {
        "name": "NR NTN cellBarredNTN controlled semantic mutation set v1",
        "source": "data/gold_ir/6.7.1.3.json",
        "scope": "只验证 cellBarredNTN 三态取值与驻留行为；不是全协议语义评测",
        "summary": {
            "defects": len(defects),
            "detected": sum(1 for r in defects if r["detected"]),
            "controls": len(controls),
            "false_positives": sum(1 for r in controls if r["detected"]),
            "all_expected": all(r["correct"] for r in rows),
        },
        "rows": rows,
    }
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print(json.dumps(report["summary"], ensure_ascii=False))


if __name__ == "__main__":
    main()

