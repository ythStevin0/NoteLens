"""Shared dataclasses and Pydantic schemas for NoteLens."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal


@dataclass(slots=True)
class ExtractedPage:
    """Represents one extracted page, slide, or logical section of a document."""

    page_number: int
    text: str
    chapter_title: str = ""
    ocr_used: bool = False
    ocr_low_quality: bool = False
    ocr_confidence: float | None = None
    source_image_path: str | None = None


@dataclass(slots=True)
class ExtractionResult:
    """Result of extracting text and metadata from a single document file."""

    file_type: str
    page_count: int
    pages: list[ExtractedPage] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    error: str | None = None


@dataclass(slots=True)
class TextChunk:
    """A structure-aware chunk ready for indexing."""

    page_number: int
    chapter_title: str
    text: str
    token_count: int
    order_index: int


@dataclass(slots=True)
class SearchCandidate:
    """A retrieved chunk candidate with scoring provenance."""

    chunk_id: int
    document_id: int
    source_id: int
    path_relatif: str
    abs_path: str
    file_type: str
    tag_matkul: str
    page_number: int
    chapter_title: str
    text: str
    snippet: str
    bm25_score: float = 0.0
    bm25_rank: int | None = None
    vector_score: float = 0.0
    vector_rank: int | None = None
    rrf_score: float = 0.0
    rerank_score: float | None = None
    final_score: float = 0.0
    metadata: dict[str, Any] = field(default_factory=dict)


ModeType = Literal["search_only", "ai_active"]
LanguageType = Literal["id", "en"]
StudyLevelType = Literal["ringkas", "sederhana", "mendalam"]
