"""工单 C（P0）：零 LLM 秒级重校验 /api/revalidate 与自由文本编译 /api/compile-text。

两个路由的全部实现逻辑放在本模块；``serve.do_POST`` 只做一处路径挂载。

- ``/api/revalidate``：纯本地确定性校验（R1–R3 + constraints），不联网、不调模型；
  未传 ASN.1 文件时 R4 降级为 ``skipped_no_asn``，``uper_hex`` 为空列表。
- ``/api/compile-text``：把自由文本落成 benchmark 形状的用例 JSON，再入队一个任务。
"""
import json
import os
import sys
import uuid
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
_TOOLS = os.path.join(ROOT, "tools")
if _TOOLS not in sys.path:
    sys.path.insert(0, _TOOLS)

try:  # 包内安装 / 源码树直跑两种导入方式兼容
    from tools import domains, validate, validate_uper
    from tools.paths import rel_to_root
except ImportError:
    import domains
    import validate
    import validate_uper
    from paths import rel_to_root

REVALIDATE_PATH = "/api/revalidate"
COMPILE_TEXT_PATH = "/api/compile-text"


def handle(handler, path):
    """``serve.do_POST`` 挂载入口；按路径分发到两个处理器。"""
    if path == REVALIDATE_PATH:
        return _handle_revalidate(handler)
    if path == COMPILE_TEXT_PATH:
        return _handle_compile_text(handler)
    return handler._json({"error": "not_found"}, 404)


def _serve_module(handler):
    """取到运行中 serve 模块（脚本直跑 __main__ / pytest 导入 serve 两种形态兼容）。"""
    return sys.modules[handler.__class__.__module__]


def _resolve_profile(domain):
    """解析域 profile；未知域由 domains 抛 KeyError，调用方兜底成 400。"""
    key = (domain or "rrc").strip().lower()
    return domains.get(key)


def _has_checkable_content(ir):
    """IR 里至少要有 1 个非空步骤消息 / 消息载荷 / TP，否则校验器会零违规假绿。"""
    for step in ir.get("steps") or []:
        if isinstance(step, dict) and (step.get("message") or "").strip():
            return True
    for mt in ir.get("messages") or []:
        if isinstance(mt, dict) and (mt.get("message") or "").strip():
            return True
    return bool(ir.get("tp"))


def _resolve_asn_paths(handler, asn_files):
    """校验 asn_files 形状与越界；通过则返回绝对路径列表，否则直接返回 JSON 响应。"""
    if asn_files is None:
        return []
    if (not isinstance(asn_files, list)
            or not all(isinstance(p, str) and p.strip() for p in asn_files)):
        return handler._json({"error": "bad_asn_files",
                              "message": "'asn_files' must be a list of paths"}, 400)
    root = Path(ROOT).resolve()
    resolved = []
    for raw_path in asn_files:
        try:
            candidate = Path(raw_path).resolve()
        except OSError:
            return handler._json({"error": "bad_asn_path",
                                  "message": "invalid asn file path"}, 400)
        if not candidate.is_relative_to(root):
            return handler._json({"error": "bad_asn_path",
                                  "message": "asn_files must stay within repo root"}, 400)
        resolved.append(str(candidate))
    return resolved


def _handle_revalidate(handler):
    body = handler._body()
    if not isinstance(body, dict):
        return handler._json({"error": "invalid_body",
                              "message": "request body must be a JSON object"}, 400)
    ir = body.get("ir")
    if not isinstance(ir, dict):
        return handler._json({"error": "missing_ir",
                              "message": "field 'ir' must be an object"}, 400)

    raw_domain = body.get("domain") or "rrc"
    if not isinstance(raw_domain, str):
        raw_domain = "rrc"
    try:
        profile = _resolve_profile(raw_domain)
    except Exception as exc:
        return handler._json({"error": "unknown_domain",
                              "domain": raw_domain,
                              "message": str(exc)[:160]}, 400)

    if not _has_checkable_content(ir):
        return handler._json({"error": "empty_ir",
                              "message": "ir must carry at least one non-empty "
                                         "step message, message payload or TP"}, 400)

    # ASN.1 路径合法性先于符号表检查：越界路径是请求本身的错误，与本地是否
    # 备好 data/ 无关，缺数据也应当报 bad_asn_path 而不是 symbols_unavailable。
    resolved = _resolve_asn_paths(handler, body.get("asn_files"))
    if not isinstance(resolved, list):
        return resolved

    sym_path = profile["symbols"]
    if not os.path.exists(sym_path):
        return handler._json({"error": "symbols_unavailable",
                              "domain": profile["id"]}, 400)
    try:
        with open(sym_path, encoding="utf-8") as f:
            symbols = json.load(f)
    except (OSError, ValueError) as exc:
        return handler._json({"error": "symbols_unavailable",
                              "message": str(exc)[:160]}, 400)

    codec = None
    if resolved:
        try:
            codec = validate_uper.load_uper_codec(resolved)
        except Exception as exc:
            return handler._json({"error": "asn_compile_failed",
                                  "message": str(exc)[:200]}, 400)

    try:
        violations = validate.validate(ir, symbols, codec=codec)
    except Exception as exc:
        return handler._json({"error": "validate_failed",
                              "message": str(exc)[:200]}, 500)

    uper_hex = []
    if codec is not None:
        for mt in ir.get("messages") or []:
            if not isinstance(mt, dict):
                continue
            msg = (mt.get("message") or "").strip()
            payload = validate_uper.payload_from_ies(mt.get("ies"))
            if not msg or not payload:
                continue
            res = validate_uper.check_r4_uper(codec, msg, payload)
            if res.get("ok") and res.get("hex"):
                uper_hex.append(res["hex"])

    return handler._json({
        "passed": not violations,
        "violations": violations,
        "uper_hex": uper_hex,
        "r4": "ok" if codec is not None else "skipped_no_asn",
        "domain": profile["id"],
    })


def _handle_compile_text(handler):
    body = handler._body()
    if not isinstance(body, dict):
        return handler._json({"error": "invalid_body",
                              "message": "request body must be a JSON object"}, 400)
    text = body.get("text")
    if not isinstance(text, str):
        return handler._json({"error": "invalid_text",
                              "message": "field 'text' must be a string"}, 400)
    text = text.strip()
    if len(text) < 10:
        return handler._json({"error": "text_too_short",
                              "message": "text must be at least 10 characters"}, 400)

    raw_domain = body.get("domain") or "rrc"
    if not isinstance(raw_domain, str):
        raw_domain = "rrc"
    try:
        profile = _resolve_profile(raw_domain)
    except Exception as exc:
        return handler._json({"error": "unknown_domain",
                              "domain": raw_domain,
                              "message": str(exc)[:160]}, 400)

    title = body.get("title")
    title = title.strip() if isinstance(title, str) else ""
    title = title or "custom_case"

    cid = "custom-" + uuid.uuid4().hex[:8]
    bench_dir = profile["bench"]
    os.makedirs(bench_dir, exist_ok=True)
    case = {
        "case_id": cid,
        "title": title[:80],
        "inputs": {
            "test_purpose": text,
            "conformance_requirements": "",
            "pre_test_conditions": "",
        },
        "answers": {},
        "source": {"spec": "free-text", "section": ""},
    }
    case_path = os.path.join(bench_dir, cid + ".json")
    tmp = case_path + "." + uuid.uuid4().hex + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(case, f, ensure_ascii=False, indent=2)
    os.replace(tmp, case_path)

    serve_mod = _serve_module(handler)
    jid = serve_mod.start_job(cid, domain=profile["id"])
    rel = rel_to_root(case_path, serve_mod.ROOT).replace("\\", "/")
    return handler._json({"job_id": jid, "case": cid, "path": rel})
