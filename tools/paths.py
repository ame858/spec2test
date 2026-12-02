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


def rel_to_root(path: str, root: str | None = None) -> str:
    """相对仓库根；跨盘符/跨挂载时退回绝对路径。

    Windows 上 os.path.relpath 遇到不同盘符会抛 ValueError（测试临时目录常在
    D:/E:，仓库在 C:），把一件纯粹的“显示路径”变成崩溃。路径只要能被
    read_json 之类接受即可，因此这里降级为绝对路径而不是抛错。
    """
    root = root or repo_root()
    try:
        return os.path.relpath(path, root)
    except ValueError:
        return os.path.abspath(path)


def missing_hint(what: str) -> str:
    return (f"{what} 不在当前安装目录：pip 非 editable 安装请设置 "
            f"SPEC2TEST_ROOT=<仓库根> 后重试")
