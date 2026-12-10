from pathlib import Path
import zipfile

import pytest

from app.services.extraction import MAX_SECTION_CHARS, extract_document


def test_txt_preserves_all_text_with_bounded_sections(tmp_path):
    path = tmp_path / "notes.txt"
    path.write_text("Release decision: Friday.\n" + "x" * 12000 + "\nOwner: Ali", encoding="utf-8")
    sections = extract_document(path)
    assert all(len(s["text"]) <= MAX_SECTION_CHARS for s in sections)
    combined = "".join(s["text"] for s in sections)
    assert combined.count("x") == 12000
    assert "Owner: Ali" in combined
    assert sections[0]["locator"].startswith("Lines")


def test_utf16_text_and_binary_rejection(tmp_path):
    path = tmp_path / "unicode.txt"
    path.write_text("Meeting — فیصلہ", encoding="utf-16")
    assert "فیصلہ" in extract_document(path)[0]["text"]
    path.write_bytes(b"not\x00text")
    with pytest.raises(ValueError, match="binary"):
        extract_document(path)


@pytest.mark.parametrize("content", [b"", b"  \n\n"])
def test_no_empty_document(tmp_path, content):
    path = tmp_path / "empty.txt"
    path.write_bytes(content)
    with pytest.raises(ValueError):
        extract_document(path)


def test_pdf_page_citations(tmp_path):
    import pymupdf as fitz
    path = tmp_path / "two-pages.pdf"
    with fitz.open() as pdf:
        pdf.new_page().insert_text((72, 72), "Page one: approved release.")
        pdf.new_page().insert_text((72, 72), "Page two: Sara owns testing.")
        pdf.save(path)
    sections = extract_document(path)
    assert [x["locator"] for x in sections] == ["Page 1", "Page 2"]
    assert "Sara owns testing" in sections[1]["text"]


def test_scanned_pdf_has_explanatory_error(tmp_path):
    import pymupdf as fitz
    path = tmp_path / "scan.pdf"
    with fitz.open() as pdf:
        pdf.new_page()
        pdf.save(path)
    with pytest.raises(ValueError, match="OCR"):
        extract_document(path)


def test_docx_keeps_paragraph_and_table_order(tmp_path):
    from docx import Document
    path = tmp_path / "handover.docx"
    document = Document()
    document.add_paragraph("Before table")
    table = document.add_table(rows=1, cols=2)
    table.cell(0, 0).text = "Owner"
    table.cell(0, 1).text = "Sara"
    document.add_paragraph("After table")
    document.save(path)
    sections = extract_document(path)
    assert [s["text"] for s in sections] == ["Before table", "Owner | Sara", "After table"]
    assert sections[1]["locator"] == "Table 1, row 1"


def test_xlsx_preserves_empty_columns_and_never_evaluates_formulas(tmp_path):
    from openpyxl import Workbook
    path = tmp_path / "tasks.xlsx"
    workbook = Workbook()
    workbook.active.title = "Team Tasks"
    workbook.active.append(["Ali", None, "Review", "=1+1"])
    workbook.save(path)
    sections = extract_document(path)
    assert sections[0]["text"] == "Ali | | Review | =1+1"
    assert sections[0]["locator"] == "Sheet Team Tasks, row 1"


def test_renamed_invalid_office_file_is_rejected(tmp_path):
    path = tmp_path / "pretend.docx"
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("notes.txt", "wrong archive")
    with pytest.raises(ValueError, match="extension"):
        extract_document(path)


def test_unknown_type_and_pdf_impersonation(tmp_path):
    path = tmp_path / "bad.exe"
    path.write_text("fake")
    with pytest.raises(ValueError, match="PDF, DOCX"):
        extract_document(path)
    path = path.rename(path.with_suffix(".pdf"))
    with pytest.raises(ValueError, match="not a PDF"):
        extract_document(path)
