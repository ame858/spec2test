"""技能库：skills/common/*.md（默认继承层）+ domains/<id>/skills/*.md（域专属）。

技能是给智能体读的过程说明，不是可执行代码；正文按“判断顺序 / 修复 / 判据 / 不要做”组织。
同名技能以域内版本优先，公共层兜底。
"""
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
COMMON_DIR = os.path.join(ROOT, "skills", "common")
LEGACY_DIR = os.path.join(ROOT, "skills")


def _parse(text):
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n(.*)$", text, re.S)
    if not m:
        return {}, text.strip()
    meta = {}
    for line in m.group(1).splitlines():
        if ":" in line:
            key, val = line.split(":", 1)
            meta[key.strip()] = val.strip()
    return meta, m.group(2).strip()


def _dirs(domain=None):
    dirs = []
    try:
        import domains
        dirs.append(domains.get(domain).get("skills_dir"))
    except Exception:
        pass
    dirs.append(COMMON_DIR)
    dirs.append(LEGACY_DIR)      # 兼容：根目录散置的旧技能文件
    return [d for d in dirs if d and os.path.isdir(d)]


def _files(domain=None):
    seen, out = set(), []
    for d in _dirs(domain):
        for n in sorted(os.listdir(d)):
            if not n.endswith(".md") or n in seen:
                continue
            seen.add(n)
            out.append(os.path.join(d, n))
    return out


def list_skills(domain=None):
    out = []
    for path in _files(domain):
        try:
            with open(path, encoding="utf-8") as f:
                meta, body = _parse(f.read())
        except Exception:
            continue
        out.append({"name": meta.get("name") or os.path.basename(path)[:-3],
                    "description": meta.get("description", ""),
                    "when": meta.get("when", ""),
                    "chars": len(body)})
    return out


def get_skill(name, domain=None):
    key = (name or "").strip().lower()
    if not key:
        return None
    for path in _files(domain):
        try:
            with open(path, encoding="utf-8") as f:
                meta, body = _parse(f.read())
        except Exception:
            continue
        skill_name = (meta.get("name") or os.path.basename(path)[:-3]).lower()
        if key in (skill_name, os.path.basename(path)[:-3].lower()):
            return {"name": skill_name, "description": meta.get("description", ""),
                    "when": meta.get("when", ""), "body": body}
    return None
