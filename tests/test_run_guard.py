"""长任务可观测性守卫：子进程 -u、LLM 超时收敛、HITL 事件落状态。"""
import inspect
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "scripts"))

import pytest  # noqa: E402

import llm  # noqa: E402
import serve  # noqa: E402


def _opts(**kw):
    base = {"engine": "pipeline", "mode": "full", "repairs": 1,
            "strictness": "strict", "messages": [], "skills": []}
    base.update(kw)
    return base


def test_llm_interactive_timeout_defaults():
    assert llm.TIMEOUT == 60
    assert llm.RETRIES == 1
    sig = inspect.signature(llm.complete)
    assert sig.parameters["timeout"].default is None
    assert sig.parameters["retries"].default is None


def test_llm_post_logs_and_stops_after_one_retry(monkeypatch, capsys):
    calls = {"n": 0}

    def boom(req, timeout=None):
        calls["n"] += 1
        raise TimeoutError("timed out")

    monkeypatch.setattr(urllib.request, "urlopen", boom)
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)
    with pytest.raises(TimeoutError):
        llm._post("http://example.invalid", {}, {}, 1, retries=1)
    assert calls["n"] == 2
    assert "[llm] TimeoutError" in capsys.readouterr().err


def test_complete_passes_short_timeout(monkeypatch):
    seen = {}

    def fake_post(url, body, headers, timeout, retries=2):
        seen.update(timeout=timeout, retries=retries)
        return {"choices": [{"message": {"content": "hi"}, "finish_reason": "stop"}]}

    monkeypatch.setattr(llm, "_post", fake_post)
    monkeypatch.setattr(llm, "MODEL", "m")
    monkeypatch.setattr(llm, "PROVIDER", "openai")
    monkeypatch.setenv("LLM_API_KEY", "k")
    monkeypatch.setenv("LLM_NO_CACHE", "1")
    text, stop = llm.complete([{"role": "user", "content": "x"}])
    assert (text, stop) == ("hi", "stop")
    assert seen == {"timeout": 60, "retries": 1}


def test_pipeline_cmd_unbuffered_and_flags():
    cmd = serve.build_job_cmd("6.7.1.3", "jid", "rrc", False, False, _opts())
    assert cmd[1] == "-u"
    assert "run_one.py" in cmd[2]
    assert "--dry-run" not in cmd and "--hitl" not in cmd

    cmd = serve.build_job_cmd("6.7.1.3", "jid", "rrc", True, True,
                              _opts(messages=["SIB19"], skills=["sib19-required-fields"]))
    assert cmd[1] == "-u" and "--dry-run" in cmd and "--hitl" in cmd
    assert "SIB19" in ",".join(cmd)
    assert "sib19-required-fields" in ",".join(cmd)


def test_agent_cmd_unbuffered():
    cmd = serve.build_job_cmd("6.7.1.3", "jid", "rrc", False, False, _opts(engine="agent"))
    assert cmd[1] == "-u"
    assert "orchestrate.py" in cmd[2]


def test_approval_event_sets_awaiting_state():
    job = {"stage": "", "state": "running", "stages": [], "log": [], "result": None}
    serve._apply_job_event(job, {"stage": "approval", "status": "pending",
                                 "summary": "等待人工确认候选消息",
                                 "detail": {"candidates": ["SIB19"]}})
    assert job["state"] == "awaiting_approval"
    assert job["approval"]["status"] == "pending"
    assert any("approval" in row["msg"] for row in job["log"])

    serve._apply_job_event(job, {"stage": "approval", "status": "approved",
                                 "summary": "已批准", "detail": {}})
    assert job["state"] == "running"
