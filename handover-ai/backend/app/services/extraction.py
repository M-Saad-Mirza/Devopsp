"""Extract reviewable text without running macros, formulas, or document scripts.

The returned sections are stored in SQL. Preview and document approval therefore
remain available even when the local AI services have not been configured.
"""
from __future__ import annotations

from pathlib import Path
import re
import zipfile

SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".xlsx", ".txt"}
MAX_FILE_BYTES = 25 * 1024 * 1024
MAX_TEXT_CHARS = 2_000_000
MAX_SECTION_CHARS = 3000
MAX_ZIP_BYTES = 100 * 1024 * 1024


def _clean(text: str) -> str:
    text = text.replace("\x00", "").replace("\r\n", "\n").replace("\r", "\n")
    return "\n".join(re.sub(r"[\t ]+", " ", line).strip() for line in text.splitlines()).strip()


def _sections(text: str, locator: str):
    text = _clean(text)
    while text:
        if len(text) <= MAX_SECTION_CHARS:
            yield {"text": text, "locator": locator}
            return
        split = text.rfind("\n", 0, MAX_SECTION_CHARS)
        if split < MAX_SECTION_CHARS // 2:
            split = text.rfind(" ", 0, MAX_SECTION_CHARS)
        if split < MAX_SECTION_CHARS // 2:
            split = MAX_SECTION_CHARS
        yield {"text": text[:split].strip(), "locator": locator}
        text = text[split:].strip()


def _check_office_zip(path: Path, required_entry: str) -> None:
    try:
        with zipfile.ZipFile(path) as z:
            files = z.infolist()
            if len(files) > 10_000 or sum(x.file_size for x in files) > MAX_ZIP_BYTES:
                raise ValueError("This Office file expands beyond the supported 100 MB limit.")
            if required_entry not in z.namelist():
                raise ValueError("The file content does not match its document extension.")
            if any(x.flag_bits & 1 for x in files):
                raise ValueError("Password-protected Office files are not supported.")
    except zipfile.BadZipFile as exc:
        raise ValueError("This Office file is damaged or is not a valid DOCX/XLSX file.") from exc


def _read_pdf(path: Path):
    import pymupdf as fitz

    with path.open("rb") as f:
        if b"%PDF-" not in f.read(1024):
            raise ValueError("The file content is not a PDF.")
    with fitz.open(path) as pdf:
        if pdf.needs_pass:
            raise ValueError("Password-protected PDFs are not supported. Upload an unlocked copy.")
        if pdf.page_count > 500:
            raise ValueError("PDFs are limited to 500 pages per file.")
        for page_number, page in enumerate(pdf, 1):
            yield from _sections(page.get_text("text", sort=True), f"Page {page_number}")


def _read_docx(path: Path):
    from docx import Document
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    _check_office_zip(path, "word/document.xml")
    document = Document(path)
    paragraph_number = table_number = 0
    for block in document.iter_inner_content():
        if isinstance(block, Paragraph):
            paragraph_number += 1
            yield from _sections(block.text, f"Paragraph {paragraph_number}")
        elif isinstance(block, Table):
            table_number += 1
            if len(block.rows) > 20_000:
                raise ValueError("A Word table exceeds the supported 20,000-row limit.")
            for i, row in enumerate(block.rows, 1):
                text = " | ".join(c.text.strip() for c in row.cells)
                yield from _sections(text, f"Table {table_number}, row {i}")


def _read_xlsx(path: Path):
    from openpyxl import load_workbook

    _check_office_zip(path, "xl/workbook.xml")
    # Formulas are displayed as source text, never evaluated by the application.
    workbook = load_workbook(path, read_only=True, data_only=False, keep_links=False)
    cell_count = 0
    try:
        if len(workbook.worksheets) > 100:
            raise ValueError("Workbooks are limited to 100 sheets.")
        for sheet in workbook.worksheets:
            if (sheet.max_row or 0) * (sheet.max_column or 0) > 200_000:
                raise ValueError("A worksheet exceeds the supported 200,000-cell limit.")
            for row_number, row in enumerate(sheet.iter_rows(values_only=True), 1):
                cell_count += len(row)
                if cell_count > 200_000:
                    raise ValueError("The workbook exceeds the supported 200,000-cell limit.")
                if not any(c is not None for c in row):
                    continue
                # Preserve empty columns rather than sliding data into the wrong column.
                text = " | ".join("" if c is None else str(c) for c in row)
                yield from _sections(text, f"Sheet {sheet.title}, row {row_number}")
    finally:
        workbook.close()


def _read_txt(path: Path):
    data = path.read_bytes()
    try:
        encoding = "utf-16" if data.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8-sig"
        text = data.decode(encoding)
    except UnicodeError as exc:
        raise ValueError("Text files must use UTF-8 or BOM-marked UTF-16 encoding.") from exc
    if "\x00" in text:
        raise ValueError("The TXT file contains binary data.")
    group: list[str] = []
    first = 1
    size = 0
    for number, line in enumerate(text.splitlines(), 1):
        if group and size + len(line) > MAX_SECTION_CHARS:
            yield from _sections("\n".join(group), f"Lines {first}–{number - 1}")
            group, size, first = [], 0, number
        group.append(line)
        size += len(line) + 1
    if group:
        yield from _sections("\n".join(group), f"Lines {first}–{len(text.splitlines())}")


def extract_document(path: Path | str) -> list[dict[str, str]]:
    """Validate and extract an uploaded file; error messages are safe for the UI."""
    path = Path(path)
    suffix = path.suffix.lower()
    readers = {".pdf": _read_pdf, ".docx": _read_docx, ".xlsx": _read_xlsx, ".txt": _read_txt}
    if suffix not in readers:
        raise ValueError("Upload a PDF, DOCX, XLSX, or TXT file.")
    if not path.is_file() or path.stat().st_size == 0:
        raise ValueError("The uploaded file is empty.")
    if path.stat().st_size > MAX_FILE_BYTES:
        raise ValueError("Documents are limited to 25 MB per file.")
    result: list[dict[str, str]] = []
    text_chars = 0
    try:
        for section in readers[suffix](path):
            text_chars += len(section["text"])
            if text_chars > MAX_TEXT_CHARS or len(result) >= 20_000:
                raise ValueError("This document contains too much text. Split it into smaller files.")
            result.append(section)
    except (ValueError, ImportError):
        raise
    except Exception as exc:
        raise ValueError("The document could not be read. Check that it is valid and not encrypted.") from exc
    if not result:
        raise ValueError("No readable text was found. Scanned images require OCR before uploading.")
    return result
