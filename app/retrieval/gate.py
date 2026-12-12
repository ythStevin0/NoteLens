"""Relevance gate (FR-21) to prevent LLM hallucination when material coverage is insufficient."""

from __future__ import annotations

from dataclasses import dataclass

from app.models import SearchCandidate


@dataclass(slots=True)
class RelevanceDecision:
    """Outcome of checking retrieval scores against configured threshold."""

    passed: bool
    top_score: float
    threshold: float
    reason: str


def check_relevance_gate(
    candidates: list[SearchCandidate],
    min_score: float = 0.35,
) -> RelevanceDecision:
    """Reject queries whose top retrieved chunk falls below min_score."""
    if not candidates:
        return RelevanceDecision(
            passed=False,
            top_score=0.0,
            threshold=min_score,
            reason="Tidak ditemukan potongan materi yang relevan di folder terindeks.",
        )

    top_score = max(float(c.final_score) for c in candidates)
    if top_score < min_score:
        return RelevanceDecision(
            passed=False,
            top_score=round(top_score, 4),
            threshold=min_score,
            reason=(
                f"Materi tidak cukup relevan (skor tertinggi {top_score:.2f} "
                f"di bawah ambang batas {min_score:.2f})."
            ),
        )

    return RelevanceDecision(
        passed=True,
        top_score=round(top_score, 4),
        threshold=min_score,
        reason="Lolos gerbang relevansi.",
    )
