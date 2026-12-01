"""规范切片增量对比：只挑出新增 / 文本变化 / 删除的 case，避免全量重跑模型。

文本归一化（压缩空白）后取 sha256，排版抖动不算变化。
支持两种输入：{case_id: 文本} 的 dict，或目录（读 *.json 的 inputs 文本）。
"""
from __future__ import annotations

import hashlib
import json
import os


def _norm(text) -> str:
    return " ".join(str(text or "").split())


def _hash(text) -> str:
    return hashlib.sha256(_norm(text).encode("utf-8")).hexdigest()


def diff_clauses(old_cases: dict, new_cases: dict) -> dict:
    """对比新旧规范切片，返回 {"added": [...], "changed": [...], "removed": [...]}。"""
    old_cases = old_cases or {}
    new_cases = new_cases or {}
    added = sorted(set(new_cases) - set(old_cases))
    removed = sorted(set(old_cases) - set(new_cases))
    changed = sorted(k for k in set(old_cases) & set(new_cases)
                     if _hash(old_cases[k]) != _hash(new_cases[k]))
    return {"added": added, "changed": changed, "removed": removed}


def load_cases(path) -> dict:
    """读入切片集合：目录按 case_id 取 inputs 文本；JSON 文件按原 dict。"""
    if os.path.isdir(path):
        cases = {}
        for name in sorted(os.listdir(path)):
            if not name.endswith(".json") or name.startswith("_"):
                continue
            with open(os.path.join(path, name), encoding="utf-8") as f:
                rec = json.load(f)
            if not isinstance(rec, dict):
                continue
            cid = str(rec.get("case_id") or name[:-5])
            body = rec.get("inputs") if isinstance(rec.get("inputs"), dict) else rec
            cases[cid] = json.dumps(body, ensure_ascii=False, sort_keys=True)
        return cases
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise ValueError(f"{path} 不是 {{case_id: 文本}} 结构")
    return {str(k): v for k, v in data.items()}


def format_diff(diff: dict) -> str:
    lines = [f"added={len(diff['added'])} changed={len(diff['changed'])} "
             f"removed={len(diff['removed'])}"]
    for key in ("added", "changed", "removed"):
        for cid in diff[key]:
            lines.append(f"  {key:<8} {cid}")
    return "\n".join(lines)


def main(old_path, new_path, as_json=False):
    diff = diff_clauses(load_cases(old_path), load_cases(new_path))
    if as_json:
        print(json.dumps(diff, ensure_ascii=False, indent=2))
    else:
        print(format_diff(diff))
    return diff
