"""原生 .docx 表格解析、默认值递归合并与 IR 补全。"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import docx_extract  # noqa: E402
import extract_cases  # noqa: E402


def _make_docx(path: Path):
    from docx import Document

    doc = Document()
    doc.add_paragraph("6.7 Non-Terrestrial Network")
    doc.add_paragraph("6.7.1.1  Synthetic docx case")
    doc.add_paragraph("6.7.1.1.1 Test Purpose")
    doc.add_paragraph("Verify docx table parsing.")
    doc.add_paragraph("6.7.1.1.2 Conformance requirements")
    doc.add_paragraph("SIB19 is broadcast.")
    doc.add_paragraph("6.7.1.1.3 Test description")
    doc.add_paragraph("Pre-test conditions")
    doc.add_paragraph("UE is in RRC_IDLE.")
    doc.add_paragraph("Test procedure sequence")
    doc.add_paragraph("SS sends SIB19.")
    table = doc.add_table(rows=2, cols=2)
    table.cell(0, 0).text = "Field"
    table.cell(0, 1).text = "Value"
    table.cell(1, 0).text = "t-Service"
    table.cell(1, 1).text = "10"
    doc.save(str(path))


def test_extract_tables(tmp_path):
    path = tmp_path / "case.docx"
    _make_docx(path)
    tables = docx_extract.extract_tables_from_docx(path)
    assert tables and tables[0][0] == ["Field", "Value"]
    assert tables[0][1] == ["t-Service", "10"]


def test_docx_to_lines_keeps_paragraphs_and_rows(tmp_path):
    path = tmp_path / "case.docx"
    _make_docx(path)
    lines = docx_extract.docx_to_lines(path)
    assert "6.7 Non-Terrestrial Network" in lines
    assert "Field  Value" in lines
    assert "SS sends SIB19." in lines


def test_extract_cases_docx_branch(tmp_path):
    path = tmp_path / "case.docx"
    _make_docx(path)
    out = tmp_path / "out"
    extract_cases.main(str(path), str(out))
    rec = json.loads((out / "6.7.1.1.json").read_text(encoding="utf-8"))
    assert rec["case_id"] == "6.7.1.1"
    assert "Synthetic docx case" in rec["title"]
    assert "Verify docx table parsing." in rec["inputs"]["test_purpose"]


def test_merge_defaults_explicit_wins():
    default = {"q-RxLevMin": -60, "ntn": {"t-Service": 10, "cell": "A"}}
    payload = {"ntn": {"t-Service": 99}}
    merged = docx_extract.merge_defaults(payload, default)
    assert merged["q-RxLevMin"] == -60
    assert merged["ntn"] == {"t-Service": 99, "cell": "A"}


def test_apply_message_defaults_only_known_fields():
    symbols = {"messages": {"SIB19": {"fields": ["t-Service", "q-RxLevMin"]}}}
    msg = {"message": "SIB19", "ies": [{"name": "t-Service", "value": "10"}]}
    out = docx_extract.apply_message_defaults(
        msg, {"SIB19": {"q-RxLevMin": -60, "unknown-Field": 1}}, symbols)
    names = [ie["name"] for ie in out["ies"]]
    assert names == ["t-Service", "q-RxLevMin"]
    assert out["ies"][1]["condition"].startswith("default")
