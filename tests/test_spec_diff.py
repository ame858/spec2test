"""增量编译：只挑新增/文本变化/删除，排版空白抖动不算变化。"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import cli  # noqa: E402
import spec_diff  # noqa: E402


def test_whitespace_only_is_not_change():
    diff = spec_diff.diff_clauses({"a": "SIB19  is broadcast"},
                                  {"a": "SIB19 is   broadcast"})
    assert diff == {"added": [], "changed": [], "removed": []}


def test_added_changed_removed():
    old = {"a": "one", "b": "two", "c": "three"}
    new = {"a": "one", "b": "TWO", "d": "four"}
    diff = spec_diff.diff_clauses(old, new)
    assert diff["added"] == ["d"]
    assert diff["changed"] == ["b"]
    assert diff["removed"] == ["c"]


def test_load_cases_from_dir_and_file(tmp_path):
    case_dir = tmp_path / "cases"
    case_dir.mkdir()
    (case_dir / "6.7.1.1.json").write_text(json.dumps(
        {"case_id": "6.7.1.1", "inputs": {"test_purpose": "p"}}), encoding="utf-8")
    loaded = spec_diff.load_cases(str(case_dir))
    assert "6.7.1.1" in loaded

    mapping = tmp_path / "map.json"
    mapping.write_text(json.dumps({"6.7.1.2": "text"}), encoding="utf-8")
    assert spec_diff.load_cases(str(mapping)) == {"6.7.1.2": "text"}


def test_cli_diff_json(tmp_path, capsys):
    old = tmp_path / "old.json"
    new = tmp_path / "new.json"
    old.write_text(json.dumps({"a": "one"}), encoding="utf-8")
    new.write_text(json.dumps({"a": "one", "b": "two"}), encoding="utf-8")
    assert cli.main(["diff", str(old), str(new), "--json"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["added"] == ["b"]
