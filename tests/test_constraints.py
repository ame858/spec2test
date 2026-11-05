import json
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import assurance  # noqa: E402
import constraints  # noqa: E402
import validate  # noqa: E402

GOLD = ROOT / "data" / "gold_ir"
SYMS = ROOT / "data" / "symbols" / "rrc_symbols.json"


def _check(ir, rule_id):
    return next(c for c in constraints.evaluate(ir) if c["id"] == rule_id)


def _paging(path=None, name="ue-Identity"):
    ie = {"name": name, "value": "5G-S-TMSI"}
    if path:
        ie["path"] = path
    return {"case_id": "x", "messages": [{"message": "Paging", "ies": [ie]}]}


def test_message_and_path_normalization():
    assert constraints.norm_message("NR RRC: SIB19") == constraints.norm_message(
        "SystemInformationBlockType19")
    assert constraints.path_matches(
        "Paging.pagingRecordList[].PagingRecord.ue-Identity",
        "Paging.pagingRecordList[].ue-Identity")
    assert constraints.path_matches("SIB4.frequencyBandList[].freqBandIndicatorNR",
                                    "SIB4.frequencyBandList[].freqBandIndicatorNR")
    assert not constraints.path_matches("Paging.ue-Identity",
                                        "Paging.pagingRecordList[].ue-Identity")


def test_hierarchy_rejects_paging_toplevel():
    check = _check(_paging("Paging.ue-Identity"), "HIER-PAGING-UE-IDENTITY-001")
    assert check["status"] == "conflict"
    assert "Paging.ue-Identity" in check["detail"]
    assert check["counterexample"]


def test_hierarchy_accepts_paging_nested():
    check = _check(_paging("Paging.pagingRecordList[].PagingRecord.ue-Identity"),
                   "HIER-PAGING-UE-IDENTITY-001")
    assert check["status"] == "verified"


def test_hierarchy_leaf_only_is_insufficient():
    check = _check(_paging(), "HIER-PAGING-UE-IDENTITY-001")
    assert check["status"] == "insufficient"
    assert "无法判断层级" in check["detail"]


def test_hierarchy_rejects_sib1_ntn_config():
    ir = {"case_id": "x", "messages": [{"message": "SIB1", "ies": [
        {"name": "ntn-Config-r17", "path": "SIB1.ntn-Config-r17"}]}]}
    check = _check(ir, "HIER-SIB19-NTN-CONFIG-001")
    assert check["status"] == "conflict"


def test_hierarchy_sib4_freqband_must_be_nested():
    bad = {"case_id": "x", "messages": [{"message": "SIB4", "ies": [
        {"name": "freqBandIndicatorNR", "path": "SIB4.freqBandIndicatorNR"}]}]}
    good = {"case_id": "x", "messages": [{"message": "SIB4", "ies": [
        {"name": "freqBandIndicatorNR",
         "path": "SIB4.frequencyBandList[].freqBandIndicatorNR"}]}]}
    assert _check(bad, "HIER-SIB4-FREQBAND-001")["status"] == "conflict"
    assert _check(good, "HIER-SIB4-FREQBAND-001")["status"] == "verified"


def _order(steps):
    return {"case_id": "6.7.1.10",
            "steps": [{"st": st, "message": msg} for st, msg in steps],
            "messages": []}


def test_order_detects_sib25_before_paging():
    check = _check(_order([(1, "SIB25"), (2, "Paging")]),
                   "ORD-PAGING-BEFORE-SIB25-001")
    assert check["status"] == "conflict"
    assert "SIB25" in check["detail"] and "Paging" in check["detail"]


def test_order_accepts_paging_before_sib25_and_same_step():
    assert _check(_order([(1, "Paging"), (2, "SIB25")]),
                  "ORD-PAGING-BEFORE-SIB25-001")["status"] == "verified"
    assert _check(_order([(2, "Paging"), (2, "SIB25")]),
                  "ORD-PAGING-BEFORE-SIB25-001")["status"] == "verified"


def _require_ir(tp_text, messages):
    return {"case_id": "6.7.1.5",
            "tp": [{"index": 1, "given": "", "when": tp_text, "then": ""}],
            "steps": [], "messages": messages}


def test_require_detects_missing_sib4():
    ir = _require_ir("UE performs inter-frequency measurements and reselects",
                     [{"message": "SIB2", "ies": [{"name": "cellReselectionPriority"}]}])
    check = _check(ir, "DEP-INTERFREQ-SIB4-001")
    assert check["status"] == "conflict"


def test_require_accepts_complete_evidence():
    ir = _require_ir("UE performs inter-frequency measurements and reselects",
                     [{"message": "SIB4", "ies": [{"name": "dl-CarrierFreq", "value": "100"}]}])
    assert _check(ir, "DEP-INTERFREQ-SIB4-001")["status"] == "verified"


def test_require_returns_insufficient_when_evidence_is_ambiguous():
    ir = _require_ir("UE reselects the cell",
                     [{"message": "SIB2", "ies": [{"name": "cellReselectionPriority"}]}])
    check = _check(ir, "DEP-INTERFREQ-SIB4-001")
    assert check["status"] == "insufficient"
    assert "请人工确认" in check["detail"]


def test_validate_surfaces_r5_and_r6():
    ir = _order([(1, "SIB25"), (2, "Paging")])
    ir["messages"] = [{"message": "Paging", "ies": [
        {"name": "ue-Identity", "path": "Paging.ue-Identity"}]}]
    rules = [v["rule"] for v in validate.validate(ir, {"messages": {}})]
    assert "R5" in rules and "R6" in rules


def test_assurance_reports_constraint_states():
    verified = _paging("Paging.pagingRecordList[].PagingRecord.ue-Identity")
    scope = assurance.build(verified, [], "strict")
    assert any(c.get("rule") == "R5" for c in scope["checked"])

    insufficient = _paging()
    scope = assurance.build(insufficient, [], "strict")
    assert scope["status"] == "insufficient"
    assert any(u.get("rule") == "R5" for u in scope["unverified"])


def test_value_behavior_rule_is_registered():
    rules = constraints.load_rules()
    assert any(r.get("id") == "NTN-CELL-BARRED-001" and r.get("family") == "value_behavior"
               for r in rules)


def _cell_barred_ir(value="notBarred",
                    then="the UE considers the cell suitable and camps on it"):
    return {
        "case_id": "x",
        "tp": [{"index": 1, "when": "cellBarredNTN is not barred", "then": then}],
        "steps": [],
        "messages": [{"message": "SIB1", "ies": [
            {"name": "cellBarredNTN-r17", "value": value}]}],
    }


def test_value_behavior_runs_through_constraints():
    verified = [c for c in constraints.evaluate(_cell_barred_ir())
                if c["rule"] == "R4"]
    assert verified and verified[0]["status"] == "verified"

    conflict = [c for c in constraints.evaluate(_cell_barred_ir("barred"))
                if c["rule"] == "R4"]
    assert conflict and conflict[0]["status"] == "conflict"
    assert "TP 1" in conflict[0]["detail"]


@pytest.mark.skipif(not GOLD.is_dir() or not SYMS.is_file(),
                    reason="需要本地 gold_ir 与符号表")
def test_gold_has_no_new_rule_violations():
    symbols = json.loads(SYMS.read_text(encoding="utf-8"))
    for path in sorted(GOLD.glob("*.json")):
        ir = json.loads(path.read_text(encoding="utf-8"))
        found = {v["rule"] for v in validate.validate(ir, symbols)}
        assert not ({"R5", "R6"} & found), (path.name, found)


@pytest.mark.skipif(not (ROOT / "data" / "semantic_set" / "dev").is_dir(),
                    reason="需要先生成 data/semantic_set")
def test_dev_set_all_correct():
    import semantic_set_eval
    symbols = semantic_set_eval._symbols()
    rows = semantic_set_eval._evaluate_set("dev", symbols)
    assert rows and all(r["correct"] for r in rows), [
        r for r in rows if not r["correct"]]
