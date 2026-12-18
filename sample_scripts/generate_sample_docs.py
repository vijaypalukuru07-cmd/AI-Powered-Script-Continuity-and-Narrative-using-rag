"""Helper script to generate PDF and DOCX versions of sample episodes for testing/demo."""

from pathlib import Path

import fitz
from docx import Document

SAMPLES_DIR = Path(__file__).resolve().parent


def create_pdf_from_txt(txt_path: Path, pdf_path: Path) -> None:
    text = txt_path.read_text(encoding="utf-8")
    doc = fitz.open()
    page = doc.new_page()
    rect = fitz.Rect(50, 50, 545, 760)
    page.insert_textbox(rect, text, fontsize=10.5, fontname="cour")
    doc.save(str(pdf_path))
    doc.close()


def create_docx_from_txt(txt_path: Path, docx_path: Path) -> None:
    text = txt_path.read_text(encoding="utf-8")
    doc = Document()
    for line in text.splitlines():
        doc.add_paragraph(line)
    doc.save(str(docx_path))


if __name__ == "__main__":
    create_pdf_from_txt(SAMPLES_DIR / "episode_01.txt", SAMPLES_DIR / "episode_01.pdf")
    create_docx_from_txt(SAMPLES_DIR / "episode_02.txt", SAMPLES_DIR / "episode_02.docx")
    print("Generated episode_01.pdf and episode_02.docx")
