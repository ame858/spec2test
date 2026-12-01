"""确定性语义校验切片。

当前覆盖 NR NTN 的 cellBarredNTN 三态语义：字段缺失、notBarred、barred。
该模块只在能建立明确合约时判定；不能覆盖的语义留给 assurance 标为未验证。
"""
import re


FIELD = "cellBarredNTN"


def _flat(value):
    return re.sub(r"[^a-z0-9]+", "", str(value or "").lower())


def _value_state(value):
    raw = _flat(value)
    if raw in ("notpresent", "absent", "missing"):
        return "absent"
    if raw == "notbarred":
        return "not_barred"
    if raw == "barred":
        return "barred"
    return "unknown"


def _when_state(text, field_context=False):
    raw = _flat(text)
    if "cellbarredntn" not in raw and not field_context:
        return None
    if "notpresent" in raw or "absent" in raw:
        return "absent"
    if "notbarred" in raw:
        return "not_barred"
    if "barred" in raw:
        return "barred"
    return None


def _behavior(text):
    raw = _flat(text)
    if not raw:
        return None
    if "nocamping" in raw or "cannotcamp" in raw or "notpermitted" in raw:
        return "barred"
    if "considers" in raw and "cellasbarred" in raw:
        return "barred"
    if "camps" in raw or "campingallowed" in raw or "cellsuitable" in raw:
        return "camp"
    return None


def _expected_behavior(state):
    return "camp" if state == "not_barred" else "barred"


def contracts(ir):
    """从 TP 中抽取本模块能够确定性判断的语义合约。"""
    out = []
    items = [item for item in (ir.get("tp") or []) if isinstance(item, dict)]
    field_context = any("cellbarredntn" in _flat(item.get("when")) for item in items)
    for item in items:
        if not isinstance(item, dict):
            continue
        try:
            index = int(item.get("index"))
        except (TypeError, ValueError):
            continue
        state = _when_state(item.get("when"), field_context=field_context)
        if state:
            out.append({
                "tp": index,
                "field": FIELD,
                "expected_value": state,
                "expected_behavior": _expected_behavior(state),
                "actual_behavior": _behavior(item.get("then")),
            })
    return out


def _field_entries(ir):
    out = []
    for mi, message in enumerate(ir.get("messages") or []):
        if not isinstance(message, dict):
            continue
        for ii, ie in enumerate(message.get("ies") or []):
            if not isinstance(ie, dict):
                continue
            leaf = str(ie.get("name") or "").rsplit(".", 1)[-1]
            if _flat(leaf).startswith("cellbarredntn"):
                out.append({
                    "message_index": mi,
                    "message": message.get("message") or "",
                    "ie_index": ii,
                    "value": ie.get("value"),
                    "value_state": _value_state(ie.get("value")),
                    "condition": str(ie.get("condition") or ie.get("comment") or ""),
                })
    return out


def _mentions_tp(text, index):
    return bool(re.search(r"(?:case|tp)\s*\(?\s*%d\s*\)?" % index, text or "", re.I))


def _profile():
    """语义画像名来自域配置；域配置不可用时退回空，不中断校验。"""
    try:
        import domains
        return domains.get(None).get("semantic_profile")
    except Exception:
        return None


def evaluate(ir):
    """返回 (R4 违规, 覆盖证据)。"""
    cs = contracts(ir)
    entries = _field_entries(ir)
    evidence = {
        "profile": _profile() if cs else None,
        "contracts": len(cs),
        "matched_values": 0,
        "matched_behaviors": 0,
        "claims": [],
    }
    violations = []
    if not cs:
        return violations, evidence

    # 官方答案按三张表排序，生成结果通常在 condition 中写 case/TP 编号；两种都可映射。
    ordered = entries if len(entries) == len(cs) else []
    for pos, contract in enumerate(cs):
        tp = contract["tp"]
        expected_value = contract["expected_value"]
        expected_behavior = contract["expected_behavior"]
        actual_behavior = contract["actual_behavior"]
        if actual_behavior is not None:
            evidence["matched_behaviors"] += 1
            if actual_behavior != expected_behavior:
                violations.append({
                    "rule": "R4",
                    "path": "tp[%d].then" % tp,
                    "detail": "%s=%s 时预期行为应为 %s，当前为 %s" % (
                        FIELD, expected_value, expected_behavior, actual_behavior),
                    "counterexample": "该测试会把 %s 场景的 UE 行为判反" % expected_value,
                })

        matched = [e for e in entries if _mentions_tp(e["condition"], tp)]
        if not matched and ordered:
            matched = [ordered[pos]]
        if not matched:
            evidence["claims"].append({
                "tp": tp, "expected_value": expected_value, "status": "unverified",
                "reason": "没有可映射到该 TP 的字段取值",
            })
            continue

        entry = matched[0]
        evidence["matched_values"] += 1
        claim = {
            "tp": tp,
            "expected_value": expected_value,
            "actual_value": entry["value_state"],
            "path": "messages[%s].ies[%d].value" % (entry["message"] or entry["message_index"], entry["ie_index"]),
        }
        if entry["value_state"] != expected_value:
            claim["status"] = "conflict"
            violations.append({
                "rule": "R4",
                "path": claim["path"],
                "detail": "TP %d 要求 %s=%s，产物给出 %r" % (
                    tp, FIELD, expected_value, entry["value"]),
                "counterexample": "保持其他条件不变时，该取值会触发相反的驻留结论",
            })
        else:
            claim["status"] = "verified"

        condition_behavior = _behavior(entry["condition"])
        if condition_behavior is not None:
            evidence["matched_behaviors"] += 1
            claim["condition_behavior"] = condition_behavior
            if condition_behavior != expected_behavior:
                violations.append({
                    "rule": "R4",
                    "path": claim["path"].replace(".value", ".condition"),
                    "detail": "TP %d 的字段说明把预期行为写成 %s，应为 %s" % (
                        tp, condition_behavior, expected_behavior),
                    "counterexample": "合法字段和枚举值仍会导出错误测试结论",
                })
                claim["status"] = "conflict"
        evidence["claims"].append(claim)
    return violations, evidence

