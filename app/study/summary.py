"""Chapter/document summary generator with citations (FR-32) and adjustable depth (FR-33)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from app.generation.llm_client import LocalLLMClient
from app.generation.prompts import extract_citation_indices


async def generate_summary(
    llm_client: LocalLLMClient,
    chunks: list[dict[str, Any]],
    level: str = "ringkas",
    language: str = "id",
) -> dict[str, Any]:
    """Generate a cited summary of selected chapter/file chunks at chosen detail level."""
    if not chunks:
        return {"summary": "", "citations": [], "sources": []}

    context_blocks: list[str] = []
    sources: list[dict[str, Any]] = []
    for idx, chunk in enumerate(chunks, start=1):
        filename = Path(chunk["path_relatif"]).name
        loc = f"slide {chunk['halaman']}" if chunk["tipe"] == "pptx" else f"hal. {chunk['halaman']}"
        context_blocks.append(f"[{idx}] ({filename}, {loc} — {chunk['judul_bab']})\n{chunk['teks']}")
        sources.append(
            {
                "index": idx,
                "chunk_id": chunk["id"],
                "document_id": chunk["document_id"],
                "file": filename,
                "page": int(chunk["halaman"]),
                "location_label": loc,
                "chapter_title": chunk["judul_bab"],
                "text": chunk["teks"],
            }
        )

    level_map_id = {
        "ringkas": "Ringkasan padat berbentuk poin-poin inti (maksimal 6 poin).",
        "sederhana": "Penjelasan dengan bahasa sederhana dan mudah dipahami mahasiswa baru.",
        "mendalam": "Ringkasan terstruktur mendalam mencakup konsep, mekanisme, dan detail penting dari materi.",
    }
    level_map_en = {
        "ringkas": "Concise bullet-point summary of core ideas (at most 6 bullets).",
        "sederhana": "Simple, beginner-friendly explanation grounded in the material.",
        "mendalam": "Comprehensive structured summary covering concepts, mechanisms, and key details.",
    }
    style_note = (level_map_en if language == "en" else level_map_id).get(
        level, level_map_id["ringkas"]
    )

    sys_prompt = (
        "You are a study assistant. Summarize ONLY from the numbered context below. "
        "Every point must cite its source like [1]."
        if language == "en"
        else "Kamu asisten belajar. Rangkum HANYA berdasarkan konteks bernomor di bawah. "
        "Setiap poin wajib menyertakan sitasi seperti [1]. Jangan mengarang informasi di luar konteks."
    )

    user_prompt = (
        f"Tingkat penjelasan: {style_note}\n\n"
        "MATERI:\n" + "\n\n".join(context_blocks)
    )

    summary_text = await llm_client.complete(
        [
            {"role": "system", "content": sys_prompt},
            {"role": "user", "content": user_prompt},
        ],
        temperature=0.1,
        max_tokens=1200,
    )
    cited_indices = extract_citation_indices(summary_text, max_index=len(sources))
    return {
        "summary": summary_text,
        "citations": cited_indices,
        "sources": sources,
        "level": level,
    }
