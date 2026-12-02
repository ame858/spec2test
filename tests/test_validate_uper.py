"""R4：ASN.1 UPER 试编码——合法 payload 出比特流，越界/缺必填被拦截。"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import pytest  # noqa: E402

import validate  # noqa: E402
import validate_uper  # noqa: E402

ASN = """
TinyMod DEFINITIONS AUTOMATIC TAGS ::= BEGIN
SIB19 ::= SEQUENCE {
    servCellIndex INTEGER (0..31),
    t-Service     INTEGER (0..1023),
    ntn-Config    BOOLEAN OPTIONAL
}
Nested ::= SEQUENCE {
    alpha SEQUENCE { value INTEGER (0..9) },
    beta  SEQUENCE { value INTEGER (0..9) }
}
END
"""


@pytest.fixture()
def codec(tmp_path):
    asn = tmp_path / "tiny.asn"
    asn.write_text(ASN, encoding="utf-8")
    return validate_uper.load_uper_codec([asn])


def _syms():
    return {"messages": {"SIB19": {"fields": ["servCellIndex", "t-Service", "ntn-Config"]}},
            "global_identifiers": []}


def test_r4_valid_payload_returns_hex(codec):
    res = validate_uper.check_r4_uper(codec, "SIB19",
                                      {"servCellIndex": 1, "t-Service": 100})
    assert res["ok"] is True
    assert res["hex"] and res["bytes"] > 0


def test_r4_out_of_range_rejected(codec):
    res = validate_uper.check_r4_uper(codec, "SIB19",
                                      {"servCellIndex": 1, "t-Service": 5000})
    assert res["ok"] is False
    assert res["error"]


def test_r4_missing_mandatory_rejected(codec):
    res = validate_uper.check_r4_uper(codec, "SIB19", {"servCellIndex": 1})
    assert res["ok"] is False


def test_r4_ies_coercion():
    payload = validate_uper.payload_from_ies([
        {"name": "t-Service", "value": "100"},
        {"name": "ntn-Config", "value": "true"},
        {"name": "optional.path.value", "value": ""},
    ])
    assert payload == {"t-Service": 100, "ntn-Config": True}


def test_r4_nested_paths_kept_as_dict(codec):
    ies = [{"name": "alpha.value", "value": "5"},
           {"name": "beta.value", "value": "7"}]
    payload = validate_uper.payload_from_ies(ies)
    assert payload == {"alpha": {"value": 5}, "beta": {"value": 7}}
    res = validate_uper.check_r4_uper(codec, "Nested", payload)
    assert res["ok"] is True and res["bytes"] > 0


def test_r4_nested_collision_does_not_overwrite():
    ies = [{"name": "alpha.value", "value": "5"},
           {"name": "beta.value", "value": "7"}]
    assert validate_uper.payload_from_ies(ies)["beta"]["value"] == 7


def test_r4_wired_into_validate(codec):
    ir = {"case_id": "x", "steps": [], "tp": [],
          "messages": [{"message": "SIB19",
                        "ies": [{"name": "t-Service", "value": "5000"}]}]}
    rules = {v["rule"] for v in validate.validate(ir, _syms(), codec=codec)}
    assert "R4" in rules

    ok_ir = {"case_id": "x", "steps": [], "tp": [],
             "messages": [{"message": "SIB19",
                           "ies": [{"name": "servCellIndex", "value": "1"},
                                   {"name": "t-Service", "value": "100"}]}]}
    assert not any(v["rule"] == "R4"
                   for v in validate.validate(ok_ir, _syms(), codec=codec))


def test_r4_disabled_without_codec():
    ir = {"case_id": "x", "steps": [], "tp": [],
          "messages": [{"message": "SIB19",
                        "ies": [{"name": "t-Service", "value": "5000"}]}]}
    assert not any(v["rule"] == "R4" for v in validate.validate(ir, _syms()))


def test_r4_placeholder_values_skipped():
    payload = validate_uper.payload_from_ies([
        {"name": "servCellIndex", "value": "TBD"},
        {"name": "t-Service", "value": "N/A"},
        {"name": "ntn-Config", "value": "?"},
        {"name": "alpha.value", "value": "5"},
    ])
    assert payload == {"alpha": {"value": 5}}
