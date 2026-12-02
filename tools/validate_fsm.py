"""R5：RRC 时序状态机校验。

在 validate.py 里作为可选规则挂载（默认关闭，CLI --r5 或 domain 配置开启），
检查两件事：
1) 前置消息：读/发 SIB19 之前必须先出现 SIB1 调度；
2) 合法迁移：RRCSetupComplete 只能从 RRC_SETUP_SENT 进入。
表可由域配置覆盖，未覆盖时用内置 NTN RRC 默认表。
"""
from __future__ import annotations

DEFAULT_TRANSITIONS = {
    ("RRC_IDLE", "RRCSetupRequest"): "RRC_SETUP_PENDING",
    ("RRC_SETUP_PENDING", "RRCSetup"): "RRC_SETUP_SENT",
    ("RRC_SETUP_SENT", "RRCSetupComplete"): "RRC_CONNECTED",
    ("RRC_CONNECTED", "RRCRelease"): "RRC_IDLE",
}

DEFAULT_PREREQUISITES = {"SIB19": {"SIB1"}}  # 发送/读取 SIB19 前必须先出现 SIB1 调度

def _triggers(transitions):
    """任何在迁移表里出现过的消息都可能触发状态变化；不硬编码 RRC 消息名。"""
    if not isinstance(transitions, dict):
        return set()
    return {key[1] for key in transitions
            if isinstance(key, tuple) and len(key) == 2}


def check_r5_fsm(step_msgs, init_state: str = "RRC_IDLE",
                 transitions=None, prerequisites=None) -> list[dict]:
    """按步骤消息序列跑状态机，返回 R5 违规列表（step 从 1 开始）。"""
    transitions = DEFAULT_TRANSITIONS if transitions is None else transitions
    prerequisites = DEFAULT_PREREQUISITES if prerequisites is None else prerequisites
    triggers = _triggers(transitions)
    state, seen, errs = init_state, set(), []
    for idx, raw in enumerate(step_msgs or [], 1):
        msg = (raw or "").strip()
        if not msg:
            continue
        missing = prerequisites.get(msg, set()) - seen
        if missing:
            errs.append({"rule": "R5", "step": idx,
                         "error": f"{msg} 缺少前置消息: {sorted(missing)}"})
        if (state, msg) in transitions:
            state = transitions[(state, msg)]
        elif msg in triggers:
            errs.append({"rule": "R5", "step": idx,
                         "error": f"非法状态迁移: {state} -> {msg}"})
        seen.add(msg)
    return errs


def fsm_violations(steps, init_state: str = "RRC_IDLE", transitions=None,
                   prerequisites=None) -> list[dict]:
    """把 R5 结果转成 validate.py 口径（rule/path/detail）。"""
    msgs = [(s.get("message") or "") for s in steps or []]
    return [{"rule": "R5", "path": f"steps[{e['step']}]", "detail": e["error"]}
            for e in check_r5_fsm(msgs, init_state, transitions, prerequisites)]
