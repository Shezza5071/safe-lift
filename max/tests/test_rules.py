import io

import pytest

from app import extract, knowledge
from app.demo import sample_review
from app.main import validate_decision
from app.schema import REVIEW_SCHEMA


def test_reject_requires_meaningful_comment():
    with pytest.raises(ValueError):
        validate_decision("rejected", "")
    with pytest.raises(ValueError):
        validate_decision("rejected", "no")
    assert validate_decision("rejected", "  Not practicable - roof is fully enclosed  ").startswith("Not practicable")


def test_approve_with_changes_requires_comment_and_approve_does_not():
    with pytest.raises(ValueError):
        validate_decision("approved_with_changes", " ")
    assert validate_decision("approved", None) == ""


def test_unknown_decision_rejected():
    with pytest.raises(ValueError):
        validate_decision("maybe", "whatever you like")


def test_knowledge_covers_every_jurisdiction_and_doc_type():
    assert set(knowledge.jurisdiction_codes()) == {"CTH", "NSW", "VIC", "QLD", "SA", "WA", "TAS", "ACT", "NT"}
    assert set(knowledge.doc_type_codes()) == {"swms", "risk_assessment", "procedure", "policy", "tha", "daily_task_plan"}
    text = knowledge.reference_text()
    for must in ("r 36", "rr 299-303", "Occupational Health and Safety Act 2004", "Work Health and Safety Regulations 2012 (SA)",
                 "1 December 2026", "Elevating work platforms", "ISO 45003"):
        assert must in text


def test_reference_text_is_stable_for_caching():
    knowledge.reference_text.cache_clear()
    a = knowledge.reference_text()
    knowledge.reference_text.cache_clear()
    assert a == knowledge.reference_text()


def _check_strict(schema, path="root"):
    if schema.get("type") == "object":
        assert schema["additionalProperties"] is False, path
        assert set(schema["required"]) == set(schema["properties"]), path
        for k, v in schema["properties"].items():
            _check_strict(v, f"{path}.{k}")
    if schema.get("type") == "array":
        _check_strict(schema["items"], f"{path}[]")


def test_schema_is_strict():
    _check_strict(REVIEW_SCHEMA)


def _validate(value, schema, path="root"):
    t = schema.get("type")
    if t == "object":
        assert isinstance(value, dict), path
        assert set(value) == set(schema["properties"]), f"{path}: {set(value) ^ set(schema['properties'])}"
        for k, sub in schema["properties"].items():
            _validate(value[k], sub, f"{path}.{k}")
    elif t == "array":
        assert isinstance(value, list), path
        for i, v in enumerate(value):
            _validate(v, schema["items"], f"{path}[{i}]")
    elif t == "string":
        assert isinstance(value, str), path
        if "enum" in schema:
            assert value in schema["enum"], f"{path}: {value}"
    elif t == "boolean":
        assert isinstance(value, bool), path


def test_demo_output_matches_schema():
    _validate(sample_review({"jurisdiction": "SA"}, [{"original_name": "a.jpg", "kind": "photo"}]), REVIEW_SCHEMA)


def test_docx_and_xlsx_extraction(tmp_path):
    import docx
    import openpyxl

    d = docx.Document()
    d.add_paragraph("Step 1: isolate the conveyor")
    t = d.add_table(rows=1, cols=2)
    t.rows[0].cells[0].text = "Hazard"; t.rows[0].cells[1].text = "Entanglement"
    p = tmp_path / "proc.docx"; d.save(p)
    text = extract.to_blocks(p, extract.media_type_for("proc.docx"), "proc.docx")[1]["text"]
    assert "isolate the conveyor" in text and "Entanglement" in text

    wb = openpyxl.Workbook(); wb.active.append(["Hazard", "Control"]); wb.active.append(["Noise", "Enclosure"])
    x = tmp_path / "ra.xlsx"; wb.save(x)
    assert "Noise | Enclosure" in extract.to_blocks(x, extract.media_type_for("ra.xlsx"), "ra.xlsx")[1]["text"]


def test_unsupported_file_type():
    with pytest.raises(extract.UnsupportedFile):
        extract.media_type_for("payload.exe")
