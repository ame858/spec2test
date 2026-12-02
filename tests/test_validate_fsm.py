"""R5：RRC 时序状态机——合法链路通过、缺前置与非法迁移被拦截。"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import validate  # noqa: E402
import validate_fsm  # noqa: E402


def _syms():
    return {"messages": {m: {"fields": []} for m in
                         ("SIB1", "SIB19", "RRCSetupRequest", "RRCSetup",
                          "RRCSetupComplete", "RRCRelease")},
            "global_identifiers": []}


def _ir(msgs):
    return {"case_id": "x", "steps": [{"st": i, "message": m} for i, m in enumerate(msgs, 1)],
            "tp": [{"index": 1}],
            "messages": []}


def test_valid_chain_no_violation():
    chain = ["SIB1", "SIB19", "RRCSetupRequest", "RRCSetup", "RRCSetupComplete", "RRCRelease"]
    assert validate_fsm.check_r5_fsm(chain) == []
    assert validate_fsm.fsm_violations(_ir(chain)["steps"]) == []


def test_sib19_requires_sib1():
    errs = validate_fsm.check_r5_fsm(["SIB19"])
    assert errs and "前置消息" in errs[0]["error"]


def test_illegal_transition_detected():
    errs = validate_fsm.check_r5_fsm(["RRCSetupComplete"])
    assert any("非法状态迁移" in e["error"] for e in errs)


def test_custom_tables_override_defaults():
    transitions = {("IDLE", "Ping"): "READY"}
    errs = validate_fsm.check_r5_fsm(["Ping"], init_state="IDLE",
                                     transitions=transitions, prerequisites={})
    assert errs == []


def test_r5_wired_into_validate():
    ir = _ir(["SIB19"])
    ir["steps"][0]["tp_ref"] = [1]
    rules = {v["rule"] for v in validate.validate(ir, _syms(), fsm=True)}
    assert "R5" in rules
    ir_ok = _ir(["SIB1", "SIB19"])
    ir_ok["steps"][0]["tp_ref"] = [1]
    ir_ok["steps"][1]["tp_ref"] = [1]
    assert not any(v["rule"] == "R5" for v in validate.validate(ir_ok, _syms(), fsm=True))
    assert not any(v["rule"] == "R5" for v in validate.validate(ir, _syms()))


def test_triggers_follow_custom_transitions():
    transitions = {("IDLE", "Ping"): "READY"}
    # Ping 出现在迁移表里，处于非法状态时应报错（触发器不再是硬编码 RRC 名单）
    errs = validate_fsm.check_r5_fsm(["Ping"], init_state="READY",
                                     transitions=transitions, prerequisites={})
    assert any("非法状态迁移" in e["error"] for e in errs)
    # 未出现在迁移表里的消息不应被误判为迁移触发器
    assert validate_fsm.check_r5_fsm(["Unknown"], init_state="IDLE",
                                     transitions=transitions, prerequisites={}) == []
