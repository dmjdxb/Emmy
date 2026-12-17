from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"plugins/energyir_compute"))
from decide_tool_and_cmd import _standalone_decide_fallback as extract


def test_extraction_preserves_bytes_and_all_exhibits():
    result = extract(dict(documents=["No changes.", "é\nRider does not create an override."], jurisdiction="EU"))
    assert result["status"] == "EXTRACTED_ONLY" and result["answers"] == {}
    assert not result["verified"] and result["jurisdiction"] == "EU"
    assert [s["document"] for s in result["spans"]] == [0, 1, 1]
    assert result["spans"][2]["utf8_bytes"][0] == 3


def test_word_contents_and_missing_exhibit(tmp_path):
    from docx import Document
    path = tmp_path/"override.docx"
    for statement in ("No changes.", "An amendment."):
        doc = Document()
        doc.add_paragraph(statement)
        doc.save(path)
        result = extract(dict(documents=[str(path)]))
        assert result["spans"][0]["verbatim_slice"] == statement
    result = extract(dict(documents=["A", str(tmp_path/"missing.docx")]))
    assert result["status"] == "UNAVAILABLE" and not result["verified"]
