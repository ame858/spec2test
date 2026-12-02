"""原生 .docx 表格解析 + TS 38.508-1 默认值兜底。

- extract_tables_from_docx：直接读 3GPP 官方 .docx 的表格 XML，消除 PDF 跨页错行；
- table_rows_to_lines：表格行拼成 extract_cases 的文本行口径（列间双空格）；
- merge_defaults：递归合并默认参数，IR 显式取值优先，缺失字段回退默认值；
- apply_message_defaults：把默认值补进 IR 消息的 ies（只补符号表已知字段，避免引入 R2）。
"""
from __future__ import annotations

import json
import os
import re

try:  # 包内安装后走这里
    from tools.paths import repo_root
except ImportError:  # 源码树直跑
    from paths import repo_root

ROOT = repo_root()


def extract_tables_from_docx(docx_path) -> list:
    """直接读取 3GPP 官方 .docx XML 表格，彻底消除 PDF 跨页错行。"""
    from docx import Document  # 延迟导入：不装 python-docx 也能加载本模块做默认值处理

    doc = Document(str(docx_path))
    tables = []
    for tbl in doc.tables:
        rows = [[cell.text.strip().replace("\n", " ") for cell in r.cells]
                for r in tbl.rows]
        if rows:
            tables.append(rows)
    return tables


def table_rows_to_lines(tables) -> list:
    """把表格行展平成文本行；列间用双空格保留列边界，供按行切分的用例解析复用。"""
    lines = []
    for table in tables or []:
        for row in table:
            cells = [c for c in row if c != ""]
            if cells:
                lines.append("  ".join(cells))
        lines.append("")
    return lines


def docx_to_lines(docx_path) -> list:
    """按文档顺序输出段落与表格行：标题/小节来自段落，信令内容来自表格。"""
    from docx import Document
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    doc = Document(str(docx_path))
    lines = []
    for child in doc.element.body.iterchildren():
        tag = str(getattr(child, "tag", ""))
        if tag.endswith("}p"):
            text = Paragraph(child, doc).text.strip()
            if text:
                lines.append(text)
        elif tag.endswith("}tbl"):
            lines.extend(table_rows_to_lines(
                [[[cell.text.strip().replace("\n", " ") for cell in row.cells]
                  for row in Table(child, doc).rows]]))
    return lines


def merge_defaults(ie_payload: dict, default_profile: dict) -> dict:
    """递归合并 TS 38.508-1 默认值：IR 显式字段优先，缺失字段回退默认值。"""
    merged = dict(default_profile or {})
    for k, v in (ie_payload or {}).items():
        if isinstance(v, dict) and isinstance(merged.get(k), dict):
            merged[k] = merge_defaults(v, merged[k])
        else:
            merged[k] = v
    return merged


def defaults_path(domain=None) -> str:
    domain = domain or os.environ.get("VERISPEC_DOMAIN") or "rrc"
    return os.path.join(ROOT, "domains", domain, "defaults", "ts38508_1.json")


def load_defaults_profile(domain=None) -> dict:
    """读域默认值文件；没有文件时返回空 dict（R4/R2 行为不受影响）。"""
    path = defaults_path(domain)
    if not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    return data if isinstance(data, dict) else {}


def _leaf(name: str) -> str:
    return re.sub(r"\[\d+\]", "", (name or "").rsplit(".", 1)[-1]).strip()


def apply_message_defaults(msg: dict, defaults: dict, symbols: dict) -> dict:
    """把 defaults[消息名] 里缺失且符号表已知的字段补进 msg["ies"]。"""
    name = (msg.get("message") or "").strip()
    profile = (defaults or {}).get(name)
    if not profile or not isinstance(profile, dict):
        return msg
    known = set((((symbols or {}).get("messages") or {}).get(name) or {}).get("fields") or [])
    if not known:
        return msg
    ies = list(msg.get("ies") or [])
    present = {_leaf(ie.get("name")) for ie in ies if isinstance(ie, dict)}
    for field, value in profile.items():
        leaf = _leaf(field)
        if leaf in present or leaf not in known:
            continue
        ies.append({"name": leaf, "value": value,
                    "condition": "default(TS 38.508-1)"})
        present.add(leaf)
    out = dict(msg)
    out["ies"] = ies
    return out
