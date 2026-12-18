"""Tests for PDF, DOCX, TXT extraction, screenplay scene segmentation, and fallback chunking."""

from pathlib import Path

import fitz
import pytest
from docx import Document

from backend.services.document_processor import DocumentProcessingError, process_document
from backend.services.scene_extractor import extract_scenes
from backend.utils.security import FileValidationError, validate_upload_file


def test_txt_extraction_and_screenplay_segmentation(tmp_path: Path):
    txt_file = tmp_path / "ep1.txt"
    txt_file.write_text(
        "COLD OPEN NOTE\n\n"
        "INT. HOSPITAL - NIGHT\n"
        "ELENA\nCheck the patient monitor.\n\n"
        "EXT. STREET - DAY\n"
        "MARCUS: We need to move now.\n",
        encoding="utf-8",
    )
    doc = process_document(txt_file, "txt")
    assert doc.page_count >= 1
    scenes = extract_scenes(doc)
    # Prologue preserved + 2 slugline scenes = 3 scenes, zero text lost
    assert len(scenes) == 3
    assert scenes[0].scene_heading == "PROLOGUE / OPENING NOTES"
    assert scenes[1].int_ext == "INT."
    assert scenes[1].location == "HOSPITAL"
    assert scenes[1].time_of_day == "NIGHT"
    assert "ELENA" in scenes[1].characters
    assert scenes[2].int_ext == "EXT."
    assert "MARCUS" in scenes[2].characters


def test_pdf_extraction_preserves_pages(tmp_path: Path):
    pdf_path = tmp_path / "sample.pdf"
    pdf = fitz.open()
    p1 = pdf.new_page()
    p1.insert_text((72, 72), "INT. LAB - DAY\nELENA\nPage one dialogue.")
    p2 = pdf.new_page()
    p2.insert_text((72, 72), "EXT. ROOFTOP - NIGHT\nMARCUS\nPage two dialogue.")
    pdf.save(str(pdf_path))
    pdf.close()

    doc = process_document(pdf_path, "pdf")
    assert doc.page_count == 2
    scenes = extract_scenes(doc)
    assert len(scenes) == 2
    assert scenes[0].page_number == 1
    assert scenes[1].page_number == 2


def test_docx_extraction_includes_paragraphs_and_tables(tmp_path: Path):
    docx_path = tmp_path / "sample.docx"
    d = Document()
    d.add_paragraph("INT. OFFICE - MORNING")
    d.add_paragraph("SARAH\nWhere is the red suitcase?")
    tbl = d.add_table(rows=1, cols=2)
    tbl.cell(0, 0).text = "PROP"
    tbl.cell(0, 1).text = "Red Suitcase"
    d.save(str(docx_path))

    doc = process_document(docx_path, "docx")
    assert "Red Suitcase" in doc.full_text
    scenes = extract_scenes(doc)
    assert len(scenes) == 1
    assert "suitcase" in scenes[0].objects


def test_fallback_segmentation_never_discards_nonstandard_text(tmp_path: Path):
    txt_file = tmp_path / "prose.txt"
    paragraphs = [f"Paragraph {i}: Narrative prose without sluglines." for i in range(1, 35)]
    txt_file.write_text("\n\n".join(paragraphs), encoding="utf-8")

    doc = process_document(txt_file, "txt")
    scenes = extract_scenes(doc)
    assert len(scenes) >= 1
    combined = "\n".join(s.scene_text for s in scenes)
    assert "Paragraph 1:" in combined
    assert "Paragraph 34:" in combined


def test_file_validation_rejects_bad_extensions_and_spoofed_pdf():
    with pytest.raises(FileValidationError):
        validate_upload_file("malware.exe", b"MZ...", 1024 * 1024)

    with pytest.raises(FileValidationError):
        validate_upload_file("fake.pdf", b"NOT A PDF", 1024 * 1024)

    with pytest.raises(DocumentProcessingError):
        # Unsupported file type in dispatcher
        process_document(Path("x.xyz"), "xyz")
