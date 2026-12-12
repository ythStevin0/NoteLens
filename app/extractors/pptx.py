"""PPTX slide extractor including titles, body text, tables, and speaker notes."""

from __future__ import annotations

import re
from pathlib import Path

from pptx import Presentation

from app.models import ExtractedPage, ExtractionResult


def _extract_shape_text(shape) -> list[str]:
    lines: list[str] = []
    if getattr(shape, "has_text_frame", False) and shape.text_frame is not None:
        for para in shape.text_frame.paragraphs:
            text = re.sub(r"\s+", " ", para.text).strip()
            if text:
                lines.append(text)
    if getattr(shape, "has_table", False) and shape.table is not None:
        for row in shape.table.rows:
            cells = [re.sub(r"\s+", " ", cell.text).strip() for cell in row.cells]
            if any(cells):
                lines.append(" | ".join(cells))
    if hasattr(shape, "shapes"):
        for sub_shape in shape.shapes:
            lines.extend(_extract_shape_text(sub_shape))
    return lines


def extract_pptx(path: Path) -> ExtractionResult:
    """Extract text slide-by-slide from a PPTX presentation."""
    try:
        prs = Presentation(str(path))
    except Exception as exc:
        return ExtractionResult(file_type="pptx", page_count=0, error=f"Gagal membuka PPTX: {exc}")

    try:
        pages: list[ExtractedPage] = []
        last_title = ""

        for slide_idx, slide in enumerate(prs.slides, start=1):
            slide_title = ""
            try:
                if slide.shapes.title and slide.shapes.title.text:
                    slide_title = re.sub(r"\s+", " ", slide.shapes.title.text).strip()
            except Exception:
                slide_title = ""

            if slide_title:
                last_title = slide_title
            chapter_title = slide_title or last_title

            parts: list[str] = []
            seen: set[str] = set()
            for shape in slide.shapes:
                for line in _extract_shape_text(shape):
                    if line not in seen:
                        seen.add(line)
                        parts.append(line)

            # Include speaker notes if present
            try:
                if slide.has_notes_slide and slide.notes_slide and slide.notes_slide.notes_text_frame:
                    notes = slide.notes_slide.notes_text_frame.text.strip()
                    if notes:
                        parts.append(f"[Catatan Slide] {notes}")
            except Exception:
                pass

            pages.append(
                ExtractedPage(
                    page_number=slide_idx,
                    text="\n".join(parts).strip(),
                    chapter_title=chapter_title,
                )
            )

        return ExtractionResult(file_type="pptx", page_count=len(pages), pages=pages)
    except Exception as exc:
        return ExtractionResult(file_type="pptx", page_count=0, error=f"Kesalahan mengekstrak PPTX: {exc}")
