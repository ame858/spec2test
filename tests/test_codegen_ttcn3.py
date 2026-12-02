"""IR → TTCN-3：结构完整、无未渲染模板变量、CLI 可调用。"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import cli  # noqa: E402
import codegen_ttcn3  # noqa: E402

IR = {
    "case_id": "6.7.1.3",
    "tp": [{"index": 1}],
    "messages": [
        {"message": "SIB19",
         "derivation_path": "SIB19 template",
         "ies": [{"name": "t-Service", "value": "10", "condition": ""},
                 {"name": "cellReselectionInfo", "value": "enabled", "condition": ""}]},
    ],
    "steps": [
        {"st": 1, "actor": "SS", "direction": "S->U", "message": "SIB19", "tp_ref": [1]},
        {"st": 2, "actor": "UE", "direction": "U->S", "message": "RRCSetupRequest",
         "tp_ref": [1]},
    ],
}


def test_render_structure():
    code = codegen_ttcn3.render_ir(IR)
    assert "{{" not in code and "{%" not in code
    assert "module Mod_6_7_1_3 {" in code
    assert "template SIB19 cs_6_7_1_3_1_SIB19 := {" in code
    assert 't_Service := 10,' in code
    assert 'cellReselectionInfo := "enabled"' in code
    assert "testcase TC_6_7_1_3() runs on NR_PTC {" in code
    assert 'f_NR_SendOrExpect("S->U", "SIB19");' in code
    assert "setverdict(pass);" in code


def test_compile_writes_file(tmp_path):
    ir_path = tmp_path / "ir.json"
    ir_path.write_text(json.dumps(IR, ensure_ascii=False), encoding="utf-8")
    out = codegen_ttcn3.compile_ir_to_ttcn3(ir_path, tmp_path / "out" / "tc.ttcn")
    assert out.exists()
    assert "module Mod_6_7_1_3" in out.read_text(encoding="utf-8")


def test_cli_codegen(tmp_path):
    ir_path = tmp_path / "ir.json"
    ir_path.write_text(json.dumps(IR, ensure_ascii=False), encoding="utf-8")
    out = tmp_path / "tc.ttcn"
    assert cli.main(["codegen", str(ir_path), str(out), "--target", "ttcn3"]) == 0
    text = out.read_text(encoding="utf-8")
    assert "testcase TC_6_7_1_3" in text


def test_numeric_identifiers_and_escapes():
    ir = {
        "case_id": "1.2",
        "messages": [{
            "message": "5G-Msg",
            "ies": [{"name": "12field", "value": 'a\nb"c'}],
        }],
        "steps": [{"st": 1, "message": "5G-Msg", "direction": "S->U"}],
    }
    code = codegen_ttcn3.render_ir(ir)
    # case_id 拼在 Mod_/TC_ 前缀后，不需要 m_；消息名/字段名是独立标识符，需补 m_
    assert "module Mod_1_2 {" in code
    assert "template m_5G_Msg cs_1_2_1_m_5G_Msg" in code
    assert "m_12field :=" in code
    assert '"a\\nb\\"c"' in code
    assert 'f_NR_SendOrExpect("S->U", "5G-Msg");' in code
