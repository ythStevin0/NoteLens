"""Cross-encoder reranker (Rilis 2) using fastembed TextCrossEncoder."""

from __future__ import annotations

import math
import os
import threading
from pathlib import Path
from typing import Any

from app.config import APP_ROOT, resolve_app_path
from app.models import SearchCandidate


def _sigmoid(x: float) -> float:
    if x >= 0:
        z = math.exp(-min(x, 60.0))
        return 1.0 / (1.0 + z)
    z = math.exp(max(x, -60.0))
    return z / (1.0 + z)


class CrossEncoderReranker:
    """Lazy-loading cross-encoder reranker with unload capability."""

    def __init__(
        self,
        model_id: str = "BAAI/bge-reranker-v2-m3-int8",
        cache_dir: str | Path = "models/reranker",
        app_root: Path | None = None,
    ) -> None:
        self.model_id = model_id
        self.app_root = app_root or APP_ROOT
        self.cache_dir = resolve_app_path(cache_dir, self.app_root)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self._model: Any = None
        self._lock = threading.RLock()

    @property
    def is_loaded(self) -> bool:
        return self._model is not None

    def _ensure_loaded(self) -> Any:
        with self._lock:
            if self._model is not None:
                return self._model
            from fastembed.rerank.cross_encoder import TextCrossEncoder

            os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
            os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
            os.environ.setdefault("HF_HUB_DISABLE_XET", "1")
            base_kwargs: dict[str, Any] = {
                "model_name": self.model_id,
                "cache_dir": str(self.cache_dir),
            }
            try:
                self._model = TextCrossEncoder(**base_kwargs, local_files_only=True)
            except Exception:
                self._model = TextCrossEncoder(**base_kwargs)
            return self._model

    def unload(self) -> None:
        with self._lock:
            self._model = None

    def rerank(
        self,
        query: str,
        candidates: list[SearchCandidate],
        top_n: int = 6,
    ) -> list[SearchCandidate]:
        """Rerank candidates using cross-encoder logits and update final_score."""
        if not candidates or not query.strip():
            return candidates[:top_n]

        model = self._ensure_loaded()
        docs = [c.text for c in candidates]
        raw_scores = list(model.rerank(query, docs))

        reranked: list[SearchCandidate] = []
        for cand, raw in zip(candidates, raw_scores):
            raw_float = float(raw)
            prob = raw_float if 0.0 <= raw_float <= 1.0 else _sigmoid(raw_float)
            cand.rerank_score = prob
            # Blend cross-encoder confidence with prior hybrid score
            cand.final_score = round(0.80 * prob + 0.20 * cand.final_score, 4)
            reranked.append(cand)

        reranked.sort(key=lambda c: c.final_score, reverse=True)
        return reranked[:top_n]
