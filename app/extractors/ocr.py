"""OCR extractor using Tesseract (ind+eng) with confidence tracking and safe fallbacks."""

from __future__ import annotations

import os
import shutil
from pathlib import Path
from typing import Any

from PIL import Image, ImageOps

from app.models import ExtractedPage, ExtractionResult

_COMMON_TESSERACT_PATHS = [
    Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe"),
    Path(r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe"),
]


def find_tesseract_binary(configured_cmd: str = "") -> str | None:
    """Locate tesseract executable from config, PATH, or standard Windows locations."""
    if configured_cmd:
        candidate = Path(configured_cmd)
        if candidate.exists():
            return str(candidate)
    which_cmd = shutil.which("tesseract")
    if which_cmd:
        return which_cmd
    for path in _COMMON_TESSERACT_PATHS:
        if path.exists():
            return str(path)
    app_local = Path(__file__).resolve().parent.parent.parent / "models" / "tesseract" / "tesseract.exe"
    if app_local.exists():
        return str(app_local)
    return None


def get_ocr_status(configured_cmd: str = "") -> dict[str, Any]:
    """Return OCR engine availability and installed languages."""
    cmd = find_tesseract_binary(configured_cmd)
    if not cmd:
        return {
            "available": False,
            "tesseract_cmd": None,
            "languages": [],
            "message": "Tesseract OCR belum terpasang. PDF hasil scan dan gambar tetap tercatat namun tidak di-OCR.",
        }
    try:
        import pytesseract

        pytesseract.pytesseract.tesseract_cmd = cmd
        langs = pytesseract.get_languages(config="")
        return {
            "available": True,
            "tesseract_cmd": cmd,
            "languages": langs,
            "message": "Tesseract OCR siap.",
        }
    except Exception as exc:
        return {
            "available": False,
            "tesseract_cmd": cmd,
            "languages": [],
            "message": f"Tesseract ditemukan tetapi gagal diinisialisasi: {exc}",
        }


def _select_language_string(requested: str, installed: list[str]) -> tuple[str, str | None]:
    if not installed:
        return requested, None
    parts = [p.strip() for p in requested.split("+") if p.strip()]
    available_parts = [p for p in parts if p in installed]
    if available_parts:
        selected = "+".join(available_parts)
        if selected != requested:
            return selected, f"Bahasa OCR '{requested}' tidak lengkap; menggunakan '{selected}'."
        return selected, None
    fallback = "eng" if "eng" in installed else installed[0]
    return fallback, f"Bahasa OCR '{requested}' tidak tersedia; fallback ke '{fallback}'."


def ocr_pil_image(
    image: Image.Image,
    languages: str = "ind+eng",
    configured_cmd: str = "",
) -> tuple[str, float | None, bool, str | None]:
    """Run Tesseract OCR on a PIL Image.

    Returns (text, mean_confidence, low_quality, warning).
    """
    cmd = find_tesseract_binary(configured_cmd)
    if not cmd:
        return "", None, True, "Tesseract OCR tidak tersedia di sistem."

    try:
        import pytesseract
        from pytesseract import Output

        pytesseract.pytesseract.tesseract_cmd = cmd
        try:
            installed_langs = pytesseract.get_languages(config="")
        except Exception:
            installed_langs = []

        selected_lang, lang_warn = _select_language_string(languages, installed_langs)

        # Normalize grayscale + autocontrast for cleaner lecture slide/photo OCR
        prepared = ImageOps.exif_transpose(image)
        if prepared.mode not in ("RGB", "L"):
            prepared = prepared.convert("RGB")
        gray = ImageOps.grayscale(prepared)
        gray = ImageOps.autocontrast(gray)

        data = pytesseract.image_to_data(
            gray,
            lang=selected_lang,
            output_type=Output.DICT,
        )
        words: list[str] = []
        confidences: list[float] = []
        lines_map: dict[tuple[int, int, int], list[str]] = {}

        n_items = len(data.get("text", []))
        for idx in range(n_items):
            raw_word = (data["text"][idx] or "").strip()
            raw_conf = data["conf"][idx]
            try:
                conf = float(raw_conf)
            except (TypeError, ValueError):
                conf = -1.0
            if raw_word:
                block_num = int(data.get("block_num", [0] * n_items)[idx])
                par_num = int(data.get("par_num", [0] * n_items)[idx])
                line_num = int(data.get("line_num", [0] * n_items)[idx])
                lines_map.setdefault((block_num, par_num, line_num), []).append(raw_word)
                words.append(raw_word)
                if conf >= 0:
                    confidences.append(conf)

        reconstructed_lines = [" ".join(line_words) for line_words in lines_map.values() if line_words]
        text = "\n".join(reconstructed_lines).strip()
        mean_conf = (sum(confidences) / len(confidences)) if confidences else None
        low_quality = (mean_conf is not None and mean_conf < 55.0) or len(text) < 25
        return text, mean_conf, low_quality, lang_warn
    except Exception as exc:
        return "", None, True, f"Gagal menjalankan OCR: {exc}"


def extract_image_file(
    path: Path,
    ocr_enabled: bool = True,
    languages: str = "ind+eng",
    tesseract_cmd: str = "",
) -> ExtractionResult:
    """Extract text from an image file using OCR."""
    if not path.exists():
        return ExtractionResult(file_type="image", page_count=0, error="File gambar tidak ditemukan.")

    if not ocr_enabled:
        return ExtractionResult(
            file_type="image",
            page_count=1,
            pages=[
                ExtractedPage(
                    page_number=1,
                    text="",
                    chapter_title=path.stem,
                    ocr_used=False,
                    ocr_low_quality=True,
                    source_image_path=str(path),
                )
            ],
            warnings=["OCR dinonaktifkan pada pengaturan."],
        )

    try:
        with Image.open(path) as img:
            text, conf, low_quality, warn = ocr_pil_image(
                img,
                languages=languages,
                configured_cmd=tesseract_cmd,
            )
    except Exception as exc:
        return ExtractionResult(
            file_type="image",
            page_count=0,
            error=f"Gagal membaca file gambar ({os.path.basename(path)}): {exc}",
        )

    warnings: list[str] = []
    if warn:
        warnings.append(warn)
    if low_quality and text:
        warnings.append(
            f"Kualitas OCR rendah pada gambar {path.name}"
            + (f" (rata-rata keyakinan {conf:.1f}%)" if conf is not None else "")
        )
    elif not text and not warnings:
        warnings.append(f"Tidak ada teks terbaca dari gambar {path.name}.")

    pages = [
        ExtractedPage(
            page_number=1,
            text=text,
            chapter_title=path.stem,
            ocr_used=True,
            ocr_low_quality=low_quality,
            ocr_confidence=conf,
            source_image_path=str(path),
        )
    ]
    return ExtractionResult(file_type="image", page_count=1, pages=pages, warnings=warnings)
