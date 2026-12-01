"""从 3GPP ASN.1 文本抽取消息字段集合（V3：类型引用图 + 递归展开）。

流程：
1) 解析：优先 `asn1tools.parse_string`（语法级解析，不解析 import / 值引用）；
   解析失败时退回内建花括号扫描器——3GPP PDF 抽出的排版常被折断
   （`ENUMERATED{true}`、列序错乱、跨行折断），asn1tools 会直接拒绝。
2) 建图：所有 `Name ::= <类型>` 归一成同一节点表示：
   {"kind": "SEQUENCE|SET|CHOICE|ENUMERATED|SEQUENCE OF|SET OF|REF|<标量>",
    "members": [{"name": str|None, "node": node}], "element": node|None, "ref": str|None}
3) 展开：从目标消息出发做图遍历，visited 防环、深度上限、节点预算；
   收集全部可达字段名（fields）与路径（paths）。
4) 输出：fields 与 global_identifiers 都来自展开结果；`--keep-existing`
   时合并旧符号表字段，保证 PDF 抽取残缺的消息（如 SIB19）不退化。

不做：import 解析、参数化类型实例化、值约束求解——这些不影响字段名收集。

用法：
    python build_symbols.py <asn1.txt> <symbols.json>
    python build_symbols.py <asn1.txt> <symbols.json> --engine scanner --no-keep-existing
"""
import argparse
import json
import os
import re
import sys

try:  # 依赖缺失时仍然可用内建扫描器
    import asn1tools
except Exception:  # pragma: no cover
    asn1tools = None

TARGETS = ["SIB1", "SIB2", "SIB4", "SIB5", "SIB19", "SIB25", "Paging"]
KNOWN_UNCOVERED = ["SystemInformationBlockType1", "SystemInformationBlockType3",
                   "SystemInformationBlockType24", "SystemInformationBlockType33",
                   "REGISTRATION"]
MAX_DEPTH = 6
MAX_NODES = 50000
MAX_TAIL = 60000
MAX_INLINE_DEPTH = 10

SCALARS = {
    "INTEGER", "BOOLEAN", "BIT STRING", "OCTET STRING", "NULL", "REAL",
    "OBJECT IDENTIFIER", "RELATIVE-OID", "ANY", "OPEN TYPE",
    "UTF8String", "IA5String", "NumericString", "PrintableString",
    "VisibleString", "BMPString", "GeneralString", "TeletexString",
    "VideotexString", "GraphicString", "UniversalString", "UTCTime",
    "GeneralizedTime", "ObjectDescriptor", "EXTERNAL", "EMBEDDED PDV",
}
CONTAINERS = ("SEQUENCE", "SET", "CHOICE")
ARRAYS = ("SEQUENCE OF", "SET OF")

COMMENT = re.compile(r"--[^\n]*")
DEF_HEAD = re.compile(r"(?m)^[ \t]*([A-Za-z][A-Za-z0-9-]*)[ \t]*::=[ \t]*")
MEMBER = re.compile(r"^([a-z][A-Za-z0-9]*(?:-[A-Za-z0-9]+)*)[ \t\r\n]+([\s\S]+)$")


def node(kind, members=None, element=None, ref=None):
    return {"kind": kind, "members": members or [], "element": element, "ref": ref}


def strip_comments(text):
    return COMMENT.sub("", text or "")


def wrap_module(text):
    """给裸 ASN.1 片段补一个模块头，供 asn1tools 做语法级解析。"""
    if re.search(r"\bDEFINITIONS\b[\s\S]{0,120}::=\s*BEGIN", text):
        return text
    return "VERISPEC-MODULE DEFINITIONS AUTOMATIC TAGS ::= BEGIN\n" + text + "\nEND\n"


# ---------------------------------------------------------------- asn1tools

def from_ast(ast_node):
    """asn1tools.parse_string 的 AST 节点 → 统一节点。"""
    ast_node = ast_node or {}
    kind = ast_node.get("type")
    if kind in CONTAINERS:
        # 扩展标记 `...` 在 AST 里是 None，跳过
        members = [{"name": m.get("name"), "node": from_ast(m)}
                   for m in (ast_node.get("members") or []) if isinstance(m, dict)]
        return node(kind, members=members)
    if kind in ARRAYS:
        return node(kind, element=from_ast(ast_node.get("element") or {}))
    if kind == "ENUMERATED":
        return node("ENUMERATED")
    if isinstance(kind, str) and re.fullmatch(r"[A-Z][A-Za-z0-9-]*", kind) and kind not in SCALARS:
        return node("REF", ref=kind)
    return node(kind or "UNKNOWN")


def parse_asn1tools(text):
    if asn1tools is None:
        return None
    try:
        ast = asn1tools.parse_string(wrap_module(strip_comments(text)))
    except Exception:
        return None
    defs = {}
    for module in (ast or {}).values():
        for name, ast_node in (module.get("types") or {}).items():
            defs[name] = from_ast(ast_node)
    return defs or None


# ------------------------------------------------------------------ scanner

def balanced_body(text, brace_idx):
    depth = 0
    for i in range(brace_idx, len(text)):
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                return text[brace_idx + 1:i], i
    return text[brace_idx + 1:], len(text)


def split_top_level(body):
    parts, depth, start = [], 0, 0
    for i, ch in enumerate(body):
        if ch in "({[":
            depth += 1
        elif ch in ")}]":
            depth = max(0, depth - 1)
        elif ch == "," and depth == 0:
            parts.append(body[start:i])
            start = i + 1
    parts.append(body[start:])
    return parts


def parse_type(spec, depth=0):
    """类型表达式 → 统一节点；只关心名字可达性。"""
    s = (spec or "").strip()
    s = re.sub(r"\s+OPTIONAL\s*$", "", s)
    s = re.sub(r"\s+DEFAULT\b[\s\S]*$", "", s)
    s = s.strip()
    if not s:
        return node("UNKNOWN")
    if depth > MAX_INLINE_DEPTH:
        return node("UNKNOWN")

    for kw in ("SEQUENCE", "SET", "CHOICE"):
        if s.startswith(kw):
            head = s.split("{", 1)[0]
            if re.search(r"\bOF\b", head):
                m = re.search(r"\bOF\b\s+([A-Za-z][A-Za-z0-9-]*)", s)
                if m:
                    return node(kw + " OF", element=node("REF", ref=m.group(1)))
                return node(kw + " OF")
            if "{" in s:
                body, _ = balanced_body(s, s.index("{"))
                return node(kw, members=parse_members(body, depth + 1))
            return node(kw)
    if s.startswith("ENUMERATED"):
        return node("ENUMERATED")
    m = re.match(r"([A-Z][A-Za-z0-9-]*)", s)
    if m and m.group(1) not in SCALARS:
        return node("REF", ref=m.group(1))
    return node("SCALAR")


def parse_members(body, depth=0):
    members = []
    for seg in split_top_level(body):
        seg = seg.strip()
        if not seg or seg == "...":
            continue
        seg = re.sub(r"^\[\[\s*", "", seg)
        seg = re.sub(r"\s*\]\]$", "", seg).strip()
        if not seg or seg.startswith("..."):
            continue
        m = MEMBER.match(seg)
        if not m:
            continue
        name, rest = m.group(1), m.group(2)
        if name in ("true", "false"):
            continue
        members.append({"name": name, "node": parse_type(rest, depth)})
    return members


def parse_def_tail(tail):
    s = (tail or "").lstrip()
    if not s:
        return node("UNKNOWN")
    for kw in ("SEQUENCE", "SET", "CHOICE", "ENUMERATED"):
        if s.startswith(kw):
            if kw == "ENUMERATED":
                return node("ENUMERATED")
            head = s.split("{", 1)[0]
            if re.search(r"\bOF\b", head):
                m = re.search(r"\bOF\b\s+([A-Za-z][A-Za-z0-9-]*)", s)
                return node(kw + " OF",
                            element=node("REF", ref=m.group(1)) if m else None)
            if "{" in s:
                body, _ = balanced_body(s, s.index("{"))
                return node(kw, members=parse_members(body))
            return node(kw)
    m = re.match(r"([A-Z][A-Za-z0-9-]*)", s)
    if m and m.group(1) not in SCALARS:
        return node("REF", ref=m.group(1))
    return node("SCALAR")


def _size(n, depth=0):
    if depth > 6:
        return 0
    total = 1
    for _, child in iter_children(n):
        total += _size(child, depth + 1)
    return total


def parse_scanner(text):
    matches = list(DEF_HEAD.finditer(text))
    defs = {}
    for i, m in enumerate(matches):
        name = m.group(1)
        stop = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        tail = text[m.end():min(stop, m.end() + MAX_TAIL)]
        parsed = parse_def_tail(tail)
        prev = defs.get(name)
        if prev is None or _size(parsed) > _size(prev):
            defs[name] = parsed
    return defs


# ------------------------------------------------------------------- graph

def iter_children(n):
    kind = n.get("kind")
    if kind in CONTAINERS:
        for member in n.get("members") or []:
            yield member.get("name"), (member.get("node") or {})
    elif kind in ARRAYS:
        yield None, (n.get("element") or {})


def reachable(defs, root, max_depth=MAX_DEPTH):
    """从 root 做图遍历；visited 防环，返回 (fields, paths)。"""
    if root not in defs:
        return [], []
    fields, paths = set(), set()
    visited = {root}
    stack = [(defs[root], root, 1)]
    budget = MAX_NODES
    while stack and budget > 0:
        current, prefix, depth = stack.pop()
        budget -= 1
        for name, child in iter_children(current):
            child_prefix = prefix
            if name:
                fields.add(name)
                child_prefix = (prefix + "." + name) if prefix else name
                paths.add(child_prefix)
            kind = child.get("kind")
            if kind == "REF":
                ref = child.get("ref")
                if ref in defs and ref not in visited and depth < max_depth:
                    visited.add(ref)
                    stack.append((defs[ref], child_prefix, depth + 1))
            elif kind in CONTAINERS or kind in ARRAYS:
                stack.append((child, child_prefix, depth + 1))
    return sorted(fields), sorted(paths)


def declared_names(defs):
    """所有定义里显式声明的字段名（不跟随引用）。"""
    out = set()
    for root in defs.values():
        stack = [root]
        seen = 0
        while stack and seen < MAX_NODES:
            seen += 1
            current = stack.pop()
            for name, child in iter_children(current):
                if name:
                    out.add(name)
                if child.get("kind") in CONTAINERS or child.get("kind") in ARRAYS:
                    stack.append(child)
    return out


def resolve(defs, name):
    for cand in (name, name + "-r17", name + "-r18", name + "-r19"):
        if cand in defs:
            return cand
    return None


def fallback_fields(text, name):
    """排版被打散时的兜底：在 TAG 区域里扫字段名。"""
    idx = text.find("-- TAG-" + (name or "") + "-START")
    if idx < 0:
        idx = text.find((name or "") + " ::=")
    if idx < 0:
        return []
    stop = text.find("-- ASN1STOP", idx)
    region = text[idx:stop if stop > 0 else idx + 9000]
    pat = re.compile(r"^\s{0,40}([a-z][A-Za-z0-9]*(?:-[A-Za-z0-9]+)*)\s", re.M)
    return sorted({m.group(1) for m in pat.finditer(region)})


# ------------------------------------------------------------------ driver

def default_targets():
    """抽取目标优先取域配置（domains/<id>/domain.yaml::symbols_targets）。"""
    try:
        import domains
        return list(domains.get(None).get("symbols_targets") or TARGETS)
    except Exception:
        return list(TARGETS)


def collect(text, targets=None, max_depth=MAX_DEPTH, engine="auto", source=""):
    targets = list(targets or default_targets())
    cleaned = strip_comments(text)
    defs, used = None, ""
    if engine in ("auto", "asn1tools"):
        defs = parse_asn1tools(text)
        if defs:
            used = "asn1tools"
    if not defs and engine in ("auto", "scanner"):
        defs = parse_scanner(cleaned)
        used = "scanner"
    defs = defs or {}

    out = {"meta": {"source": source or "ASN.1 input", "defs_parsed": len(defs),
                    "max_depth": max_depth, "engine": used or "none",
                    "targets": targets},
           "messages": {}, "known_uncovered": list(KNOWN_UNCOVERED),
           "manual_review_added": []}

    for name in targets:
        resolved = resolve(defs, name)
        fields, paths = reachable(defs, resolved, max_depth) if resolved else ([], [])
        kind = (defs.get(resolved) or {}).get("kind") if resolved else None
        if len(fields) < 10:
            extra = fallback_fields(cleaned, resolved or name)
            fields = sorted(set(fields) | set(extra))
            paths = sorted(set(paths) | {(name + "." + f) for f in extra})
            kind = kind or "fallback"
        out["messages"][name] = {"kind": kind or "fallback", "definition": resolved,
                                 "fields": fields, "paths": paths}

    gids = set(declared_names(defs))
    for entry in out["messages"].values():
        gids |= set(entry["fields"])
    out["global_identifiers"] = sorted(gids)
    out["all_definitions"] = sorted(defs)
    out["all_defined_names"] = sorted(defs)
    out["meta"]["global_identifiers"] = len(out["global_identifiers"])
    return out


def merge_existing(out, old, targets):
    """合并旧符号表：PDF 抽取残缺的消息不因重建而退化。"""
    merged = 0
    for name in targets:
        prev = (old.get("messages") or {}).get(name) or {}
        cur = out["messages"].get(name)
        if not cur or not prev:
            continue
        before = len(cur["fields"])
        cur["fields"] = sorted(set(cur["fields"]) | set(prev.get("fields") or []))
        cur["paths"] = sorted(set(cur.get("paths") or []) | set(prev.get("paths") or []))
        merged += len(cur["fields"]) - before
    # 非目标消息（LTE 子集、别名表等）原样保留
    for name, prev in (old.get("messages") or {}).items():
        out["messages"].setdefault(name, prev)
    for key in ("message_aliases", "non_message_patterns", "manual_review_by_message"):
        if key in old and key not in out:
            out[key] = old[key]
    out["known_uncovered"] = sorted(set(out.get("known_uncovered") or [])
                                    | set(old.get("known_uncovered") or []))
    out["global_identifiers"] = sorted(set(out["global_identifiers"])
                                       | set(old.get("global_identifiers") or []))
    out["meta"]["merged_fields"] = merged
    return out


def main(txt_path, out_path, targets=None, max_depth=MAX_DEPTH, engine="auto",
         keep_existing=True, source="TS 38.331 v19.4.0"):
    with open(txt_path, encoding="utf-8", errors="replace") as f:
        text = f.read()
    resolved = list(targets or default_targets())
    out = collect(text, targets=resolved, max_depth=max_depth, engine=engine, source=source)
    if keep_existing and os.path.exists(out_path):
        try:
            with open(out_path, encoding="utf-8") as f:
                old = json.load(f)
            out = merge_existing(out, old, resolved)
        except Exception:
            pass
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)

    print("defs=%d engine=%s" % (out["meta"]["defs_parsed"], out["meta"]["engine"]))
    for name in resolved:
        entry = out["messages"][name]
        print("%-16s%-12s fields=%4d paths=%5d"
              % (name, entry["kind"] or "-", len(entry["fields"]), len(entry["paths"])))
    return out


def cli(argv=None):
    ap = argparse.ArgumentParser(description="ASN.1 → 符号表")
    ap.add_argument("txt_path")
    ap.add_argument("out_path")
    ap.add_argument("--engine", default="auto", choices=["auto", "asn1tools", "scanner"])
    ap.add_argument("--max-depth", type=int, default=MAX_DEPTH)
    ap.add_argument("--targets", default="", help="逗号分隔，默认内置 7 个 RRC 消息")
    ap.add_argument("--no-keep-existing", action="store_true")
    ap.add_argument("--source", default="TS 38.331 v19.4.0")
    a = ap.parse_args(argv)
    targets = [t.strip() for t in a.targets.split(",") if t.strip()] or None
    main(a.txt_path, a.out_path, targets=targets, max_depth=a.max_depth,
         engine=a.engine, keep_existing=not a.no_keep_existing, source=a.source)
    return 0


if __name__ == "__main__":
    sys.exit(cli())
