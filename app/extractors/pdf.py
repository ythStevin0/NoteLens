"""PDF extractor using PyMuPDF (fitz) with TOC/font heading detection and OCR fallback."""

from __future__ import annotations

import io
import re
from pathlib import Path
from typing import Any

import pymupdf as fitz
from PIL import Image

from app.extractors.ocr import ocr_pil_image
from app.models import ExtractedPage, ExtractionResult

_CHAPTER_PATTERN = re.compile(
    r"^(?:bab\s+\d+|chapter\s+\d+|pertemuan\s+\d+|minggu\s+\d+|\d+(?:\.\d+){0,2}\s+[A-Z])",
    re.IGNORECASE,
)


def _build_toc_page_map(doc: fitz.Document) -> dict[int, str]:
    """Map 1-based page number to nearest TOC title."""
    page_titles: dict[int, str] = {}
    try:
        toc = doc.get_toc(simple=True)
    except Exception:
        return page_titles

    sorted_entries: list[tuple[int, str]] = []
    for item in toc:
        if len(item) >= 3 and isinstance(item[2], int) and item[2] >= 1:
            title = str(item[1]).strip()
            if title:
                sorted_entries.append((item[2], title))
    sorted_entries.sort(key=lambda pair: pair[0])

    if not sorted_entries:
        return page_titles

    current_title = ""
    entry_idx = 0
    for page_num in range(1, doc.page_count + 1):
        while entry_idx < len(sorted_entries) and sorted_entries[entry_idx][0] <= page_num:
            current_title = sorted_entries[entry_idx][1]
            entry_idx += 1
        if current_title:
            page_titles[page_num] = current_title
    return page_titles


def _infer_heading_from_blocks(page: fitz.Page) -> str:
    """Heuristically extract the most prominent heading on a PDF page."""
    try:
        data: dict[str, Any] = page.get_text("dict")
    except Exception:
        return ""

    spans_info: list[tuple[float, bool, float, str]] = []
    sizes: list[float] = []

    for block in data.get("blocks", []):
        if block.get("type") != 0:
            continue
        for line in block.get("lines", []):
            line_text_parts: list[str] = []
            max_size = 0.0
            is_bold = False
            y0 = float(line.get("bbox", [0, 0, 0, 0])[1])
            for span in line.get("spans", []):
                text = (span.get("text") or "").strip()
                if not text:
                    continue
                size = float(span.get("size") or 0.0)
                flags = int(span.get("flags") or 0)
                font_name = str(span.get("font") or "").lower()
                sizes.append(size)
                max_size = max(max_size, size)
                if (flags & 16) or "bold" in font_name or "black" in font_name:
                    is_bold = True
                line_text_parts.append(text)
            joined = " ".join(line_text_parts).strip()
            if joined and 3 <= len(joined) <= 120:
                spans_info.append((max_size, is_bold, y0, joined))

    if not spans_info or not sizes:
        return ""

    sizes_sorted = sorted(sizes)
    median_size = sizes_sorted[len(sizes_sorted) // 2]

    # Prefer larger-than-body or bold top-of-page lines or explicit chapter patterns
    candidates: list[tuple[float, str]] = []
    for size, is_bold, y0, text in spans_info:
        if text.isdigit():
            continue
        score = 0.0
        if size >= median_size * 1.18:
            score += 3.0 + (size - median_size) * 0.2
        elif is_bold and len(text.split()) <= 12:
            score += 1.5
        if _CHAPTER_PATTERN.match(text):
            score += 2.5
        if y0 < page.rect.height * 0.35:
            score += 0.8
        if score >= 2.0:
            candidates.append((score, text))

    if not candidates:
        return ""
    candidates.sort(key=lambda item: item[0], reverse=True)
    return candidates[0][1]


def extract_pdf(
    path: Path,
    ocr_enabled: bool = True,
    ocr_languages: str = "ind+eng",
    min_text_chars_per_page: int = 40,
    ocr_dpi: int = 200,
    tesseract_cmd: str = "",
) -> ExtractionResult:
    """Extract text page-by-page from a PDF, falling back to OCR for scanned pages."""
    try:
        doc = fitz.open(path)
    except Exception as exc:
        return ExtractionResult(file_type="pdf", page_count=0, error=f"Gagal membuka PDF: {exc}")

    try:
        if doc.needs_pass:
            return ExtractionResult(
                file_type="pdf",
                page_count=doc.page_count,
                error="PDF dilindungi kata sandi (encrypted) dan tidak dapat diekstrak.",
            )

        toc_map = _build_toc_page_map(doc)
        pages: list[ExtractedPage] = []
        warnings: list[str] = []
        last_chapter = ""
        ocr_missing_warned = False

        for idx in range(doc.page_count):
            page_num = idx + 1
            page = doc.load_page(idx)
            raw_text = (page.get_text("text") or "").strip()

            detected_heading = toc_map.get(page_num) or _infer_heading_from_blocks(page)
            if detected_heading:
                last_chapter = detected_heading
            chapter_title = detected_heading or last_chapter

            ocr_used = False
            ocr_low_quality = False
            ocr_confidence: float | None = None

            if len(raw_text) < min_text_chars_per_page and ocr_enabled:
                # Check whether the page actually contains visual content (images/drawings)
                has_visuals = bool(page.get_images(full=False) or page.get_drawings())
                if has_visuals or len(raw_text) == 0:
                    pix = page.get_pixmap(dpi=ocr_dpi, alpha=False)
                    with Image.open(io.BytesIO(pix.tobytes("png"))) as pil_img:
                        ocr_text, conf, low_q, warn = ocr_pil_image(
                            pil_img,
                            languages=ocr_languages,
                            configured_cmd=tesseract_cmd,
                        )
                    if ocr_text:
                        raw_text = f"{raw_text}\n{ocr_text}".strip() if raw_text else ocr_text
                        ocr_used = True
                        ocr_low_quality = low_q
                        ocr_confidence = conf
                        if low_q:
                            warnings.append(
                                f"Halaman {page_num}: kualitas OCR rendah"
                                + (f" ({conf:.1f}%)" if conf is not None else "")
                            )
                    elif warn and not ocr_missing_warned:
                        warnings.append(f"Halaman {page_num}: {warn}")
                        if "tidak tersedia" in warn.lower():
                            ocr_missing_warned = True

            pages.append(
                ExtractedPage(
                    page_number=page_num,
                    text=raw_text,
                    chapter_title=chapter_title,
                    ocr_used=ocr_used,
                    ocr_low_quality=ocr_low_quality,
                    ocr_confidence=ocr_confidence,
                )
            )

        return ExtractionResult(
            file_type="pdf",
            page_count=doc.page_count,
            pages=pages,
            warnings=warnings,
        )
    except Exception as exc:
        return ExtractionResult(
            file_type="pdf",
            page_count=0,
            error=f"Kesalahan saat mengekstrak PDF: {exc}",
        )
    finally:
        doc.close()
