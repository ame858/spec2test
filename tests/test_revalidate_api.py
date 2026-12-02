"""工单 C（P0）：/api/revalidate 零 LLM 秒级重校验 与 /api/compile-text 自由文本编译。

真实起 serve.py 子进程（独立端口 8767，不与 test_http 的 8765 / test_hitl 的 8766 冲突）。
测试期间不设置任何 API key 环境变量；临时用例文件只落在 data/benchmark/ 之下并在结束时清理。
"""
import json
import os
import pathlib
import subprocess
import sys
import time
import urllib.error
import urllib.request

import pytest

import serve

PORT = 8767

# R1/R2 依赖真实符号表（data/ 未入库，CI 是干净检出）。
# 这些用例只在本地/预置数据根时跑；无数据时的降级契约另有专门用例。
_SYMBOLS_DIR = pathlib.Path(serve.ROOT) / "data" / "symbols"
NEEDS_SYMBOLS = pytest.mark.skipif(
    not _SYMBOLS_DIR.is_dir(),
    reason="需要本地 data/symbols（仓库未入库，CI 不提供）",
)
NO_SYMBOLS = pytest.mark.skipif(
    _SYMBOLS_DIR.is_dir(),
    reason="仅在干净检出（无 data/symbols）时验证降级契约",
)

# 记录测试期间由 /api/compile-text 落盘的临时用例 JSON（相对仓库根路径）
_CUSTOM_CASES = []


def _request(url, data=None):
    body = json.dumps(data).encode() if data is not None else None
    req = urllib.request.Request(
        url, data=body,
        headers={"Content-Type": "application/json"} if data is not None else {},
        method="POST" if data is not None else "GET",
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8")
        try:
            return e.code, json.loads(raw)
        except ValueError:
            return e.code, {}


@pytest.fixture(scope="module")
def base():
    env = dict(os.environ)
    # 显式剥掉可能存在的模型密钥，证明整条链路零 LLM、零联网依赖
    for key in ("LLM_API_KEY", "ANTHROPIC_API_KEY"):
        env.pop(key, None)
    proc = subprocess.Popen(
        [sys.executable, "scripts/serve.py", "--port", str(PORT), "--no-browser"],
        cwd=serve.ROOT, env=env,
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    url = "http://127.0.0.1:%d" % PORT
    try:
        for _ in range(60):
            try:
                if _request(url + "/api/health")[0] == 200:
                    break
            except Exception:
                pass
            time.sleep(0.1)
        yield url
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()


@pytest.fixture(scope="module", autouse=True)
def _cleanup_custom_cases():
    yield
    for rel in _CUSTOM_CASES:
        p = os.path.join(serve.ROOT, rel)
        try:
            os.remove(p)
        except OSError:
            pass
    # 兜底：清理本模块可能遗留的 custom-* 用例，不触碰既有 benchmark 用例
    bench = os.path.join(serve.ROOT, "data", "benchmark")
    if os.path.isdir(bench):
        for dirpath, _dirs, names in os.walk(bench):
            for n in names:
                if n.startswith("custom-") and n.endswith(".json"):
                    try:
                        os.remove(os.path.join(dirpath, n))
                    except OSError:
                        pass


def test_no_api_key_env():
    """测试进程本身不得携带模型密钥。"""
    assert not os.environ.get("LLM_API_KEY")
    assert not os.environ.get("ANTHROPIC_API_KEY")


@NEEDS_SYMBOLS
def test_revalidate_without_asn_is_fast(base):
    ir = {
        "case_id": "revalidate-smoke",
        "steps": [{
            "st": 1, "actor": "SS", "direction": "S->U",
            "message": "SIB19", "tp_ref": [1],
        }],
        "messages": [],
        "tp": [{"index": 1}],
    }
    t0 = time.perf_counter()
    code, body = _request(base + "/api/revalidate", {"domain": "rrc", "ir": ir})
    elapsed = time.perf_counter() - t0
    assert code == 200
    assert body["r4"] == "skipped_no_asn"
    assert body["uper_hex"] == []
    assert body["passed"] is True
    assert body["violations"] == []
    assert elapsed < 1.0
    # 零 LLM 痕迹：响应里不得出现模型字段
    assert "model" not in body
    assert body["domain"] == "rrc"


def test_revalidate_rejects_empty_ir(base):
    """空 IR 不得假绿：没有任何可校验单元时必须 400，而不是 passed=True。"""
    code, body = _request(base + "/api/revalidate",
                          {"domain": "rrc", "ir": {"steps": [], "messages": [], "tp": []}})
    assert code == 400
    assert body["error"] == "empty_ir"
    # 只有空白消息的步骤同样不算可校验内容
    code, body = _request(base + "/api/revalidate",
                          {"domain": "rrc", "ir": {"steps": [{"st": 1, "message": "   "}]}})
    assert code == 400
    assert body["error"] == "empty_ir"


@NEEDS_SYMBOLS
def test_revalidate_invalid_ir_rejected(base):
    ir = {
        "case_id": "revalidate-bad",
        "steps": [{
            "st": 1, "actor": "SS", "direction": "S->U",
            "message": "TotallyUnknownMessageXYZ", "tp_ref": [1],
        }],
        "messages": [],
        "tp": [{"index": 1}],
    }
    code, body = _request(base + "/api/revalidate", {"domain": "rrc", "ir": ir})
    assert code == 200
    assert body["passed"] is False
    assert body["violations"]
    rules = {v.get("rule") for v in body["violations"]}
    assert "R1" in rules
    # 结构化问题原样透出：含路径与描述
    assert all("path" in v and ("detail" in v or "msg" in v) for v in body["violations"])


@NO_SYMBOLS
def test_revalidate_degrades_without_symbols(base):
    """干净检出（无 data/symbols）时的契约：明确报缺数据，不得假装通过。"""
    ir = {
        "case_id": "revalidate-nodata",
        "steps": [{"st": 1, "actor": "SS", "direction": "S->U",
                   "message": "SIB19", "tp_ref": [1]}],
        "messages": [],
        "tp": [{"index": 1}],
    }
    code, body = _request(base + "/api/revalidate", {"domain": "rrc", "ir": ir})
    assert code == 400
    assert body["error"] == "symbols_unavailable"
    assert body["domain"] == "rrc"


@NO_SYMBOLS
def test_revalidate_checks_asn_path_before_symbols(base):
    """越界路径属于请求错误，缺符号表也必须先报 bad_asn_path。"""
    ir = {"case_id": "x", "steps": [{"st": 1, "message": "SIB1"}], "tp": [{"index": 1}]}
    code, body = _request(base + "/api/revalidate",
                          {"domain": "rrc", "ir": ir, "asn_files": ["/etc/passwd"]})
    assert code == 400
    assert body["error"] == "bad_asn_path"


def test_revalidate_rejects_bad_body(base):
    # 请求体不是对象（JSON 数组）
    code, body = _request(base + "/api/revalidate", [1, 2, 3])
    assert code == 400
    assert body["error"] in ("invalid_body", "missing_ir")
    # 缺 ir
    code, body = _request(base + "/api/revalidate", {"domain": "rrc"})
    assert code == 400
    assert body["error"] == "missing_ir"
    # 未知域
    code, body = _request(base + "/api/revalidate", {"domain": "no_such_domain", "ir": {}})
    assert code == 400
    assert body["error"] == "unknown_domain"


def test_compile_text_queues_pollable_job(base):
    text = ("Step 1: SS transmits SIB1 and SIB19 on the NTN cell. "
            "Step 2: UE acquires the system information blocks and monitors paging.")
    code, body = _request(base + "/api/compile-text",
                          {"domain": "rrc", "title": "custom_case", "text": text})
    assert code == 200
    jid = body["job_id"]
    assert jid
    assert body["case"].startswith("custom-")
    assert body["path"].startswith("data/benchmark/")
    _CUSTOM_CASES.append(body["path"])
    # 响应本身不携带模型调用痕迹
    assert "model" not in body

    # 轮询任务：不得一直 404
    job = None
    for _ in range(50):
        code, job = _request(base + "/api/job/" + jid)
        if code == 200:
            break
        time.sleep(0.2)
    assert code == 200
    assert job["id"] == jid
    assert job["case"] == body["case"]


def test_compile_text_rejects_short_text(base):
    code, body = _request(base + "/api/compile-text",
                          {"domain": "rrc", "text": "short"})
    assert code == 400
    assert body["error"] == "text_too_short"


def test_revalidate_rejects_asn_outside_repo(base):
    ir = {
        "case_id": "path-guard",
        "steps": [{"st": 1, "actor": "SS", "direction": "S->U",
                   "message": "SIB19", "tp_ref": [1]}],
        "messages": [],
        "tp": [{"index": 1}],
    }
    code, body = _request(base + "/api/revalidate",
                          {"domain": "rrc", "ir": ir,
                           "asn_files": ["/etc/passwd"]})
    assert code == 400
    assert body["error"] == "bad_asn_path"
