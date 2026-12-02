"""R4：ASN.1 UPER 真实二进制试编码校验。

思路：把 IR 里带具体取值的 IE 拼成 payload，交给 asn1tools 按 UPER 编码；
编码成功即说明类型、取值范围与必填项在 ASN.1 层面自洽，失败则把编码器的
原始报错（字段名/取值）回传给生成-校验-修复闭环。

无 ASN.1 源文件时 R4 不启用（validate.py 不传 codec），不改变既有 R1–R3 行为。
"""
from __future__ import annotations

import re
from pathlib import Path

import asn1tools


def load_uper_codec(asn_files):
    """编译一组 .asn 文件为 UPER 编解码器；路径可为 str / Path。"""
    files = [str(Path(p)) for p in asn_files]
    if not files:
        raise ValueError("asn_files 为空")
    return asn1tools.compile_files(files, "uper")


def coerce_value(value):
    """把 IR 里的字符串取值还原成 ASN.1 编码器可接受的原生类型。"""
    if isinstance(value, (bool, int, float)):
        return value
    s = str(value).strip()
    low = s.lower()
    if low in ("true", "false"):
        return low == "true"
    if re.fullmatch(r"-?\d+", s):
        return int(s)
    if re.fullmatch(r"-?\d+\.\d+", s):
        return float(s)
    return s


TOKEN = re.compile(r"^([^\[\]]+)((?:\[\d+\])*)$")

# 人行可读占位符，不能进 UPER 编码器（与 payload_from_ies docstring 对齐）
PLACEHOLDERS = {"tbd", "t.b.d", "t.b.d.", "n/a", "na", "n.a.", "?", "??",
                "none", "null", "-", "—", "not present"}


def _set_path(root, path, value):
    """按点路径写入嵌套结构：ntn-Config.ephemerisInfo -> {"ntn-Config": {...}}。

    3GPP 的 SEQUENCE/CHOICE 在 asn1tools 里必须传嵌套 dict，不能把叶子拍平；
    [n] 段按列表下标处理，兼容 SEQUENCE OF。
    """
    tokens = [t for t in str(path).split(".") if t]
    cur = root
    for i, tok in enumerate(tokens):
        m = TOKEN.match(tok)
        if not m:
            continue
        name, subs = m.group(1), m.group(2)
        last = i == len(tokens) - 1
        indexes = [int(x) for x in re.findall(r"\[(\d+)\]", subs)]
        if indexes:
            lst = cur.setdefault(name, [])
            pos = indexes[0]
            while len(lst) <= pos:
                lst.append({})
            if last:
                lst[pos] = value
            else:
                cur = lst[pos]
        elif last:
            cur[name] = value
        else:
            cur = cur.setdefault(name, {})


def payload_from_ies(ies):
    """[{name, value}] -> 嵌套 payload；空值/占位值不参与编码。"""
    payload = {}
    for ie in ies or []:
        name = (ie.get("name") or "").strip()
        if not name:
            continue
        raw = ie.get("value")
        if raw is None or str(raw).strip() == "":
            continue
        if str(raw).strip().lower() in PLACEHOLDERS:
            continue
        _set_path(payload, name, coerce_value(raw))
    return payload


def _mismatch(sent, got, prefix=""):
    """UPER 编码是有损的（越界整数会按位宽回绕），用解码回读比对抓取值范围问题。"""
    if isinstance(sent, dict) and isinstance(got, dict):
        for key, val in sent.items():
            if key not in got:
                return f"{prefix}{key}: 编码后丢失"
            bad = _mismatch(val, got[key], f"{prefix}{key}.")
            if bad:
                return bad
        return ""
    if isinstance(sent, list) and isinstance(got, list):
        if len(sent) != len(got):
            return f"{prefix or '<root>'}: 列表长度 {len(sent)} -> {len(got)}"
        for i, (a, b) in enumerate(zip(sent, got)):
            bad = _mismatch(a, b, f"{prefix}[{i}].")
            if bad:
                return bad
        return ""
    if sent != got:
        return f"{prefix or '<root>'}: 写入 {sent!r} 回读 {got!r}"
    return ""


def check_r4_uper(codec, msg_name: str, payload: dict) -> dict:
    """R4: 尝试按 3GPP UPER 编码为真实比特流，校验类型、取值范围与必填项。"""
    try:
        raw = codec.encode(msg_name, payload)
        bad = _mismatch(payload, codec.decode(msg_name, raw))
        if bad:
            return {"rule": "R4", "ok": False, "msg": msg_name,
                    "error": f"取值超出 ASN.1 约束: {bad}"}
        return {"rule": "R4", "ok": True, "msg": msg_name,
                "hex": raw.hex(), "bytes": len(raw)}
    except Exception as exc:  # 编码器报错即违规，保留原文供修复闭环使用
        return {"rule": "R4", "ok": False, "msg": msg_name, "error": str(exc)}


def r4_violations(codec, messages) -> list[dict]:
    """对每条带具体取值的消息跑 R4，返回 validate.py 口径的违规列表。"""
    out = []
    if codec is None:
        return out
    for mt in messages or []:
        msg = (mt.get("message") or "").strip()
        payload = payload_from_ies(mt.get("ies"))
        if not msg or not payload:
            continue
        res = check_r4_uper(codec, msg, payload)
        if not res.get("ok"):
            out.append({"rule": "R4", "path": f"messages[{msg}]",
                        "detail": f"UPER encode failed: {res.get('error')}"})
    return out
