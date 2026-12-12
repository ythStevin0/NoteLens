"""Grounded RAG prompts (PRD 13.2), query rewriting (FR-22), and citation mapping (FR-25)."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from app.models import SearchCandidate

_CITATION_GROUP_RE = re.compile(r"\[(\d+(?:\s*,\s*\d+)*)\]")

SYSTEM_PROMPT_ID = (
    "Kamu adalah asisten belajar. Jawab pertanyaan HANYA berdasarkan konteks di bawah.\n"
    "Setiap pernyataan harus diikuti nomor sumber, misalnya [2].\n"
    "Jika konteks tidak memuat jawabannya, jawab: Tidak ditemukan di materi.\n"
    "Jangan menambahkan pengetahuan dari luar konteks. Jawab dalam bahasa yang sama dengan pertanyaan."
)

SYSTEM_PROMPT_EN = (
    "You are a study assistant. Answer the question ONLY based on the context below.\n"
    "Every claim must be followed by its source number, e.g. [2].\n"
    "If the context does not contain the answer, reply: Not found in the materials.\n"
    "Do not add knowledge outside the context. Reply in the same language as the question."
)


def format_location_label(file_type: str, page_number: int) -> str:
    return f"slide {page_number}" if file_type == "pptx" else f"hal. {page_number}"


def build_numbered_context(candidates: list[SearchCandidate]) -> tuple[str, list[dict[str, Any]]]:
    """Format retrieved chunks into numbered source blocks and metadata citations."""
    blocks: list[str] = []
    sources: list[dict[str, Any]] = []

    for idx, cand in enumerate(candidates, start=1):
        filename = Path(cand.path_relatif).name
        loc = format_location_label(cand.file_type, cand.page_number)
        chapter_suffix = f" — {cand.chapter_title}" if cand.chapter_title else ""
        blocks.append(f"[{idx}] ({filename}, {loc}{chapter_suffix})\n{cand.text}")
        sources.append(
            {
                "index": idx,
                "chunk_id": cand.chunk_id,
                "document_id": cand.document_id,
                "file": filename,
                "path_relatif": cand.path_relatif,
                "abs_path": cand.abs_path,
                "file_type": cand.file_type,
                "page": cand.page_number,
                "location_label": loc,
                "chapter_title": cand.chapter_title,
                "text": cand.text,
                "score": round(cand.final_score, 4),
            }
        )

    return "\n\n".join(blocks), sources


def build_qa_messages(
    question: str,
    candidates: list[SearchCandidate],
    language: str = "id",
    detail_level: str = "standar",
) -> tuple[list[dict[str, str]], list[dict[str, Any]]]:
    """Construct strict grounded messages following PRD Section 13.2."""
    context_text, sources = build_numbered_context(candidates)
    sys_prompt = SYSTEM_PROMPT_EN if language == "en" else SYSTEM_PROMPT_ID

    level_hint = ""
    if detail_level == "ringkas":
        level_hint = "\nGaya jawaban: ringkas (2-4 poin inti saja)."
    elif detail_level == "sederhana":
        level_hint = "\nGaya jawaban: sederhana dan mudah dipahami pemula dengan contoh dari konteks bila ada."
    elif detail_level == "mendalam":
        level_hint = "\nGaya jawaban: mendalam dan terstruktur lengkap berdasarkan konteks."

    user_content = f"KONTEKS:\n{context_text}\n\nPERTANYAAN: {question}{level_hint}"
    messages = [
        {"role": "system", "content": sys_prompt},
        {"role": "user", "content": user_content},
    ]
    return messages, sources


def extract_citation_indices(answer_text: str, max_index: int) -> list[int]:
    """Parse all valid 1-based citation numbers [n] or [1, 2] present in answer text."""
    found: list[int] = []
    seen: set[int] = set()
    for match in _CITATION_GROUP_RE.finditer(answer_text):
        for raw_num in match.group(1).split(","):
            try:
                num = int(raw_num.strip())
            except ValueError:
                continue
            if 1 <= num <= max_index and num not in seen:
                seen.add(num)
                found.append(num)
    return found


async def rewrite_query_for_retrieval(
    llm_client: Any,
    question: str,
) -> list[str]:
    """Summarize a long user question into 1-2 focused search queries (FR-22)."""
    cleaned = question.strip()
    if len(cleaned.split()) < 10:
        return [cleaned]

    messages = [
        {
            "role": "system",
            "content": (
                "Ubah pertanyaan panjang mahasiswa menjadi 1 sampai 2 kueri pencarian singkat "
                "berisi kata kunci dan konsep inti. Kembalikan satu kueri per baris tanpa penjelasan."
            ),
        },
        {"role": "user", "content": cleaned},
    ]
    try:
        raw = await llm_client.complete(messages, temperature=0.0, max_tokens=96)
        queries = [
            re.sub(r"^[\d.\-*)\s]+", "", line).strip()
            for line in raw.splitlines()
            if line.strip()
        ]
        valid = [q for q in queries if len(q) >= 3][:2]
        return valid or [cleaned]
    except Exception:
        return [cleaned]
