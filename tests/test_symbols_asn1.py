"""R2 字段作用域必须完全来自 ASN.1 展开，不允许代码里再留手工白名单。

覆盖：
- SIB1 / SIB2 / SIB19 / Paging 的嵌套 SEQUENCE、CHOICE、SEQUENCE OF 可达字段；
- 合法嵌套路径通过 R1/R2；
- 非法字段与“字段放错消息”被 R2 拦截；
- 类型引用成环时展开能终止。
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import build_symbols  # noqa: E402
import validate  # noqa: E402

SPEC = """
TEST-RRC DEFINITIONS AUTOMATIC TAGS ::= BEGIN

SIB1 ::= SEQUENCE {
    cellAccessRelatedInfo   CellAccessRelatedInfo,
    cellSelectionInfo       CellSelectionInfo OPTIONAL,
    nonCriticalExtension    OCTET STRING OPTIONAL
}

CellAccessRelatedInfo ::= SEQUENCE {
    plmn-IdentityList       PLMN-IdentityList,
    trackingAreaCode        BIT STRING (SIZE (24)),
    cellIdentity            BIT STRING (SIZE (36))
}

PLMN-IdentityList ::= SEQUENCE (SIZE (1..12)) OF PLMN-Identity

PLMN-Identity ::= SEQUENCE {
    mcc                     MCC OPTIONAL,
    mnc                     MNC
}

MCC ::= SEQUENCE (SIZE (3)) OF MCC-MNC-Digit
MNC ::= SEQUENCE (SIZE (2..3)) OF MCC-MNC-Digit
MCC-MNC-Digit ::= INTEGER (0..9)

CellSelectionInfo ::= SEQUENCE {
    q-RxLevMin              Q-RxLevMin,
    q-QualMin               INTEGER (-43..-12) OPTIONAL
}

Q-RxLevMin ::= INTEGER (-70..-22)

SIB2 ::= SEQUENCE {
    cellReselectionInfoCommon SEQUENCE {
        nrofSS-BlocksToAverage  INTEGER (2..16) OPTIONAL,
        absThreshSS-BlocksConsolidation ThresholdNR OPTIONAL
    },
    s-NonIntraSearch        Q-RxLevMin OPTIONAL,
    ...
}

ThresholdNR ::= CHOICE {
    thresholdRSRP           RSRP-Range,
    thresholdRSRQ           RSRQ-Range
}

RSRP-Range ::= INTEGER (0..127)
RSRQ-Range ::= INTEGER (0..127)

SIB19 ::= SEQUENCE {
    ntn-Config-r17          NTN-Config-r17 OPTIONAL,
    t-Service-r17           INTEGER (0..1024) OPTIONAL,
    ta-Info-r17             TA-Info-r17 OPTIONAL,
    epochTime-r17           EpochTime-r17 OPTIONAL,
    nonCriticalExtension    OCTET STRING OPTIONAL
}

NTN-Config-r17 ::= SEQUENCE {
    ephemerisInfo-r17       EphemerisInfo-r17 OPTIONAL,
    cellSpecificKoffset-r17 INTEGER (0..1023) OPTIONAL,
    ntn-UlSyncValidityDuration-r17 INTEGER (5..900) OPTIONAL
}

EphemerisInfo-r17 ::= CHOICE {
    orbital                 Orbital-r17,
    ecef                    ECEF-r17
}

Orbital-r17 ::= SEQUENCE {
    semiMajorAxis-r17       INTEGER (0..16777215) OPTIONAL,
    eccentricity-r17        INTEGER (0..1048575) OPTIONAL
}

ECEF-r17 ::= SEQUENCE {
    posX-r17                INTEGER (-33554432..33554431),
    posY-r17                INTEGER (-33554432..33554431)
}

TA-Info-r17 ::= SEQUENCE {
    ta-Common-r17           INTEGER (0..664),
    ta-CommonDrift-r17      INTEGER (0..1) OPTIONAL
}

EpochTime-r17 ::= SEQUENCE {
    epochTime               INTEGER (0..1024),
    referenceSFN            INTEGER (0..1023) OPTIONAL
}

Paging ::= SEQUENCE {
    pagingRecordList        PagingRecordList OPTIONAL,
    systemInfoModification  ENUMERATED { true } OPTIONAL,
    ...
}

PagingRecordList ::= SEQUENCE (SIZE (1..32)) OF PagingRecord

PagingRecord ::= SEQUENCE {
    ue-Identity             CHOICE {
        cn-Identity         CN-Identity
    },
    accessType              ENUMERATED { non3GPP } OPTIONAL
}

CN-Identity ::= SEQUENCE {
    ue-Identity             BIT STRING (SIZE (5)),
    cn-Type                 CN-Type
}

CN-Type ::= ENUMERATED { ng-5G-S-TMSI, ... }

LoopA ::= SEQUENCE {
    aField                  LoopB OPTIONAL
}

LoopB ::= SEQUENCE {
    bField                  LoopA OPTIONAL,
    leafField               INTEGER (0..1) OPTIONAL
}

END
"""


def _symbols(targets=None):
    return build_symbols.collect(SPEC, targets=targets or ["SIB1", "SIB2", "SIB19", "Paging"])


def _ir(message, ies, case="6.7.1.3"):
    return {
        "case_id": case,
        "tp": [{"index": 1}],
        "steps": [{"st": 1, "actor": "SS", "direction": "S->U",
                   "message": message, "tp_ref": [1]}],
        "messages": [{"message": message, "ies": ies}],
    }


def test_asn1tools_engine_expands_nested_members():
    syms = _symbols()
    assert syms["meta"]["engine"] == "asn1tools", syms["meta"]

    sib1 = set(syms["messages"]["SIB1"]["fields"])
    assert {"cellAccessRelatedInfo", "mcc", "mnc", "trackingAreaCode",
            "cellIdentity", "q-RxLevMin", "q-QualMin"} <= sib1

    sib19 = set(syms["messages"]["SIB19"]["fields"])
    assert {"ntn-Config-r17", "t-Service-r17", "ta-Info-r17", "epochTime-r17",
            "ephemerisInfo-r17", "cellSpecificKoffset-r17",
            "ntn-UlSyncValidityDuration-r17", "semiMajorAxis-r17"} <= sib19

    paging = set(syms["messages"]["Paging"]["fields"])
    assert {"pagingRecordList", "systemInfoModification", "ue-Identity",
            "cn-Type", "accessType"} <= paging

    assert "SIB19.ntn-Config-r17.ephemerisInfo-r17" in syms["messages"]["SIB19"]["paths"]


def test_legal_nested_fields_pass_r1_r2_without_manual_table():
    syms = _symbols()
    ir = _ir("SIB19", [
        {"name": "t-Service-r17", "value": "100"},
        {"name": "ntn-Config-r17.ntn-UlSyncValidityDuration-r17", "value": "10"},
        {"name": "ta-Info-r17.ta-Common-r17", "value": "5"},
    ])
    assert validate.validate(ir, syms) == []


def test_long_message_alias_passes_r1():
    syms = _symbols()
    ir = _ir("SystemInformationBlockType19", [{"name": "t-Service-r17", "value": "1"}])
    assert validate.validate(ir, syms) == []


def test_unknown_field_is_blocked_by_r2():
    syms = _symbols()
    ir = _ir("SIB19", [{"name": "totally-made-up-field", "value": "1"}])
    rules = {v["rule"] for v in validate.validate(ir, syms)}
    assert "R2" in rules


def test_field_moved_to_wrong_message_is_blocked_by_r2():
    """t-Service-r17 是 SIB19 的字段，放进 SIB1 必须判 R2。"""
    syms = _symbols()
    ir = _ir("SIB1", [{"name": "t-Service-r17", "value": "100"}])
    detail = [v["detail"] for v in validate.validate(ir, syms) if v["rule"] == "R2"]
    assert detail and "defined in ASN.1" in detail[0]


def test_recursive_type_graph_terminates_on_cycle():
    syms = _symbols(["LoopA"])
    fields = set(syms["messages"]["LoopA"]["fields"])
    assert {"aField", "bField", "leafField"} <= fields


def test_scanner_fallback_still_builds_fields():
    mangled = """
MANGLE DEFINITIONS ::= BEGIN
SIB1 ::= SEQUENCE {
   cellAccessRelatedInfo   CellAccessRelatedInfo,
   trackingAreaCode        BIT STRING (SIZE (24))
}
CellAccessRelatedInfo ::= SEQUENCE {
   plmn-IdentityList       PLMN-IdentityList,
   trackingAreaCode        BIT STRING (SIZE (24))
}
PLMN-IdentityList ::= SEQUENCE (SIZE (1..12)) OF PLMN-Identity
PLMN-Identity ::= SEQUENCE {
   mcc                     ENUMERATED{true} OPTIONAL,
   mnc                     INTEGER (0..9)
}
END
"""
    syms = build_symbols.collect(mangled, targets=["SIB1"], engine="scanner")
    assert syms["meta"]["engine"] == "scanner"
    assert {"cellAccessRelatedInfo", "plmn-IdentityList", "mcc", "mnc"} <= set(
        syms["messages"]["SIB1"]["fields"])


def test_validate_has_no_hardcoded_field_table():
    assert not hasattr(validate, "MESSAGE_FIELD_EXTRA")
