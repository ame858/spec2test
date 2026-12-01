"""弃权/幻觉统计（只读）。gold 计数复用 score.gold_leaf_ies，避免两套口径。"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import score

BASE = os.path.join(os.path.dirname(HERE), "data")
OUT = os.path.join(BASE, "out")
BASE_OUT = os.path.join(BASE, "out_baseline")


# ------------------------------------------------------------ 修复闭环守卫
# repair_intent 每轮把违规集合压成规范化签名，用于震荡/停滞判定；
# 这里只放纯函数，不改动下方离线统计的 CLI 行为。

_PATH_MSG = re.compile(r"messages\[([^\]]+)\]")
_DETAIL_FIELD = re.compile(r"(?:unknown field|field) '([^']+)'")
_UNKNOWN_MSG = re.compile(r"unknown message:\s*(.+)$")


def violation_signature(violations):
    """(rule, message, field) 规范化集合；同一问题换顺序/换编号不算新问题。"""
    out = set()
    for v in violations or []:
        rule = str(v.get("rule") or "")
        path = str(v.get("path") or "")
        detail = str(v.get("detail") or "")
        m = _PATH_MSG.search(path)
        msg = m.group(1) if m else ""
        if not msg:
            m2 = _UNKNOWN_MSG.search(detail)
            msg = m2.group(1).strip() if m2 else (path or "?")
        fm = _DETAIL_FIELD.search(detail)
        field = fm.group(1) if fm else (path or "?")
        out.add((rule, msg, field))
    return frozenset(out)


def signature_diff(prev, cur):
    """逐轮轨迹：新增了哪些问题、消掉了哪些问题。"""
    prev = prev or frozenset()
    cur = cur or frozenset()
    return {"new": [list(x) for x in sorted(cur - prev)],
            "resolved": [list(x) for x in sorted(prev - cur)]}


def abstain_payload(case_id, stop_reason, rounds, violations, initial=0):
    """结构化弃权报告：前端 HITL 可直接高亮卡点轮次。"""
    return {
        "case_id": case_id or "",
        "stop_reason": stop_reason,
        "initial_violations": initial,
        "final_violations": len(violations or []),
        "rounds": [{"round": r.get("round"), "before": r.get("before"),
                    "after": r.get("after"), "error_diff": r.get("error_diff") or {}}
                   for r in rounds or []],
        "violations": violations or [],
    }


def write_abstain(directory, payload, filename=None):
    """把弃权报告落盘（默认 data/diag/<case>.abstain.json）。"""
    os.makedirs(directory, exist_ok=True)
    name = filename or ("%s.abstain.json" % ((payload or {}).get("case_id") or "case"))
    path = os.path.join(directory, name)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    return path


def ies(messages):
    return sum(len(m.get("ies") or []) for m in (messages or []))


def main():
    rows = []
    for name in sorted(os.listdir(OUT)):
        if not re.match(r"^6\..*\.json$", name):
            continue
        out = json.load(open(os.path.join(OUT, name), encoding="utf-8"))
        st2 = out.get("_stage2") or {}
        cand = st2.get("candidates") or []
        sys_ies = ies(out.get("messages"))

        bp = os.path.join(BASE_OUT, name)
        base_text, base_status, base_chars = "", "absent", 0
        if os.path.exists(bp):
            base_text = json.load(open(bp, encoding="utf-8")).get("text", "") or ""
            if base_text.strip():
                base_status, base_chars = "prose", len(base_text)

        gold_n = len(score.gold_leaf_ies(os.path.join(BASE, "ir", "ie", name)))
        rows.append({
            "case": out["case_id"], "in_msg": len(cand),
            "status": out.get("status", "generated"),
            "calls": out.get("calls", st2.get("calls", 0)),
            "sys_ies": sys_ies,
            "base_status": base_status, "base_chars": base_chars,
            "base_ies": 0,          # 基线不产出结构化 IE
            "gold_ies": gold_n,
            "unsupported": len(cand) == 0,
        })

    print(f"{'case':<10}{'输入':>4}{'状态':>10}{'调用':>5}{'系统IE':>7}{'基线':>16}{'gold':>6}")
    for r in rows:
        b = f"{r['base_status']} {r['base_chars']}字 / 0 IE"
        print(f"{r['case']:<10}{r['in_msg']:>4}{r['status']:>10}{r['calls']:>5}"
              f"{r['sys_ies']:>7}{b:>16}{r['gold_ies']:>6}")

    uns = [r for r in rows if r["unsupported"]]
    print(f"\n无依据用例 {len(uns)}：系统无依据生成 {sum(1 for r in uns if r['sys_ies']>0)}，"
          f"正确弃权 {sum(1 for r in uns if r['sys_ies']==0)}，调用 {sum(r['calls'] for r in uns)}")
    print(f"gold 合计 {sum(r['gold_ies'] for r in rows)}；系统总调用 {sum(r['calls'] for r in rows)}")
    json.dump(rows, open(os.path.join(BASE, "score", "abstain.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
