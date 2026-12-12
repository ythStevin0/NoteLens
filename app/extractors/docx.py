"""DOCX extractor preserving heading hierarchy, tables, and logical page boundaries."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Iterator

from docx import Document
from docx.document import Document as DocumentObject
from docx.oxml.table import CT_Tbl
from docx.oxml.text.paragraph import CT_P
from docx.table import Table
from docx.text.paragraph import Paragraph

from app.models import ExtractedPage, ExtractionResult

_WORDS_PER_LOGICAL_PAGE = 420
_HEADING_NUM_RE = re.compile(r"^(?:bab\s+\d+|chapter\s+\d+|\d+(?:\.\d+){0,2}\s+\S+)", re.IGNORECASE)


def _iter_block_items(parent: DocumentObject) -> Iterator[Paragraph | Table]:
    """Yield paragraphs and tables in exact document body order."""
    body = parent.element.body
    for child in body.iterchildren():
        if isinstance(child, CT_P):
            yield Paragraph(child, parent)
        elif isinstance(child, CT_Tbl):
            yield Table(child, parent)


def _has_explicit_page_break(paragraph: Paragraph) -> bool:
    """Check whether paragraph contains a manual page break or pageBreakBefore."""
    ppr = paragraph._p.pPr
    if ppr is not None and ppr.pageBreakBefore is not None:
        return True
    for elem in paragraph._p.iter():
        if elem.tag.endswith("}br") and elem.attrib.get(
            "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}type"
        ) == "page":
            return True
        if elem.tag.endswith("}lastRenderedPageBreak"):
            return True
    return False


def _is_heading(paragraph: Paragraph) -> bool:
    style_name = (paragraph.style.name if paragraph.style else "") or ""
    if style_name.lower().startswith("heading") or style_name.lower().startswith("title"):
        return True
    text = paragraph.text.strip()
    if not text or len(text) > 120:
        return False
    if _HEADING_NUM_RE.match(text):
        return True
    runs = [r for r in paragraph.runs if r.text.strip()]
    if runs and all(bool(r.bold) for r in runs) and len(text.split()) <= 10:
        return True
    return False


def _table_to_text(table: Table) -> str:
    rows: list[str] = []
    for row in table.rows:
        cells = [re.sub(r"\s+", " ", cell.text).strip() for cell in row.cells]
        if any(cells):
            rows.append(" | ".join(cells))
    return "\n".join(rows)


def extract_docx(path: Path) -> ExtractionResult:
    """Extract text and chapter titles per page/logical section from a DOCX file."""
    try:
        doc = Document(str(path))
    except Exception as exc:
        return ExtractionResult(file_type="docx", page_count=0, error=f"Gagal membuka DOCX: {exc}")

    try:
        pages: list[ExtractedPage] = []
        current_blocks: list[str] = []
        current_words = 0
        current_chapter = ""
        page_chapter = ""
        page_num = 1

        def flush_page() -> None:
            nonlocal page_num, current_blocks, current_words, page_chapter
            body = "\n\n".join(current_blocks).strip()
            if body:
                pages.append(
                    ExtractedPage(
                        page_number=page_num,
                        text=body,
                        chapter_title=page_chapter or current_chapter,
                    )
                )
                page_num += 1
            current_blocks = []
            current_words = 0
            page_chapter = current_chapter

        for item in _iter_block_items(doc):
            if isinstance(item, Paragraph):
                if _has_explicit_page_break(item) and current_blocks:
                    flush_page()
                text = item.text.strip()
                if not text:
                    continue
                if _is_heading(item):
                    current_chapter = text
                    if not page_chapter:
                        page_chapter = current_chapter
                current_blocks.append(text)
                current_words += len(text.split())
            elif isinstance(item, Table):
                table_text = _table_to_text(item)
                if table_text:
                    current_blocks.append(table_text)
                    current_words += len(table_text.split())

            if current_words >= _WORDS_PER_LOGICAL_PAGE:
                flush_page()

        flush_page()
        if not pages:
            pages.append(ExtractedPage(page_number=1, text="", chapter_title=""))

        return ExtractionResult(file_type="docx", page_count=len(pages), pages=pages)
    except Exception as exc:
        return ExtractionResult(file_type="docx", page_count=0, error=f"Kesalahan mengekstrak DOCX: {exc}")
