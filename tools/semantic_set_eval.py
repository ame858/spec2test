"""三类规则族的分层评测：按 family 报告检出、误报与证据不足。

只读 data/semantic_set/{dev,holdout}，不修改样本、不调用模型。
正式输出 results/semantic/report.json，并保留 set_report.json 兼容旧前端快照。
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import constraints
import validate

SETS = ("dev", "holdout")
SYMS = os.path.join(ROOT, "data", "symbols", "rrc_symbols.json")
OUT = os.path.join(ROOT, "results", "semantic", "report.json")
COMPAT_OUT = os.path.join(ROOT, "results", "semantic", "set_report.json")

FAMILY_RULE = {
    "value_behavior": "R4",
    "field_hierarchy": "R5",
    "ordering_dependency": "R6",
}


def _symbols():
    with open(SYMS, encoding="utf-8") as f:
        return json.load(f)


def _load_set(name):
    directory = os.path.join(ROOT, "data", "semantic_set", name)
    if not os.path.isdir(directory):
        return []
    rows = []
    for filename in sorted(os.listdir(directory)):
        if not filename.endswith(".json") or filename.startswith("_"):
            continue
        with open(os.path.join(directory, filename), encoding="utf-8") as f:
            rows.append(json.load(f))
    return rows


def _status(sample, symbols):
    family = sample.get("family")
    rule = FAMILY_RULE.get(family)
    ir = sample.get("ir") or {}
    if family == "value_behavior":
        hits = [v for v in validate.validate(ir, symbols) if v.get("rule") == "R4"]
        return "conflict" if hits else "verified"
    checks = [c for c in constraints.evaluate(ir) if c.get("rule") == rule]
    statuses = [c.get("status") for c in checks]
    if "conflict" in statuses:
        return "conflict"
    if "insufficient" in statuses:
        return "insufficient"
    if "verified" in statuses:
        return "verified"
    return "not_applicable"


def _evaluate_set(name, symbols):
    rows = []
    for sample in _load_set(name):
        status = _status(sample, symbols)
        expected = sample.get("expected")
        if expected == "conflict":
            ok = status == "conflict"
            kind = "defect"
        elif expected == "control":
            ok = status != "conflict"
            kind = "control"
        else:
            ok = status == "insufficient"
            kind = "insufficient"
        rows.append({"id": sample.get("id"), "family": sample.get("family"),
                     "kind": kind, "expected": expected, "status": status,
                     "correct": ok, "note": sample.get("note")})
    return rows


def _summary(rows):
    out = {}
    for row in rows:
        family = row["family"]
        data = out.setdefault(family, {
            "defects": 0, "detected": 0, "controls": 0, "false_positives": 0,
            "insufficient_samples": 0, "insufficient_correct": 0,
        })
        if row["kind"] == "defect":
            data["defects"] += 1
            data["detected"] += 1 if row["status"] == "conflict" else 0
        elif row["kind"] == "control":
            data["controls"] += 1
            data["false_positives"] += 1 if row["status"] == "conflict" else 0
        else:
            data["insufficient_samples"] += 1
            data["insufficient_correct"] += 1 if row["status"] == "insufficient" else 0
    for data in out.values():
        data["detection_rate"] = (
            round(data["detected"] / data["defects"], 3) if data["defects"] else None)
        data["false_positive_rate"] = (
            round(data["false_positives"] / data["controls"], 3) if data["controls"] else None)
    return out


def main():
    symbols = _symbols()
    report = {"name": "VeriSpec 三类规则分层样本评测", "sets": {}}
    for name in SETS:
        rows = _evaluate_set(name, symbols)
        report["sets"][name] = {
            "summary": _summary(rows),
            "all_correct": all(r["correct"] for r in rows),
            "rows": rows,
        }
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    for path in (OUT, COMPAT_OUT):
        with open(path, "w", encoding="utf-8") as f:
            json.dump(report, f, ensure_ascii=False, indent=2)

    for name in SETS:
        print("[%s]" % name)
        for family, data in report["sets"][name]["summary"].items():
            print("  %-20s defects %d/%d  controls %d (FP %d)  insufficient %d/%d"
                  % (family, data["detected"], data["defects"], data["controls"],
                     data["false_positives"], data["insufficient_correct"],
                     data["insufficient_samples"]))
        print("  all_correct=%s" % report["sets"][name]["all_correct"])


if __name__ == "__main__":
    main()
