"""仓库根定位。

源码树里直接取 tools/ 的上一级；pip 非 editable 安装（site-packages/tools）时
用环境变量 SPEC2TEST_ROOT 指回仓库根，保证 domains/、scripts/、data/ 这些
非 Python 包资源仍可定位。
"""
from __future__ import annotations

import os
from pathlib import Path


def repo_root() -> str:
    env = os.environ.get("SPEC2TEST_ROOT")
    if env and os.path.isdir(env):
        return str(Path(env).resolve())
    here = Path(__file__).resolve()
    for cand in (here.parent.parent, here.parent):
        if (cand / "domains").is_dir() or (cand / "scripts").is_dir():
            return str(cand)
    return str(here.parent.parent)


def missing_hint(what: str) -> str:
    return (f"{what} 不在当前安装目录：pip 非 editable 安装请设置 "
            f"SPEC2TEST_ROOT=<仓库根> 后重试")
