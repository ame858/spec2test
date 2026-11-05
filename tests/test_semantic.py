import copy

import assurance
import semantic
import validate


def _ir():
    return {
        "case_id": "6.7.1.3",
        "tp": [
            {"index": 1, "when": "cellBarredNTN in SIB1 is not present",
             "then": "the UE considers the cell as barred and no camping can take place"},
            {"index": 2, "when": "cellBarredNTN is not barred",
             "then": "the UE considers the cell suitable and camps on it"},
            {"index": 3, "when": "cellBarredNTN changes to barred",
             "then": "the UE considers the cell as barred and no camping can take place"},
        ],
        "steps": [
            {"st": 1, "message": "SIB1", "tp_ref": [1]},
            {"st": 2, "message": "SIB1", "tp_ref": [2]},
            {"st": 3, "message": "SIB1", "tp_ref": [3]},
        ],
        "messages": [{
            "message": "SIB1",
            "ies": [
                {"name": "cellBarredNTN-r17", "value": "Not present",
                 "condition": "case (1): UE considers cell barred; no camping"},
                {"name": "cellBarredNTN-r17", "value": "notBarred",
                 "condition": "case (2): UE considers cell suitable and camps"},
                {"name": "cellBarredNTN-r17", "value": "barred",
                 "condition": "case (3): UE considers cell barred; no camping"},
            ],
        }],
    }


def _symbols():
    return {"messages": {"SIB1": {"fields": ["cellBarredNTN-r17"]}}}


def test_semantic_contract_accepts_three_valid_states():
    violations, evidence = semantic.evaluate(_ir())
    assert violations == []
    assert evidence["contracts"] == 3
    assert evidence["matched_values"] == 3
    assert all(c["status"] == "verified" for c in evidence["claims"])


def test_semantic_contract_rejects_legal_value_with_wrong_meaning():
    ir = _ir()
    ir["messages"][0]["ies"][1]["value"] = "barred"
    violations = validate.validate(ir, _symbols())
    hit = [v for v in violations if v["rule"] == "R4"]
    assert len(hit) == 1
    assert "TP 2" in hit[0]["detail"]
    assert "相反" in hit[0]["counterexample"]


def test_semantic_contract_rejects_reversed_expected_behavior():
    ir = _ir()
    ir["tp"][1]["then"] = "the UE considers the cell barred and no camping can take place"
    violations, _ = semantic.evaluate(ir)
    assert any(v["path"] == "tp[2].then" for v in violations)


def test_assurance_exposes_checked_and_unverified_dimensions():
    ir = _ir()
    scope = assurance.build(ir, [], "strict")
    assert scope["status"] == "verified_within_scope"
    assert any(x["rule"] == "R4" for x in scope["checked"])
    assert any(x["dimension"] == "完整协议时序" for x in scope["unverified"])


def test_assurance_marks_conflict_as_disproved():
    ir = copy.deepcopy(_ir())
    ir["messages"][0]["ies"][0]["value"] = "notBarred"
    violations = validate.validate(ir, _symbols())
    scope = assurance.build(ir, violations, "strict")
    assert scope["status"] == "disproved"
    assert scope["conflicts"][0]["rule"] == "R4"

