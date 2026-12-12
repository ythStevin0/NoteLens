"""Structure-aware chunker targeting 200-500 tokens with 10-15% overlap and chapter titles."""

from __future__ import annotations

import re

from app.models import ExtractedPage, TextChunk

_TOKEN_RE = re.compile(r"\w+|[^\w\s]", re.UNICODE)
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")


def estimate_tokens(text: str) -> int:
    """Estimate token count deterministically without loading external tokenizers."""
    if not text:
        return 0
    return len(_TOKEN_RE.findall(text))


def _split_oversized_unit(text: str, max_tokens: int) -> list[str]:
    """Split a long paragraph along sentence boundaries or word windows."""
    sentences = [s.strip() for s in _SENTENCE_SPLIT_RE.split(text.strip()) if s.strip()]
    if len(sentences) <= 1:
        words = text.split()
        if not words:
            return []
        # Approximate ~0.8 words per regex token when punctuation is present
        step = max(30, int(max_tokens * 0.78))
        return [" ".join(words[i : i + step]) for i in range(0, len(words), step)]

    units: list[str] = []
    current: list[str] = []
    current_tokens = 0
    for sentence in sentences:
        sent_tokens = estimate_tokens(sentence)
        if sent_tokens > max_tokens:
            if current:
                units.append(" ".join(current))
                current = []
                current_tokens = 0
            words = sentence.split()
            step = max(30, int(max_tokens * 0.78))
            units.extend(" ".join(words[i : i + step]) for i in range(0, len(words), step))
            continue

        if current_tokens + sent_tokens > max_tokens and current:
            units.append(" ".join(current))
            current = [sentence]
            current_tokens = sent_tokens
        else:
            current.append(sentence)
            current_tokens += sent_tokens

    if current:
        units.append(" ".join(current))
    return units


def _take_overlap_tail(blocks: list[str], target_overlap_tokens: int) -> list[str]:
    """Select trailing blocks/sentences to provide 10-15% overlap into the next chunk."""
    if target_overlap_tokens <= 0 or not blocks:
        return []

    combined = " ".join(blocks)
    sentences = [s.strip() for s in _SENTENCE_SPLIT_RE.split(combined) if s.strip()]
    if not sentences:
        return []

    selected: list[str] = []
    token_sum = 0
    for sentence in reversed(sentences):
        sent_tokens = estimate_tokens(sentence)
        if selected and token_sum + sent_tokens > target_overlap_tokens * 1.4:
            break
        selected.insert(0, sentence)
        token_sum += sent_tokens
        if token_sum >= target_overlap_tokens:
            break

    if not selected:
        words = combined.split()
        tail_words = max(12, int(target_overlap_tokens * 0.75))
        return [" ".join(words[-tail_words:])]
    return [" ".join(selected)]


def _format_chunk_text(chapter_title: str, body: str) -> str:
    """Ensure chapter title is included cleanly in the chunk text (FR-04)."""
    cleaned_body = body.strip()
    cleaned_chapter = chapter_title.strip()
    if not cleaned_chapter:
        return cleaned_body
    first_line = cleaned_body.splitlines()[0].strip() if cleaned_body else ""
    if cleaned_chapter.lower() in first_line.lower():
        return cleaned_body
    return f"[{cleaned_chapter}]\n{cleaned_body}"


def chunk_pages(
    pages: list[ExtractedPage],
    min_tokens: int = 180,
    target_tokens: int = 340,
    max_tokens: int = 500,
    overlap_ratio: float = 0.12,
) -> list[TextChunk]:
    """Chunk extracted pages respecting paragraph structure, chapter boundaries, and overlap."""
    chunks: list[TextChunk] = []
    order_index = 0
    overlap_tokens = max(20, int(target_tokens * overlap_ratio))

    for page in pages:
        raw_text = (page.text or "").strip()
        if not raw_text:
            continue

        raw_paragraphs = [p.strip() for p in re.split(r"\n\s*\n", raw_text) if p.strip()]
        units: list[str] = []
        for para in raw_paragraphs:
            if estimate_tokens(para) > max_tokens:
                units.extend(_split_oversized_unit(para, max_tokens=max_tokens))
            else:
                units.append(para)

        if not units:
            continue

        chapter_overhead = estimate_tokens(page.chapter_title) + 3 if page.chapter_title else 0
        current_units: list[str] = []
        current_tokens = chapter_overhead

        for unit in units:
            unit_tokens = estimate_tokens(unit)
            would_exceed = current_units and (
                current_tokens + unit_tokens > max_tokens
                or (current_tokens >= min_tokens and current_tokens + unit_tokens > target_tokens)
            )
            if would_exceed:
                chunk_body = "\n\n".join(current_units)
                full_text = _format_chunk_text(page.chapter_title, chunk_body)
                chunks.append(
                    TextChunk(
                        page_number=page.page_number,
                        chapter_title=page.chapter_title,
                        text=full_text,
                        token_count=estimate_tokens(full_text),
                        order_index=order_index,
                    )
                )
                order_index += 1

                overlap_blocks = _take_overlap_tail(current_units, overlap_tokens)
                # Ensure overlap + new unit does not immediately exceed max_tokens
                overlap_toks = sum(estimate_tokens(b) for b in overlap_blocks)
                if overlap_blocks and (chapter_overhead + overlap_toks + unit_tokens <= max_tokens):
                    current_units = [*overlap_blocks, unit]
                    current_tokens = chapter_overhead + overlap_toks + unit_tokens
                else:
                    current_units = [unit]
                    current_tokens = chapter_overhead + unit_tokens
            else:
                current_units.append(unit)
                current_tokens += unit_tokens

        if current_units:
            chunk_body = "\n\n".join(current_units)
            full_text = _format_chunk_text(page.chapter_title, chunk_body)
            chunks.append(
                TextChunk(
                    page_number=page.page_number,
                    chapter_title=page.chapter_title,
                    text=full_text,
                    token_count=estimate_tokens(full_text),
                    order_index=order_index,
                )
            )
            order_index += 1

    return chunks
