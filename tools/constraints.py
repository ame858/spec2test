"""数据驱动规范约束引擎。

规则文件放在 ``tools/rules/*.json``（入库、可审阅），校验器主流程只调用本模块，
不再为每条语义规则新增分支。当前支持：

- ``field_hierarchy``      -> R5：字段必须位于正确消息与嵌套路径
- ``ordering_dependency``  -> R6：事件顺序与必要内容依赖
- ``value_behavior``       -> R4：取值与预期行为（保留接口，R4 暂由 semantic.py 执行）

每条规则统一返回四种状态：

- ``verified``       范围内已验证
- ``conflict``       已证伪，附声明路径、允许路径与反例
- ``insufficient``   证据不足，附缺失证据说明；不得计入通过率
- ``not_applicable`` 规则与当前用例无关

约束无法适用时返回 ``insufficient``，绝不默认通过。
"""
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
RULE_DIR = os.path.join(HERE, "rules")

FAMILY_RULE = {
    "value_behavior": "R4",
    "field_hierarchy": "R5",
    "ordering_dependency": "R6",
}

_MSG_PREFIX = re.compile(r"^nr\s*rrc\s*:\s*", re.I)
_VERSION = re.compile(r"-[rv]\d+[a-z]?$", re.I)
_BRACKET = re.compile(r"\[[^\]]*\]")
_SIB = re.compile(r"^sib(\d+)$")
_SIB_LONG = re.compile(r"^systeminformationblocktype(\d+)$")


# ------------------------------------------------------------------ 归一化

def norm_message(value):
    """消息名归一：去前缀、去空白、SIB19 与 SystemInformationBlockType19 等价。"""
    raw = _MSG_PREFIX.sub("", str(value or "").strip()).lower()
    raw = re.sub(r"\s+", "", raw)
    m = _SIB.match(raw) or _SIB_LONG.match(raw)
    if m:
        return "sib%d" % int(m.group(1))
    return raw


def norm_field(value):
    """字段名归一：去版本后缀（-r17 / -v1700）。"""
    raw = re.sub(r"\s+", "", str(value or "").strip().lower())
    return _VERSION.sub("", raw)


def leaf(value):
    """取 IE 路径的叶子名。"""
    raw = _BRACKET.sub("", str(value or ""))
    return raw.rsplit(".", 1)[-1].strip()


def _path_segments(path):
    """路径归一：去数组下标、版本后缀，并把 PagingRecord 视为结构包装层。"""
    raw = _BRACKET.sub("", str(path or ""))
    out = []
    for seg in raw.split("."):
        seg = _VERSION.sub("", seg.strip().lower())
        if not seg:
            continue
        # PagingRecord 是 PagingRecordList 的元素类型名，不是额外字段层级
        if seg == "pagingrecord":
            continue
        out.append(seg)
    return out


def _match_segments(declared, pattern):
    if not pattern:
        return not declared
    head = pattern[0]
    if head == "**":
        return any(_match_segments(declared[i:], pattern[1:])
                   for i in range(len(declared) + 1))
    if not declared:
        return False
    if head == "*" or head == declared[0]:
        return _match_segments(declared[1:], pattern[1:])
    return False


def path_matches(declared, pattern):
    return _match_segments(_path_segments(declared), _path_segments(pattern))


def declared_path(ie):
    """取声明路径：显式 path/asn1_path，或点分 name；纯叶子名返回 None。"""
    if not isinstance(ie, dict):
        return None
    for key in ("path", "asn1_path"):
        value = ie.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    name = str(ie.get("name") or "")
    return name if "." in name else None


# ------------------------------------------------------------------ 规则加载

def _rules_from_payload(payload):
    if isinstance(payload, list):
        return [x for x in payload if isinstance(x, dict)]
    if isinstance(payload, dict):
        rules = payload.get("rules")
        if isinstance(rules, list):
            return [x for x in rules if isinstance(x, dict)]
        if payload.get("id"):
            return [payload]
    return []


def load_rules(directory=None):
    """读取全部 JSON 规则；文件可以为单条、数组或 {"rules": [...]}。"""
    directory = directory or os.environ.get("VERISPEC_CONSTRAINTS") or RULE_DIR
    if not os.path.isdir(directory):
        return []
    rules = []
    for name in sorted(os.listdir(directory)):
        if not name.endswith(".json") or name.startswith("_"):
            continue
        path = os.path.join(directory, name)
        try:
            with open(path, encoding="utf-8") as f:
                payload = json.load(f)
        except (OSError, ValueError):
            continue
        for rule in _rules_from_payload(payload):
            if rule.get("family") in FAMILY_RULE and rule.get("id"):
                rules.append(rule)
    return rules


# ------------------------------------------------------------------ 通用

def _case_matches(scope, ir):
    case = scope.get("case")
    if case in (None, "*"):
        return True
    cases = case if isinstance(case, list) else [case]
    case_id = str(ir.get("case_id") or "")
    return any(str(c).strip() == case_id for c in cases)


def _blocks(ir):
    return [b for b in (ir.get("messages") or []) if isinstance(b, dict)]


def _ies(block):
    return [i for i in (block.get("ies") or []) if isinstance(i, dict)]


def _check(rule, status, detail="", path="", counterexample="", extra=None):
    data = {
        "id": rule.get("id"),
        "family": rule.get("family"),
        "rule": FAMILY_RULE.get(rule.get("family"), "R?"),
        "status": status,
        "path": path,
        "detail": detail,
        "counterexample": counterexample,
        "source": rule.get("source") or {},
        "unverified": list(rule.get("unverified") or []),
    }
    if extra:
        data.update(extra)
    return data


# ------------------------------------------------------------------ R5 层级

def _eval_hierarchy(rule, ir):
    scope = rule.get("scope") or {}
    if not _case_matches(scope, ir):
        return _check(rule, "not_applicable")

    field = norm_field(rule.get("field"))
    target = norm_message(scope.get("message"))
    forbidden_messages = {norm_message(x) for x in (scope.get("not_in_messages") or [])}
    allowed_paths = list(rule.get("allowed_paths") or [])
    forbidden_paths = list(rule.get("forbidden_paths") or [])
    counterexample = rule.get("counterexample") or ""
    conflicts, insufficient, checked = [], [], 0
    saw_block = False

    for block in _blocks(ir):
        message = norm_message(block.get("message"))
        if target and message != target:
            continue
        if forbidden_messages and message not in forbidden_messages:
            continue
        matched = [ie for ie in _ies(block) if norm_field(leaf(ie.get("name"))) == field]
        if not matched:
            # 对“禁止出现在某消息”的规则，没出现本身就是通过
            if forbidden_messages:
                checked += 1
            else:
                saw_block = True
            continue

        for ie in matched:
            checked += 1
            path = declared_path(ie)
            shown = path or str(ie.get("name") or "")
            if not path:
                insufficient.append("字段 %s 只给出叶子名 %r，未给路径，无法判断层级"
                                    % (rule.get("field"), ie.get("name")))
                continue
            if forbidden_messages and message in forbidden_messages:
                conflicts.append({
                    "path": shown,
                    "detail": "字段 %s 声明在 %s，但规范限定它只能出现在 %s"
                              % (rule.get("field"), block.get("message"), rule.get("allowed_messages") or []),
                })
                continue
            if any(path_matches(path, p) for p in forbidden_paths):
                conflicts.append({
                    "path": shown,
                    "detail": "字段 %s 的声明路径 %s 是规范禁止的层级；允许路径：%s"
                              % (rule.get("field"), shown,
                                 " / ".join(allowed_paths or rule.get("allowed_messages") or [])),
                })
                continue
            if allowed_paths and not any(path_matches(path, p) for p in allowed_paths):
                conflicts.append({
                    "path": shown,
                    "detail": "字段 %s 的声明路径 %s 不在规范允许路径内；允许路径：%s"
                              % (rule.get("field"), shown, " / ".join(allowed_paths)),
                })

    if conflicts:
        first = conflicts[0]
        return _check(rule, "conflict", first["detail"], first["path"], counterexample,
                      {"declared_path": first["path"],
                       "allowed_paths": allowed_paths or rule.get("allowed_messages") or [],
                       "checked": checked})
    if insufficient:
        return _check(rule, "insufficient", insufficient[0], extra={"checked": checked})
    if checked == 0:
        if saw_block:
            return _check(rule, "insufficient",
                          "消息存在，但未声明字段 %s，无法判断层级" % rule.get("field"))
        return _check(rule, "not_applicable")
    return _check(rule, "verified", "字段 %s 未出现在禁止消息中，或层级符合允许路径"
                    % rule.get("field"), extra={"checked": checked})


# ------------------------------------------------------------------ R6 顺序

def _number(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _timeline(ir):
    """按 st / step 建立消息时间线；同一 st 表示并行，不判先后。"""
    out = []
    for index, step in enumerate(ir.get("steps") or []):
        if not isinstance(step, dict):
            continue
        raw = step.get("message")
        if not raw:
            continue
        key = _number(step.get("st"))
        if key is None:
            key = float(index)
        out.append({"key": key, "message": norm_message(raw), "raw": raw,
                    "where": "steps[%s]" % step.get("st", index)})
    for index, block in enumerate(_blocks(ir)):
        raw = block.get("message")
        if not raw or block.get("step") is None:
            continue
        key = _number(block.get("step"))
        if key is None:
            continue
        out.append({"key": key, "message": norm_message(raw), "raw": raw,
                    "where": "messages[%d].step" % index})
    return out


def _first_seen(timeline):
    seen = {}
    for item in timeline:
        seen.setdefault(item["message"], item)
    return seen


def _eval_order(rule, ir):
    scope = rule.get("scope") or {}
    if not _case_matches(scope, ir):
        return _check(rule, "not_applicable")

    first = norm_message(rule.get("first"))
    then = [norm_message(x) for x in (rule.get("then") or [])]
    seen = _first_seen(_timeline(ir))
    conflicts, insufficient, verified = [], [], []

    for later in then:
        a, b = seen.get(first), seen.get(later)
        if a is None and b is None:
            continue
        if a is None or b is None:
            missing = rule.get("first") if a is None else later
            insufficient.append("时间线缺少消息 %s，无法判断先后" % missing)
            continue
        if b["key"] < a["key"]:
            conflicts.append(
                "生成流程：%s(%s) → %s(%s)；规范约束：%s → %s"
                % (b["raw"], b["where"], a["raw"], a["where"], rule.get("first"), later))
        elif b["key"] == a["key"]:
            if rule.get("allow_same_step"):
                verified.append("同一步并行：%s 与 %s(%s)"
                                % (rule.get("first"), b["raw"], b["where"]))
            else:
                insufficient.append("%s 与 %s 位于同一 st，视为并行，无法判定先后"
                                    % (rule.get("first"), later))
        else:
            verified.append("%s(%s) → %s(%s)" % (a["raw"], a["where"], b["raw"], b["where"]))

    if conflicts:
        return _check(rule, "conflict", detail=conflicts[0], path=conflicts[0],
                      counterexample=rule.get("counterexample") or "",
                      extra={"timeline": conflicts[0]})
    if insufficient and not verified:
        return _check(rule, "insufficient", insufficient[0], path="steps")
    if verified and not insufficient:
        return _check(rule, "verified", verified[0], path="steps",
                      extra={"timeline": verified[0]})
    if verified and insufficient:
        return _check(rule, "insufficient", insufficient[0], path="steps")
    return _check(rule, "not_applicable")


# ------------------------------------------------------------------ R6 依赖

def _tp_text(ir):
    parts = []
    for tp in ir.get("tp") or []:
        if not isinstance(tp, dict):
            continue
        parts.extend(str(tp.get(k) or "") for k in ("given", "when", "then"))
    return " ".join(parts).lower()


def _present(ir):
    messages, fields = set(), set()
    for step in ir.get("steps") or []:
        if isinstance(step, dict) and step.get("message"):
            messages.add(norm_message(step.get("message")))
    for block in _blocks(ir):
        if block.get("message"):
            messages.add(norm_message(block.get("message")))
        for ie in _ies(block):
            fields.add(norm_field(leaf(ie.get("name"))))
    return messages, fields


def _eval_require(rule, ir):
    scope = rule.get("scope") or {}
    if not _case_matches(scope, ir):
        return _check(rule, "not_applicable")

    when = rule.get("when") or {}
    text = _tp_text(ir)
    if not text.strip():
        return _check(rule, "insufficient", "没有 TP 文本，无法判断依赖是否成立")

    triggers = [str(x).lower() for x in (when.get("tp_mentions") or [])]
    if triggers and not any(t in text for t in triggers):
        return _check(rule, "not_applicable")

    evidence = [str(x).lower() for x in (when.get("evidence_mentions") or [])]
    if evidence and not any(e in text for e in evidence):
        return _check(rule, "insufficient",
                      "TP 涉及依赖场景，但未找到足够信息判断 %s 是否必需，请人工确认"
                      % " / ".join(rule.get("require", {}).get("messages_all") or []))

    messages, fields = _present(ir)
    require = rule.get("require") or {}
    all_msgs = [norm_message(x) for x in (require.get("messages_all") or [])]
    any_msgs = [norm_message(x) for x in (require.get("messages_any") or [])]
    any_fields = [norm_field(x) for x in (require.get("fields_any") or [])]
    if not (all_msgs or any_msgs or any_fields):
        return _check(rule, "insufficient", "规则没有给出可判定的依赖集合，请人工确认")

    missing = []
    for msg in all_msgs:
        if msg not in messages:
            missing.append("消息 %s" % msg)
    if any_msgs and not (set(any_msgs) & messages):
        missing.append("消息之一 %s" % "/".join(any_msgs))
    if any_fields and not (set(any_fields) & fields):
        missing.append("字段之一 %s" % "/".join(any_fields))

    if missing:
        return _check(rule, "conflict",
                      "测试目的要求 %s，但生成结果缺少：%s"
                      % (" / ".join(all_msgs + any_msgs + any_fields), "、".join(missing)),
                      path="messages",
                      counterexample=rule.get("counterexample") or "")
    return _check(rule, "verified", "依赖内容齐全：%s"
                  % (" / ".join(all_msgs + any_msgs + any_fields)), path="messages")


# ------------------------------------------------------------------ R4 取值

def _eval_value_behavior(rule, ir):
    """R4：取值与预期行为。

    字段专用解析仍在 semantic.py；本函数只负责把它的结论纳入统一三态。
    一条规则可能产出多个冲突（每个 TP 一条），因此返回列表。
    """
    scope = rule.get("scope") or {}
    if not _case_matches(scope, ir):
        return _check(rule, "not_applicable")
    field = scope.get("field") or "cellBarredNTN"
    import semantic

    violations, evidence = semantic.evaluate(ir)
    if not evidence.get("contracts"):
        return _check(rule, "not_applicable")
    if violations:
        return [
            _check(rule, "conflict",
                   detail=v.get("detail") or "",
                   path=v.get("path") or "",
                   counterexample=v.get("counterexample") or "",
                   extra={"checked": evidence.get("matched_values", 0),
                          "tp": v.get("path")})
            for v in violations
        ]
    complete_values = evidence.get("matched_values") == evidence.get("contracts")
    complete_behaviors = evidence.get("matched_behaviors", 0) >= evidence.get("contracts")
    if complete_values and complete_behaviors:
        return _check(rule, "verified",
                      "%s 的取值与对应 TP 行为一致" % field,
                      extra={"checked": evidence.get("matched_values", 0)})
    if complete_values:
        return _check(rule, "insufficient",
                      "取值一致，但部分 TP 没有可解析的行为断言，无法判断全部行为")
    return _check(rule, "insufficient",
                  "只有 %d/%d 个 TP 能映射到字段取值，无法判断完整性"
                  % (evidence.get("matched_values", 0), evidence.get("contracts", 0)))


# ------------------------------------------------------------------ 入口

_EVALUATORS = {
    "value_behavior": _eval_value_behavior,
    "field_hierarchy": _eval_hierarchy,
    "ordering_dependency": lambda rule, ir: (
        _eval_require(rule, ir) if rule.get("kind") == "require" else _eval_order(rule, ir)),
}


def evaluate(ir, rules=None):
    """执行全部适用规则，每条规则返回一个带三态的结果。"""
    if not isinstance(ir, dict):
        return []
    rules = load_rules() if rules is None else rules
    out = []
    for rule in rules:
        evaluator = _EVALUATORS.get(rule.get("family"))
        if not evaluator:
            continue
        try:
            result = evaluator(rule, ir)
            if isinstance(result, list):
                out.extend(result)
            else:
                out.append(result)
        except Exception as exc:  # 单条规则出错不能拖垮整次校验
            out.append(_check(rule, "insufficient", "规则执行异常：%s" % exc))
    return out


def violations(checks):
    """把冲突结果转成 validate.py 的违规结构。"""
    out = []
    for check in checks or []:
        if check.get("status") != "conflict":
            continue
        out.append({
            "rule": check.get("rule"),
            "path": check.get("path") or "constraints",
            "detail": check.get("detail"),
            "counterexample": check.get("counterexample") or "",
            "constraint_id": check.get("id"),
            "declared_path": check.get("declared_path") or check.get("path"),
            "allowed_paths": check.get("allowed_paths") or [],
            "timeline": check.get("timeline") or "",
        })
    return out


def summary(checks):
    """按规则族汇总，供 Eval 页面分族展示。"""
    out = {}
    for check in checks or []:
        if check.get("status") == "not_applicable":
            continue
        family = check.get("family") or "unknown"
        row = out.setdefault(family, {"checked": 0, "verified": 0,
                                      "conflict": 0, "insufficient": 0})
        row["checked"] += 1
        row[check.get("status")] = row.get(check.get("status"), 0) + 1
    return out
