"""distill_skills：从历史修复轨迹中蒸馏确定性规则。"""
import json

import distill_skills


def _satellite():
    return {"msg": "satellite orbit field should use ephemeris",
            "bad_field": "satelliteOrbit",
            "fixed_field": "ephemerisInfo-r17"}


def _oneoff():
    return {"msg": "transient mismatch",
            "bad_field": "t314",
            "fixed_field": "t320"}


def test_distills_repeated_rule_and_drops_oneoff():
    traces = [_satellite(), _satellite(), _oneoff()]
    rules = distill_skills.distill_repair_rules(traces)

    assert len(rules) == 1
    assert rules[0] == {
        "msg": "satellite orbit field should use ephemeris",
        "replace": "satelliteOrbit",
        "with": "ephemerisInfo-r17",
        "hits": 2,
    }


def test_min_hits_three_yields_empty():
    traces = [_satellite(), _satellite(), _oneoff()]
    assert distill_skills.distill_repair_rules(traces, min_hits=3) == []


def test_ignores_same_field():
    record = {"msg": "no-op rename", "bad_field": "x", "fixed_field": "x"}
    assert distill_skills.distill_repair_rules([record, record]) == []


def test_skips_non_dict_and_missing_fields():
    traces = [
        None,
        "not-a-dict",
        42,
        ["list", "element"],
        {"msg": "missing bad_field", "fixed_field": "b"},
        {"bad_field": "a", "fixed_field": "b"},
        {"msg": "", "bad_field": "", "fixed_field": "b"},
        _satellite(),
        _satellite(),
    ]
    rules = distill_skills.distill_repair_rules(traces)

    assert len(rules) == 1
    assert rules[0]["hits"] == 2
    assert rules[0]["replace"] == "satelliteOrbit"


def test_none_and_empty_input():
    assert distill_skills.distill_repair_rules(None) == []
    assert distill_skills.distill_repair_rules([]) == []


def test_output_order_is_stable():
    traces = [
        {"msg": "beta", "bad_field": "b", "fixed_field": "b2"},
        {"msg": "alpha", "bad_field": "a", "fixed_field": "a2"},
        {"msg": "beta", "bad_field": "b", "fixed_field": "b2"},
        {"msg": "alpha", "bad_field": "a", "fixed_field": "a2"},
        {"msg": "gamma", "bad_field": "g", "fixed_field": "g2"},
    ]

    first = distill_skills.distill_repair_rules(traces, min_hits=1)
    second = distill_skills.distill_repair_rules(list(reversed(traces)), min_hits=1)

    assert first == second
    # hits=2 的规则在前，按 msg 字典序；hits=1 的偶发规则在最后。
    assert [r["msg"] for r in first] == ["alpha", "beta", "gamma"]


def test_main_cli(tmp_path, capsys):
    traces = [_satellite(), _satellite(), _oneoff()]
    src = tmp_path / "traces.json"
    src.write_text(json.dumps(traces, ensure_ascii=False), encoding="utf-8")

    rc = distill_skills.main([str(src)])
    assert rc == 0

    rules = json.loads(capsys.readouterr().out)
    assert rules == [{
        "msg": "satellite orbit field should use ephemeris",
        "replace": "satelliteOrbit",
        "with": "ephemerisInfo-r17",
        "hits": 2,
    }]


def test_main_cli_min_hits_and_out_file(tmp_path):
    traces = [_satellite(), _satellite()]
    src = tmp_path / "traces.json"
    src.write_text(json.dumps(traces, ensure_ascii=False), encoding="utf-8")
    out = tmp_path / "rules.json"

    rc = distill_skills.main([str(src), "--min-hits", "2", "-o", str(out)])
    assert rc == 0
    rules = json.loads(out.read_text(encoding="utf-8"))
    assert rules[0]["hits"] == 2


def test_main_missing_file_returns_nonzero(tmp_path, capsys):
    rc = distill_skills.main([str(tmp_path / "nope.json")])
    assert rc != 0
    assert capsys.readouterr().err.strip()


def test_distill_from_jsonl_and_cli(tmp_path):
    trace = tmp_path / "repairs.jsonl"
    trace.write_text("\n".join(json.dumps(x, ensure_ascii=False)
                               for x in (_satellite(), _satellite(), _oneoff())),
                     encoding="utf-8")
    out = tmp_path / "rules.json"
    rules = distill_skills.distill_from_jsonl(str(trace), out_path=str(out))
    assert len(rules) == 1 and rules[0]["hits"] == 2
    assert json.loads(out.read_text(encoding="utf-8"))[0]["replace"] == "satelliteOrbit"
    array = tmp_path / "traces.json"
    array.write_text(json.dumps([_satellite(), _satellite(), _oneoff()]), encoding="utf-8")
    assert distill_skills.main([str(array), "--min-hits", "2"]) == 0
