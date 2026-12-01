"""自诊断修复闭环：定向修改、无进展即停、不改结构。"""
import pathlib
import json

import repair_steps
import stage_tools
import pytest

NEEDS_DATA = pytest.mark.skipif(
    not (pathlib.Path(__file__).resolve().parents[1] / "data" / "symbols").is_dir(),
    reason="需要本地 data/ 素材（仓库未入库，CI 不提供）",
)


def _ir():
    return {
        "case_id": "6.7.1.3",
        "steps": [{"st": 1, "actor": "SS", "direction": "S->U",
                   "message": "NotAMessage", "tp_ref": [1]}],
        "messages": [],
        "tp": [{"index": 1}],
    }


def _reply(steps):
    return json.dumps({"steps": steps}, ensure_ascii=False), "end_turn"


@NEEDS_DATA
def test_repair_step_fixes_r1(monkeypatch):
    calls = {"n": 0}

    def fake(messages, **kw):
        calls["n"] += 1
        return _reply([{"st": 1, "actor": "SS", "direction": "S->U",
                        "message": "SIB1", "tp_ref": [1]}])

    monkeypatch.setattr(repair_steps.llm, "complete", fake)
    r = stage_tools.repair_step(_ir(), "strict")

    assert r["before"] == 1 and r["after"] == 0
    assert r["ir"]["steps"][0]["message"] == "SIB1"
    assert r["actions"][0]["layer"] == "steps"
    assert calls["n"] == 1


@NEEDS_DATA
def test_repair_step_rejects_shape_change(monkeypatch):
    monkeypatch.setattr(repair_steps.llm, "complete",
                        lambda *a, **k: _reply([]))  # 步数被改
    r = stage_tools.repair_step(_ir(), "strict")
    assert r["after"] == r["before"] == 1
    assert r["ir"]["steps"][0]["message"] == "NotAMessage"
    assert r["actions"] and "error" in r["actions"][0]


@NEEDS_DATA
def test_repair_step_cannot_change_actor_or_st(monkeypatch):
    monkeypatch.setattr(repair_steps.llm, "complete",
                        lambda *a, **k: _reply([{"st": 9, "actor": "UE",
                                                 "direction": "U->S",
                                                 "message": "SIB1", "tp_ref": [1]}]))
    r = stage_tools.repair_step(_ir(), "strict")
    step = r["ir"]["steps"][0]
    assert (step["st"], step["actor"], step["direction"]) == (1, "SS", "S->U")
    assert step["message"] == "SIB1"


@NEEDS_DATA
def test_repair_step_passes_skill_hint(monkeypatch):
    seen = {}

    def fake(messages, **kw):
        seen["system"] = kw.get("system") or ""
        return _reply([{"st": 1, "actor": "SS", "direction": "S->U",
                        "message": "SIB1", "tp_ref": [1]}])

    monkeypatch.setattr(repair_steps.llm, "complete", fake)
    stage_tools.repair_step(_ir(), "strict", skills=["sib19-required-fields"])
    assert "t-Service-r17" in seen["system"]


@NEEDS_DATA
def test_repair_step_ignores_unknown_skill(monkeypatch):
    seen = {}

    def fake(messages, **kw):
        seen["system"] = kw.get("system") or ""
        return _reply([])

    monkeypatch.setattr(repair_steps.llm, "complete", fake)
    stage_tools.repair_step(_ir(), "strict", skills=["nope"])
    assert "技能" not in seen["system"]


@NEEDS_DATA
def test_repair_intent_stops_when_no_progress(monkeypatch):
    calls = {"n": 0}

    def same(messages, **kw):
        calls["n"] += 1
        return _reply([{"st": 1, "actor": "SS", "direction": "S->U",
                        "message": "NotAMessage", "tp_ref": [1]}])

    monkeypatch.setattr(repair_steps.llm, "complete", same)
    d = stage_tools.repair_intent(_ir(), 3, "strict")["data"]

    assert calls["n"] == 1 and d["repairs"] == 1  # 无进展立即停，不烧满 3 轮
    assert d["before"] == 1 and d["after"] == 1


@NEEDS_DATA
def test_repair_intent_no_violations_makes_no_call(monkeypatch):
    def forbidden(*a, **k):
        raise AssertionError("无违规时不应调用模型")

    monkeypatch.setattr(repair_steps.llm, "complete", forbidden)
    ir = _ir()
    ir["steps"][0]["message"] = "SIB1"
    d = stage_tools.repair_intent(ir, 2, "strict")["data"]
    assert d["before"] == 0 and d["repairs"] == 0


# ---------------------------------------------------------------- 防震荡守卫

def _v(msg, field, rule="R2"):
    return {"rule": rule, "path": "messages[%s].ies[0].name" % msg,
            "detail": "unknown field %r for %s" % (field, msg)}


def _scripted(monkeypatch, script):
    """把校验结果按 _stage 索引打桩，隔离真实符号表与模型。"""
    import validate as validate_mod

    def fake_validate(ir, syms):
        return list(script[ir.get("_stage", 0)])

    def fake_repair_step(ir, strictness="strict", skills=None):
        nxt = dict(ir)
        nxt["_stage"] = ir.get("_stage", 0) + 1
        return {"ir": nxt, "changed": True,
                "before": len(script[ir.get("_stage", 0)]),
                "after": len(script[nxt["_stage"]]),
                "actions": [{"layer": "steps", "changed": 1}]}

    monkeypatch.setattr(validate_mod, "validate", fake_validate)
    monkeypatch.setattr(stage_tools, "_symbols", lambda: {})
    monkeypatch.setattr(stage_tools, "repair_step", fake_repair_step)


def test_repair_intent_converges_monotonically(monkeypatch):
    a, b, c = _v("SIB1", "f-a"), _v("SIB1", "f-b"), _v("SIB1", "f-c")
    _scripted(monkeypatch, [[a, b, c], [a, b], [c], []])

    d = stage_tools.repair_intent({"case_id": "x", "_stage": 0}, 5, "strict")["data"]

    assert d["stop_reason"] == "converged"
    assert d["after"] == 0 and d["repairs"] == 3
    assert "abstain" not in d
    assert d["rounds"][0]["error_diff"]["resolved"]


def test_repair_intent_stops_on_ab_oscillation(monkeypatch):
    a, b = _v("SIB1", "f-a"), _v("SIB2", "f-b")
    _scripted(monkeypatch, [[a], [b], [a], [b]])

    d = stage_tools.repair_intent({"case_id": "x", "_stage": 0}, 5, "strict")["data"]

    assert d["stop_reason"] == "oscillation"
    assert d["repairs"] == 2                      # 第二轮就发现 A 又回来了
    assert d["abstain"]["stop_reason"] == "oscillation"
    assert d["abstain"]["rounds"][1]["error_diff"]["new"] == [["R2", "SIB1", "f-a"]]


def test_repair_intent_stops_after_two_flat_rounds(monkeypatch):
    _scripted(monkeypatch, [[_v("SIB1", "f-a")], [_v("SIB1", "f-b")],
                            [_v("SIB1", "f-c")], [_v("SIB1", "f-d")]])

    d = stage_tools.repair_intent({"case_id": "x", "_stage": 0}, 5, "strict")["data"]

    assert d["stop_reason"] == "stagnation"
    assert d["repairs"] == 2                      # 连续两轮总数不降
    assert d["abstain"]["stop_reason"] == "stagnation"


def test_violation_signature_is_order_independent():
    import abstain_report

    a, b = _v("SIB1", "f-a"), _v("SIB2", "f-b", rule="R1")
    assert abstain_report.violation_signature([a, b]) == \
        abstain_report.violation_signature([b, a])

