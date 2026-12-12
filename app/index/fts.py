"""SQLite FTS5 keyword search with BM25 ranking, operator support (AND, OR, quotes), and safe highlighting."""

from __future__ import annotations

import html
import re
import sqlite3
from typing import Any

from app.index.store import IndexStore, resolve_source_path
from app.models import SearchCandidate

_START_MARK = "__NOTELENS_MARK_START__"
_END_MARK = "__NOTELENS_MARK_END__"
_QUERY_TOKEN_RE = re.compile(r'"[^"]+"|\bAND\b|\bOR\b|\bNOT\b|[^\s]+')
_WORD_RE = re.compile(r"[\w]{2,}", re.UNICODE)

_STOPWORDS = {
    "apa", "apakah", "bagaimana", "mengapa", "kenapa", "dimana", "kapan", "siapa",
    "yang", "dan", "atau", "di", "ke", "dari", "untuk", "pada", "dengan", "adalah",
    "itu", "ini", "dalam", "sebagai", "oleh", "tentang", "jelaskan", "sebutkan",
    "what", "how", "why", "where", "when", "who", "which", "is", "are", "was",
    "were", "the", "and", "or", "in", "on", "at", "for", "with", "about", "explain",
    "define", "describe", "of", "to", "a", "an",
}


def build_fts5_query(raw_query: str, use_or_fallback: bool = False) -> tuple[str, list[str]]:
    """Build a safe SQLite FTS5 MATCH expression preserving quotes and AND/OR/NOT operators."""
    cleaned = raw_query.strip()
    if not cleaned:
        return "", []

    # If unbalanced quotes, strip quote characters to avoid syntax error
    if cleaned.count('"') % 2 != 0:
        cleaned = cleaned.replace('"', " ")

    tokens = _QUERY_TOKEN_RE.findall(cleaned)
    out_parts: list[str] = []
    search_terms: list[str] = []

    for tok in tokens:
        if tok in ("AND", "OR", "NOT"):
            if not use_or_fallback and out_parts and out_parts[-1] not in ("AND", "OR", "NOT"):
                out_parts.append(tok)
            continue

        if tok.startswith('"') and tok.endswith('"') and len(tok) >= 3:
            inner = re.sub(r"[^\w\s-]", " ", tok[1:-1]).strip()
            if inner:
                out_parts.append(f'"{inner}"')
                search_terms.extend(_WORD_RE.findall(inner.lower()))
            continue

        # Clean special FTS5 punctuation inside normal words
        subwords = re.findall(r"[\w]+", tok, re.UNICODE)
        if not subwords:
            continue
        if len(subwords) == 1:
            word = subwords[0]
            if use_or_fallback and word.lower() in _STOPWORDS and len(tokens) > 2:
                continue
            out_parts.append(word)
            search_terms.append(word.lower())
        else:
            phrase = " ".join(subwords)
            out_parts.append(f'"{phrase}"')
            search_terms.extend(w.lower() for w in subwords)

    # Remove trailing boolean operators
    while out_parts and out_parts[-1] in ("AND", "OR", "NOT"):
        out_parts.pop()

    if not out_parts:
        # Retry without stopword stripping if everything got filtered
        fallback_words = [w for w in re.findall(r"[\w]+", cleaned, re.UNICODE)]
        if not fallback_words:
            return "", []
        joiner = " OR " if use_or_fallback else " "
        return joiner.join(fallback_words), [w.lower() for w in fallback_words]

    if use_or_fallback:
        terms_only = [p for p in out_parts if p not in ("AND", "OR", "NOT")]
        return " OR ".join(terms_only), list(dict.fromkeys(search_terms))

    # FTS5 implicitly ANDs adjacent tokens; ensure no double operators
    sanitized: list[str] = []
    for part in out_parts:
        if part in ("AND", "OR", "NOT") and (not sanitized or sanitized[-1] in ("AND", "OR", "NOT")):
            continue
        sanitized.append(part)
    return " ".join(sanitized), list(dict.fromkeys(search_terms))


def _sanitize_snippet(raw_snippet: str) -> str:
    escaped = html.escape(raw_snippet)
    return escaped.replace(_START_MARK, "<mark>").replace(_END_MARK, "</mark>")


def _fallback_highlight_snippet(text: str, terms: list[str], max_len: int = 260) -> str:
    clean = " ".join(text.split())
    if not clean:
        return ""
    snippet = clean[:max_len] + ("..." if len(clean) > max_len else "")
    escaped = html.escape(snippet)
    for term in sorted(set(terms), key=len, reverse=True):
        if len(term) < 2:
            continue
        pattern = re.compile(re.escape(html.escape(term)), re.IGNORECASE)
        escaped = pattern.sub(lambda m: f"<mark>{m.group(0)}</mark>", escaped)
    return escaped


def _compute_bm25_confidence(
    raw_bm25_neg: float,
    rank: int,
    text: str,
    terms: list[str],
) -> float:
    """Convert raw SQLite FTS5 BM25 (negative) + term coverage into a [0, 1] confidence score."""
    pos_bm25 = max(0.0, -raw_bm25_neg)
    if terms:
        lower_text = text.lower()
        hits = sum(1 for t in terms if t in lower_text)
        coverage = hits / len(terms)
    else:
        coverage = 0.0
    rank_decay = 1.0 / (1.0 + 0.05 * (rank - 1))

    # On tiny corpora (1-2 chunks), SQLite FTS5 IDF collapses near 0 (-1e-6); rely on term coverage
    if pos_bm25 <= 1e-4:
        score = (0.35 + 0.65 * coverage) * rank_decay if coverage > 0 else 0.0
    else:
        bm25_component = pos_bm25 / (pos_bm25 + 1.5)
        score = (0.55 * bm25_component + 0.45 * coverage) * rank_decay
    return min(1.0, max(0.0, score))


def search_bm25(
    store: IndexStore,
    query: str,
    top_k: int = 30,
    filters: dict[str, Any] | None = None,
) -> list[SearchCandidate]:
    """Execute BM25 search via SQLite FTS5 with optional metadata filters."""
    fts_expr, terms = build_fts5_query(query, use_or_fallback=False)
    if not fts_expr:
        return []

    rows = _run_fts_query(store, fts_expr, top_k=top_k, filters=filters)
    # If strict AND/phrase query yielded nothing and user entered multiple words without explicit OR,
    # retry with OR across content terms so natural-language questions still match BM25 candidates.
    if not rows and " OR " not in fts_expr and '"' not in query:
        or_expr, or_terms = build_fts5_query(query, use_or_fallback=True)
        if or_expr and or_expr != fts_expr:
            rows = _run_fts_query(store, or_expr, top_k=top_k, filters=filters)
            if or_terms:
                terms = or_terms

    candidates: list[SearchCandidate] = []
    for rank, row in enumerate(rows, start=1):
        root = resolve_source_path(row["root_path"], row["portable_path"], store.app_root)
        abs_path = str((root / row["path_relatif"]).resolve())
        raw_bm25 = float(row["bm25_score"])
        bm25_conf = _compute_bm25_confidence(
            raw_bm25,
            rank=rank,
            text=f"{row['judul_bab']} {row['teks']}",
            terms=terms,
        )
        raw_snippet = row["snippet_text"] or ""
        snippet = (
            _sanitize_snippet(raw_snippet)
            if _START_MARK in raw_snippet
            else _fallback_highlight_snippet(row["teks"], terms)
        )

        candidates.append(
            SearchCandidate(
                chunk_id=int(row["id"]),
                document_id=int(row["document_id"]),
                source_id=int(row["source_id"]),
                path_relatif=row["path_relatif"],
                abs_path=abs_path,
                file_type=row["tipe"],
                tag_matkul=row["tag_matkul"],
                page_number=int(row["halaman"]),
                chapter_title=row["judul_bab"],
                text=row["teks"],
                snippet=snippet,
                bm25_score=bm25_conf,
                bm25_rank=rank,
                final_score=bm25_conf,
                metadata={
                    "raw_bm25": round(raw_bm25, 4),
                    "ocr_used": bool(row["ocr_used"]),
                    "ocr_low_quality": bool(row["ocr_low_quality"]),
                },
            )
        )
    return candidates


def _run_fts_query(
    store: IndexStore,
    fts_expr: str,
    top_k: int,
    filters: dict[str, Any] | None,
) -> list[sqlite3.Row]:
    filters = filters or {}
    where_clauses = ["chunks_fts MATCH ?", "d.status_indexing = 'ok'"]
    params: list[Any] = [fts_expr]

    if filters.get("source_id"):
        where_clauses.append("d.source_id = ?")
        params.append(int(filters["source_id"]))
    if filters.get("file_type"):
        where_clauses.append("d.tipe = ?")
        params.append(str(filters["file_type"]).lower())
    if filters.get("tag_matkul"):
        where_clauses.append("LOWER(d.tag_matkul) = LOWER(?)")
        params.append(str(filters["tag_matkul"]).strip())
    if filters.get("document_id"):
        where_clauses.append("d.id = ?")
        params.append(int(filters["document_id"]))

    sql = f"""
        SELECT c.id, c.document_id, c.halaman, c.judul_bab, c.teks,
               c.ocr_used, c.ocr_low_quality,
               d.source_id, d.path_relatif, d.tipe, d.tag_matkul,
               s.root_path, s.portable_path,
               bm25(chunks_fts, 1.0, 1.5) AS bm25_score,
               snippet(chunks_fts, 0, '{_START_MARK}', '{_END_MARK}', '...', 28) AS snippet_text
        FROM chunks_fts
        JOIN chunks c ON c.id = chunks_fts.rowid
        JOIN documents d ON d.id = c.document_id
        JOIN sources s ON s.id = d.source_id
        WHERE {' AND '.join(where_clauses)}
        ORDER BY bm25_score ASC
        LIMIT ?
    """
    params.append(int(top_k))

    conn = store.connect()
    try:
        return conn.execute(sql, params).fetchall()
    except sqlite3.OperationalError:
        return []
    finally:
        conn.close()
