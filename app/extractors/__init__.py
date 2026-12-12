"""Unified extractor dispatch for PDF, DOCX, PPTX, TXT, MD, and images."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from app.extractors.base import classify_file_type
from app.extractors.docx import extract_docx
from app.extractors.ocr import extract_image_file
from app.extractors.pdf import extract_pdf
from app.extractors.pptx import extract_pptx
from app.extractors.text import extract_text_file
from app.models import ExtractionResult


def extract_document(path: Path, config: dict[str, Any] | None = None) -> ExtractionResult:
    """Dispatch document extraction based on extension and OCR settings."""
    file_type = classify_file_type(path)
    if file_type is None:
        return ExtractionResult(
            file_type="unknown",
            page_count=0,
            error=f"Format file tidak didukung: {path.suffix}",
        )

    ocr_cfg = (config or {}).get("ocr", {})
    ocr_enabled = bool(ocr_cfg.get("enabled", True))
    ocr_languages = str(ocr_cfg.get("languages", "ind+eng"))
    min_chars = int(ocr_cfg.get("min_text_chars_per_page", 40))
    ocr_dpi = int(ocr_cfg.get("dpi", 200))
    tesseract_cmd = str(ocr_cfg.get("tesseract_cmd", ""))

    if file_type == "pdf":
        return extract_pdf(
            path,
            ocr_enabled=ocr_enabled,
            ocr_languages=ocr_languages,
            min_text_chars_per_page=min_chars,
            ocr_dpi=ocr_dpi,
            tesseract_cmd=tesseract_cmd,
        )
    if file_type == "docx":
        return extract_docx(path)
    if file_type == "pptx":
        return extract_pptx(path)
    if file_type in ("txt", "md"):
        return extract_text_file(path, file_type=file_type)
    if file_type == "image":
        return extract_image_file(
            path,
            ocr_enabled=ocr_enabled,
            languages=ocr_languages,
            tesseract_cmd=tesseract_cmd,
        )

    return ExtractionResult(file_type=file_type, page_count=0, error="Tipe file tidak dikenali.")
