"""Practice quiz generator (FR-30) from selected document or chapter chunks."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from app.generation.llm_client import LocalLLMClient


def _extract_json_array(raw_text: str) -> list[dict[str, Any]]:
    """Robustly parse JSON array even if local small LLM wraps it in markdown fences."""
    cleaned = raw_text.strip()
    fence_match = re.search(r"```(?:json)?\s*(.*?)```", cleaned, re.DOTALL | re.IGNORECASE)
    if fence_match:
        cleaned = fence_match.group(1).strip()

    start = cleaned.find("[")
    end = cleaned.rfind("]")
    if start != -1 and end != -1 and end > start:
        cleaned = cleaned[start : end + 1]

    parsed = json.loads(cleaned)
    if isinstance(parsed, list):
        return [item for item in parsed if isinstance(item, dict)]
    if isinstance(parsed, dict) and isinstance(parsed.get("questions"), list):
        return [item for item in parsed["questions"] if isinstance(item, dict)]
    return []


def collect_study_chunks(
    store: Any,
    document_id: int | None = None,
    chapter_title: str | None = None,
    max_chunks: int = 10,
) -> list[dict[str, Any]]:
    """Load chunks from a selected file and optional chapter for study generation."""
    conn = store.connect()
    try:
        where = ["d.status_indexing = 'ok'"]
        params: list[Any] = []
        if document_id is not None:
            where.append("c.document_id = ?")
            params.append(int(document_id))
        if chapter_title:
            where.append("LOWER(c.judul_bab) LIKE LOWER(?)")
            params.append(f"%{chapter_title.strip()}%")

        rows = conn.execute(
            f"""
            SELECT c.id, c.document_id, c.halaman, c.judul_bab, c.teks, c.urutan,
                   d.path_relatif, d.tipe
            FROM chunks c
            JOIN documents d ON d.id = c.document_id
            WHERE {' AND '.join(where)}
            ORDER BY c.document_id ASC, c.halaman ASC, c.urutan ASC
            LIMIT ?
            """,
            [*params, max_chunks],
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


async def generate_quiz(
    llm_client: LocalLLMClient,
    chunks: list[dict[str, Any]],
    num_mcq: int = 3,
    num_essay: int = 2,
    language: str = "id",
) -> dict[str, Any]:
    """Generate multiple choice and short essay practice questions strictly from material chunks."""
    if not chunks:
        return {"questions": [], "sources": []}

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

    lang_instruction = (
        "Write all questions, options, answer keys, and explanations in English."
        if language == "en"
        else "Tulis seluruh soal, pilihan jawaban, kunci jawaban, dan pembahasan dalam bahasa Indonesia (sesuai materi)."
    )

    prompt = (
        f"Buat {num_mcq} soal pilihan ganda (type: 'mcq') dan {num_essay} soal esai singkat (type: 'essay') "
        "HANYA berdasarkan materi di bawah.\n"
        f"{lang_instruction}\n"
        "Kembalikan HANYA JSON array valid dengan struktur per elemen:\n"
        "{\n"
        '  "type": "mcq" atau "essay",\n'
        '  "question": "teks pertanyaan",\n'
        '  "options": ["A. ...", "B. ...", "C. ...", "D. ..."],  // kosong [] jika essay\n'
        '  "answer": "jawaban benar (mis. B. ... atau jawaban ringkas)",\n'
        '  "explanation": "penjelasan singkat",\n'
        '  "source_index": 1\n'
        "}\n\n"
        "MATERI:\n" + "\n\n".join(context_blocks)
    )

    raw = await llm_client.complete(
        [
            {"role": "system", "content": "Kamu pembuat soal latihan kuliah yang akurat dan hanya bersumber dari teks yang diberikan."},
            {"role": "user", "content": prompt},
        ],
        temperature=0.2,
        max_tokens=1600,
    )

    questions: list[dict[str, Any]] = []
    try:
        parsed = _extract_json_array(raw)
        for item in parsed:
            src_idx = int(item.get("source_index", 1))
            src = sources[src_idx - 1] if 1 <= src_idx <= len(sources) else sources[0]
            questions.append(
                {
                    "type": "essay" if str(item.get("type", "")).lower() == "essay" else "mcq",
                    "question": str(item.get("question", "")).strip(),
                    "options": item.get("options") if isinstance(item.get("options"), list) else [],
                    "answer": str(item.get("answer", "")).strip(),
                    "explanation": str(item.get("explanation", "")).strip(),
                    "citation": f"{src['file']}, {src['location_label']}",
                    "source_index": src["index"],
                }
            )
    except Exception:
        questions = [
            {
                "type": "essay",
                "question": "Ringkasan soal (output mentah model):",
                "options": [],
                "answer": raw,
                "explanation": "Model tidak mengembalikan JSON terstruktur; menampilkan hasil langsung.",
                "citation": f"{sources[0]['file']}, {sources[0]['location_label']}",
                "source_index": 1,
            }
        ]

    return {"questions": questions, "sources": sources}
