"""TXT and Markdown extractor preserving headings and logical page sections."""

from __future__ import annotations

import re
from pathlib import Path

from app.models import ExtractedPage, ExtractionResult

_MD_HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$")
_TXT_HEADING_RE = re.compile(r"^(?:bab\s+\d+|chapter\s+\d+|\d+(?:\.\d+){0,2}\s+[A-Z].+)$", re.IGNORECASE)
_WORDS_PER_SECTION = 420


def _read_text_with_fallback(path: Path) -> str:
    raw = path.read_bytes()
    for encoding in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def extract_text_file(path: Path, file_type: str = "txt") -> ExtractionResult:
    """Extract TXT or Markdown into logical section pages with heading tracking."""
    try:
        content = _read_text_with_fallback(path)
    except Exception as exc:
        return ExtractionResult(file_type=file_type, page_count=0, error=f"Gagal membaca file teks: {exc}")

    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", content) if p.strip()]
    if not paragraphs:
        return ExtractionResult(
            file_type=file_type,
            page_count=1,
            pages=[ExtractedPage(page_number=1, text="", chapter_title=path.stem)],
        )

    pages: list[ExtractedPage] = []
    current_blocks: list[str] = []
    current_words = 0
    current_chapter = path.stem
    page_chapter = current_chapter
    page_num = 1

    def flush() -> None:
        nonlocal page_num, current_blocks, current_words, page_chapter
        text = "\n\n".join(current_blocks).strip()
        if text:
            pages.append(
                ExtractedPage(
                    page_number=page_num,
                    text=text,
                    chapter_title=page_chapter or current_chapter,
                )
            )
            page_num += 1
        current_blocks = []
        current_words = 0
        page_chapter = current_chapter

    for para in paragraphs:
        first_line = para.splitlines()[0].strip()
        heading_match = _MD_HEADING_RE.match(first_line)
        is_heading = False
        heading_text = ""

        if heading_match:
            is_heading = True
            heading_text = heading_match.group(2).strip()
        elif file_type == "txt" and len(first_line) <= 100 and _TXT_HEADING_RE.match(first_line):
            is_heading = True
            heading_text = first_line

        if is_heading:
            # Start a fresh section when a top-level heading appears after substantial content
            if current_words >= 120:
                flush()
            current_chapter = heading_text
            page_chapter = current_chapter

        current_blocks.append(para)
        current_words += len(para.split())
        if current_words >= _WORDS_PER_SECTION:
            flush()

    flush()
    return ExtractionResult(file_type=file_type, page_count=len(pages), pages=pages)
