"""Hybrid retrieval combining SQLite FTS5 BM25 and vector search via Reciprocal Rank Fusion (RRF)."""

from __future__ import annotations

import re
import time
from typing import Any, Literal

from app.index.fts import search_bm25
from app.index.store import IndexStore
from app.index.vectors import EmbeddingEngine, VectorIndexCache, search_vectors
from app.models import SearchCandidate
from app.retrieval.rerank import CrossEncoderReranker

RetrievalStrategy = Literal["keyword", "vector", "hybrid", "hybrid_rerank"]


def normalize_query(query: str) -> str:
    """Clean extra whitespace and control chars while keeping quote/boolean operators intact."""
    cleaned = re.sub(r"[\r\n\t]+", " ", query or "")
    cleaned = re.sub(r"\s{2,}", " ", cleaned).strip()
    return cleaned


def reciprocal_rank_fusion(
    bm25_candidates: list[SearchCandidate],
    vector_candidates: list[SearchCandidate],
    rrf_k: int = 60,
) -> list[SearchCandidate]:
    """Fuse keyword and semantic rankings using Reciprocal Rank Fusion (k=60)."""
    merged: dict[int, SearchCandidate] = {}

    for rank, cand in enumerate(bm25_candidates, start=1):
        entry = merged.get(cand.chunk_id)
        if entry is None:
            entry = cand
            merged[cand.chunk_id] = entry
        entry.bm25_rank = rank
        entry.bm25_score = cand.bm25_score
        if cand.snippet:
            entry.snippet = cand.snippet
        entry.rrf_score += 1.0 / (rrf_k + rank)

    for rank, cand in enumerate(vector_candidates, start=1):
        entry = merged.get(cand.chunk_id)
        if entry is None:
            entry = cand
            merged[cand.chunk_id] = entry
        entry.vector_rank = rank
        entry.vector_score = cand.vector_score
        entry.rrf_score += 1.0 / (rrf_k + rank)

    max_theoretical_rrf = 2.0 / (rrf_k + 1)
    fused = list(merged.values())
    for item in fused:
        rrf_norm = min(1.0, item.rrf_score / max_theoretical_rrf) if max_theoretical_rrf > 0 else 0.0
        abs_signal = max(item.bm25_score, item.vector_score)
        # Weight rank consensus by actual lexical/semantic strength so weak single-list noise stays low
        item.final_score = round(rrf_norm * (0.35 + 0.65 * abs_signal), 4)

    fused.sort(key=lambda c: (c.final_score, c.rrf_score), reverse=True)
    return fused


def retrieve_candidates(
    store: IndexStore,
    query: str,
    config: dict[str, Any],
    embedder: EmbeddingEngine | None = None,
    vector_cache: VectorIndexCache | None = None,
    reranker: CrossEncoderReranker | None = None,
    strategy: RetrievalStrategy = "hybrid",
    filters: dict[str, Any] | None = None,
    top_k_override: int | None = None,
) -> dict[str, Any]:
    """Run retrieval pipeline (keyword, vector, hybrid, or hybrid_rerank) with timing telemetry."""
    start = time.perf_counter()
    normalized = normalize_query(query)
    if not normalized:
        return {
            "query": query,
            "normalized_query": normalized,
            "strategy": strategy,
            "effective_strategy": strategy,
            "candidates": [],
            "warnings": [],
            "latency_ms": 0.0,
        }

    ret_cfg = config.get("retrieval", {})
    bm25_k = int(ret_cfg.get("bm25_k", 30))
    vector_k = int(ret_cfg.get("vector_k", 30))
    rrf_k = int(ret_cfg.get("rrf_k", 60))
    final_k = int(top_k_override or ret_cfg.get("final_k", 6))

    warnings: list[str] = []
    bm25_results: list[SearchCandidate] = []
    vector_results: list[SearchCandidate] = []
    effective_strategy = strategy

    if strategy in ("keyword", "hybrid", "hybrid_rerank"):
        bm25_results = search_bm25(store, normalized, top_k=bm25_k, filters=filters)

    if strategy in ("vector", "hybrid", "hybrid_rerank"):
        if embedder is not None and vector_cache is not None:
            try:
                vector_results = search_vectors(
                    store,
                    embedder=embedder,
                    cache=vector_cache,
                    query=normalized,
                    top_k=vector_k,
                    filters=filters,
                )
            except Exception as exc:
                warnings.append(f"Pencarian semantik tidak tersedia ({exc}); menggunakan keyword BM25.")
                if strategy == "vector":
                    bm25_results = search_bm25(store, normalized, top_k=bm25_k, filters=filters)
                effective_strategy = "keyword"
        else:
            if strategy == "vector":
                warnings.append("Model embedding belum aktif; beralih ke pencarian keyword.")
                bm25_results = search_bm25(store, normalized, top_k=bm25_k, filters=filters)
            effective_strategy = "keyword"

    if effective_strategy == "keyword":
        combined = bm25_results
    elif effective_strategy == "vector":
        combined = vector_results
    else:
        combined = reciprocal_rank_fusion(bm25_results, vector_results, rrf_k=rrf_k)

    # Rerank top pool if requested and enabled
    reranker_cfg = config.get("reranker", {})
    if strategy == "hybrid_rerank" or (
        strategy == "hybrid" and bool(reranker_cfg.get("enabled", False)) and reranker is not None
    ):
        if reranker is not None and combined:
            try:
                rerank_pool = combined[: max(final_k * 3, 18)]
                combined = reranker.rerank(normalized, rerank_pool, top_n=final_k)
                effective_strategy = "hybrid_rerank"
            except Exception as exc:
                warnings.append(f"Reranker dilewati ({exc}).")
                combined = combined[:final_k]
        else:
            combined = combined[:final_k]
    else:
        combined = combined[:final_k]

    elapsed_ms = (time.perf_counter() - start) * 1000.0
    return {
        "query": query,
        "normalized_query": normalized,
        "strategy": strategy,
        "effective_strategy": effective_strategy,
        "candidates": combined,
        "warnings": warnings,
        "latency_ms": round(elapsed_ms, 2),
    }
