
import json
from pathlib import Path
from types import SimpleNamespace

import fitz

from app import tasks


def test_searchable_pdf_also_creates_structured_ocr_json(
    tmp_path, monkeypatch
):
    document_id = "test-searchable-document"

    # Create a real, one-page PDF for the test.
    source_pdf = tmp_path / "input.pdf"
    pdf = fitz.open()
    page = pdf.new_page()
    page.insert_text((72, 72), "Hello accessible reading")
    pdf.save(source_pdf)
    pdf.close()

    data_dir = tmp_path / "data"
    monkeypatch.setenv("DATA_DIR", str(data_dir))

    # Simulate OCRmyPDF creating its output PDF.
    def fake_ocrmypdf(command, check):
        Path(command[-1]).write_bytes(b"%PDF-test-output")

    monkeypatch.setattr(tasks.subprocess, "run", fake_ocrmypdf)

    # Keep this test focused on the processing integration.
    monkeypatch.setattr(
        tasks,
        "extract_blocks",
        lambda *args, **kwargs: [],
    )
    monkeypatch.setattr(
        tasks,
        "build_elements",
        lambda result: SimpleNamespace(elements=[]),
    )
    monkeypatch.setattr(tasks, "write_report", lambda *args: None)
    monkeypatch.setattr(tasks, "to_text", lambda elements: "")

    result = tasks.process_document(
        document_id=document_id,
        file_path=str(source_pdf),
        output_format="searchable_pdf",
        language="eng",
    )

    results_dir = data_dir / "results"
    output_json = results_dir / f"{document_id}.json"
    searchable_pdf = results_dir / f"{document_id}_searchable.pdf"

    # Both outputs must exist.
    assert searchable_pdf.is_file()
    assert output_json.is_file()

    # Structured OCR JSON must follow the expected schema.
    ocr_data = json.loads(output_json.read_text(encoding="utf-8"))

    assert ocr_data["schema_version"] == 1
    assert ocr_data["document_id"] == document_id
    assert ocr_data["languages"] == ["eng"]
    assert len(ocr_data["pages"]) == 1
    assert "blocks" in ocr_data["pages"][0]

    # The processing response must expose both outputs.
    assert result["status"] == "completed"
    assert result["output_format"] == "searchable_pdf"
    assert result["searchable_pdf"] == str(searchable_pdf)
    assert result["result_path"] == str(output_json)
