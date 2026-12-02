"""打包与导入契约：依赖齐全、tools 可按标准包导入、根目录可被环境变量重定向。"""
import json
import os
import subprocess
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import paths  # noqa: E402


def _pyproject():
    with open(ROOT / "pyproject.toml", "rb") as f:
        return tomllib.load(f)


def test_pyproject_declares_runtime_deps():
    deps = " ".join(_pyproject()["project"]["dependencies"]).lower()
    for name in ("python-docx", "jinja2", "asn1tools", "pyyaml", "pdfplumber"):
        assert name in deps, name


def test_tools_import_as_standard_package():
    """P0-2 回归：不依赖 cli.py 的 sys.path 注入，直接 from tools import validate 必须可用。"""
    env = dict(os.environ, PYTHONPATH=str(ROOT))
    proc = subprocess.run(
        [sys.executable, "-c",
         "from tools import validate, validate_uper, validate_fsm, codegen_ttcn3;"
         "print('ok')"],
        cwd=str(ROOT), env=env, capture_output=True, text=True, timeout=120,
    )
    assert proc.returncode == 0, proc.stderr
    assert "ok" in proc.stdout


def test_repo_root_honours_env(monkeypatch, tmp_path):
    monkeypatch.setenv("SPEC2TEST_ROOT", str(tmp_path))
    assert paths.repo_root() == str(tmp_path.resolve())


def test_cli_root_is_repo(tmp_path):
    env = dict(os.environ, PYTHONPATH=str(ROOT), SPEC2TEST_ROOT=str(tmp_path))
    proc = subprocess.run(
        [sys.executable, "-c", "from tools import cli; print(cli.ROOT)"],
        cwd=str(ROOT), env=env, capture_output=True, text=True, timeout=120,
    )
    assert proc.returncode == 0, proc.stderr
    assert proc.stdout.strip() == str(tmp_path.resolve())
