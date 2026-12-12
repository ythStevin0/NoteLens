"""Flashcard generator (FR-31) and Anki-compatible CSV exporter (FR-34)."""

from __future__ import annotations

import csv
import io
import json
import re
from pathlib import Path
from typing import Any

from app.generation.llm_client import LocalLLMClient


def _parse_cards_json(raw_text: str) -> list[dict[str, Any]]:
    cleaned = raw_text.strip()
    fence = re.search(r"```(?:json)?\s*(.*?)```", cleaned, re.DOTALL | re.IGNORECASE)
    if fence:
        cleaned = fence.group(1).strip()
    start = cleaned.find("[")
    end = cleaned.rfind("]")
    if start != -1 and end != -1 and end > start:
        cleaned = cleaned[start : end + 1]
    parsed = json.loads(cleaned)
    if isinstance(parsed, list):
        return [x for x in parsed if isinstance(x, dict)]
    if isinstance(parsed, dict) and isinstance(parsed.get("flashcards"), list):
        return [x for x in parsed["flashcards"] if isinstance(x, dict)]
    return []


async def generate_flashcards(
    llm_client: LocalLLMClient,
    chunks: list[dict[str, Any]],
    count: int = 8,
    language: str = "id",
) -> dict[str, Any]:
    """Generate term-definition flashcards grounded in selected lecture chunks."""
    if not chunks:
        return {"flashcards": [], "sources": []}

    context_blocks: list[str] = []
    sources: list[dict[str, Any]] = []
    for idx, chunk in enumerate(chunks, start=1):
        filename = Path(chunk["path_relatif"]).name
        loc = f"slide {chunk['halaman']}" if chunk["tipe"] == "pptx" else f"hal. {chunk['halaman']}"
        context_blocks.append(f"[{idx}] ({filename}, {loc} — {chunk['judul_bab']})\n{chunk['teks']}")
        sources.append(
            {
                "index": idx,
                "file": filename,
                "page": int(chunk["halaman"]),
                "location_label": loc,
                "chapter_title": chunk["judul_bab"],
            }
        )

    lang_hint = (
        "Write all flashcards in English."
        if language == "en"
        else "Tulis istilah dan definisi flashcard dalam bahasa Indonesia (pertahankan istilah teknis asli)."
    )

    prompt = (
        f"Ekstrak hingga {count} flashcard istilah dan definisi terpenting HANYA dari materi berikut.\n"
        f"{lang_hint}\n"
        "Kembalikan HANYA JSON array valid dengan format:\n"
        '[{"front": "Istilah / Konsep", "back": "Definisi ringkas & akurat sesuai materi", "source_index": 1}]\n\n'
        "MATERI:\n" + "\n\n".join(context_blocks)
    )

    raw = await llm_client.complete(
        [
            {"role": "system", "content": "Kamu membuat flashcard belajar yang ringkas, faktual, dan bersumber ketat dari materi."},
            {"role": "user", "content": prompt},
        ],
        temperature=0.1,
        max_tokens=1400,
    )

    cards: list[dict[str, Any]] = []
    try:
        parsed = _parse_cards_json(raw)
        for item in parsed:
            src_idx = int(item.get("source_index", 1))
            src = sources[src_idx - 1] if 1 <= src_idx <= len(sources) else sources[0]
            front = str(item.get("front", "")).strip()
            back = str(item.get("back", "")).strip()
            if front and back:
                tag_clean = re.sub(r"[^a-zA-Z0-9_-]+", "_", Path(src["file"]).stem).strip("_")
                cards.append(
                    {
                        "front": front,
                        "back": back,
                        "citation": f"{src['file']}, {src['location_label']}",
                        "chapter_title": src["chapter_title"],
                        "tags": f"notelens {tag_clean}",
                    }
                )
    except Exception:
        pass

    return {"flashcards": cards, "sources": sources, "raw": raw if not cards else ""}


def flashcards_to_anki_csv(cards: list[dict[str, Any]]) -> str:
    """Export flashcards to Anki-importable CSV (Front, Back with source citation, Tags)."""
    buf = io.StringIO()
    writer = csv.writer(buf, quoting=csv.QUOTE_MINIMAL)
    for card in cards:
        front = str(card.get("front", "")).strip()
        back = str(card.get("back", "")).strip()
        citation = str(card.get("citation", "")).strip()
        tags = str(card.get("tags", "notelens")).strip()
        if not front or not back:
            continue
        back_with_source = f"{back}<br><small>Sumber: {citation}</small>" if citation else back
        writer.writerow([front, back_with_source, tags])
    return buf.getvalue()
