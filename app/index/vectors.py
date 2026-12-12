"""Multilingual embedding engine (fastembed ONNX) and in-memory vectorized cosine store."""

from __future__ import annotations

import os
import threading
from pathlib import Path
from typing import TYPE_CHECKING, Any

import numpy as np

from app.config import APP_ROOT, resolve_app_path
from app.models import SearchCandidate

if TYPE_CHECKING:
    from app.index.store import IndexStore


def serialize_vector(vec: np.ndarray) -> bytes:
    """Serialize a normalized float32 numpy vector into raw bytes."""
    arr = np.asarray(vec, dtype=np.float32)
    norm = float(np.linalg.norm(arr))
    if norm > 0:
        arr = arr / norm
    return arr.tobytes()


def deserialize_vector(blob: bytes) -> np.ndarray:
    """Deserialize raw float32 bytes back into a 1D numpy vector."""
    return np.frombuffer(blob, dtype=np.float32)


class EmbeddingEngine:
    """Lazy-loading multilingual ONNX embedding wrapper with unload support for memory control."""

    def __init__(
        self,
        model_id: str,
        cache_dir: str | Path = "models/embeddings",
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

    @property
    def needs_e5_prefix(self) -> bool:
        return "e5" in self.model_id.lower()

    def _ensure_loaded(self, local_files_only: bool = False) -> Any:
        with self._lock:
            if self._model is not None:
                return self._model
            from fastembed import TextEmbedding

            # Respect offline runtime when HF cache already exists locally
            os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
            os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
            os.environ.setdefault("HF_HUB_DISABLE_XET", "1")
            base_kwargs: dict[str, Any] = {
                "model_name": self.model_id,
                "cache_dir": str(self.cache_dir),
            }
            if local_files_only:
                self._model = TextEmbedding(**base_kwargs, local_files_only=True)
                return self._model
            try:
                # Prefer cached local weights first so offline runtime makes zero outbound calls
                self._model = TextEmbedding(**base_kwargs, local_files_only=True)
            except Exception:
                self._model = TextEmbedding(**base_kwargs)
            return self._model

    def preload(self, local_files_only: bool = False) -> None:
        self._ensure_loaded(local_files_only=local_files_only)

    def unload(self) -> None:
        with self._lock:
            self._model = None

    def embed_passages(self, texts: list[str], batch_size: int = 32) -> list[np.ndarray]:
        if not texts:
            return []
        model = self._ensure_loaded()
        prepared = [f"passage: {t}" for t in texts] if self.needs_e5_prefix else texts
        vectors: list[np.ndarray] = []
        for vec in model.embed(prepared, batch_size=batch_size):
            arr = np.asarray(vec, dtype=np.float32)
            norm = float(np.linalg.norm(arr))
            if norm > 0:
                arr = arr / norm
            vectors.append(arr)
        return vectors

    def embed_query(self, query: str) -> np.ndarray:
        model = self._ensure_loaded()
        prepared = f"query: {query}" if self.needs_e5_prefix else query
        vec = next(iter(model.embed([prepared])))
        arr = np.asarray(vec, dtype=np.float32)
        norm = float(np.linalg.norm(arr))
        if norm > 0:
            arr = arr / norm
        return arr


class VectorIndexCache:
    """In-memory normalized vector matrix synced from SQLite embeddings table."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._chunk_ids: np.ndarray | None = None
        self._matrix: np.ndarray | None = None
        self._signature: tuple[str, int, str] | None = None

    def invalidate(self) -> None:
        with self._lock:
            self._chunk_ids = None
            self._matrix = None
            self._signature = None

    def _refresh_if_needed(self, store: IndexStore, model_id: str) -> tuple[np.ndarray, np.ndarray]:
        conn = store.connect()
        try:
            row = conn.execute(
                "SELECT COUNT(*) AS cnt, COALESCE(MAX(chunk_id), 0) AS max_id FROM embeddings WHERE model_id = ?",
                (model_id,),
            ).fetchone()
            sig = (str(store.db_path), int(row["cnt"] or 0), f"{model_id}:{row['max_id']}")
            with self._lock:
                if self._signature == sig and self._matrix is not None and self._chunk_ids is not None:
                    return self._chunk_ids, self._matrix

            rows = conn.execute(
                """
                SELECT e.chunk_id, e.vektor, e.dim
                FROM embeddings e
                JOIN chunks c ON c.id = e.chunk_id
                JOIN documents d ON d.id = c.document_id
                WHERE e.model_id = ? AND d.status_indexing = 'ok'
                ORDER BY e.chunk_id ASC
                """,
                (model_id,),
            ).fetchall()
        finally:
            conn.close()

        if not rows:
            empty_ids = np.empty((0,), dtype=np.int64)
            empty_mat = np.empty((0, 0), dtype=np.float32)
            with self._lock:
                self._chunk_ids = empty_ids
                self._matrix = empty_mat
                self._signature = sig
            return empty_ids, empty_mat

        dim = int(rows[0]["dim"])
        chunk_ids = np.array([int(r["chunk_id"]) for r in rows], dtype=np.int64)
        matrix = np.vstack([deserialize_vector(r["vektor"]) for r in rows]).astype(np.float32)
        if matrix.ndim == 1:
            matrix = matrix.reshape(1, dim)

        with self._lock:
            self._chunk_ids = chunk_ids
            self._matrix = matrix
            self._signature = sig
        return chunk_ids, matrix


def search_vectors(
    store: IndexStore,
    embedder: EmbeddingEngine,
    cache: VectorIndexCache,
    query: str,
    top_k: int = 30,
    filters: dict[str, Any] | None = None,
) -> list[SearchCandidate]:
    """Perform semantic cosine similarity search over stored chunk embeddings."""
    from app.index.fts import _fallback_highlight_snippet
    from app.index.store import resolve_source_path

    if not query.strip():
        return []

    chunk_ids, matrix = cache._refresh_if_needed(store, embedder.model_id)
    if matrix.size == 0:
        return []

    query_vec = embedder.embed_query(query)
    if query_vec.shape[0] != matrix.shape[1]:
        return []

    scores = matrix @ query_vec

    filters = filters or {}
    allowed_ids: set[int] | None = None
    if any(filters.get(k) for k in ("source_id", "file_type", "tag_matkul", "document_id")):
        where_clauses = ["d.status_indexing = 'ok'"]
        params: list[Any] = []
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

        conn = store.connect()
        try:
            frows = conn.execute(
                f"""
                SELECT c.id
                FROM chunks c
                JOIN documents d ON d.id = c.document_id
                WHERE {' AND '.join(where_clauses)}
                """,
                params,
            ).fetchall()
            allowed_ids = {int(r["id"]) for r in frows}
        finally:
            conn.close()
        if not allowed_ids:
            return []

    if allowed_ids is not None:
        mask = np.isin(chunk_ids, list(allowed_ids))
        valid_indices = np.flatnonzero(mask)
        if valid_indices.size == 0:
            return []
        sub_scores = scores[valid_indices]
        k = min(top_k, valid_indices.size)
        top_sub = np.argpartition(sub_scores, -k)[-k:]
        top_sub = top_sub[np.argsort(sub_scores[top_sub])[::-1]]
        top_indices = valid_indices[top_sub]
    else:
        k = min(top_k, scores.shape[0])
        top_indices = np.argpartition(scores, -k)[-k:]
        top_indices = top_indices[np.argsort(scores[top_indices])[::-1]]

    ordered_ids = [int(chunk_ids[i]) for i in top_indices]
    score_map = {int(chunk_ids[i]): float(scores[i]) for i in top_indices}

    placeholders = ",".join("?" for _ in ordered_ids)
    conn = store.connect()
    try:
        rows = conn.execute(
            f"""
            SELECT c.id, c.document_id, c.halaman, c.judul_bab, c.teks,
                   c.ocr_used, c.ocr_low_quality,
                   d.source_id, d.path_relatif, d.tipe, d.tag_matkul,
                   s.root_path, s.portable_path
            FROM chunks c
            JOIN documents d ON d.id = c.document_id
            JOIN sources s ON s.id = d.source_id
            WHERE c.id IN ({placeholders})
            """,
            ordered_ids,
        ).fetchall()
    finally:
        conn.close()

    row_by_id = {int(r["id"]): r for r in rows}
    terms = [w.lower() for w in query.split() if len(w) >= 2]
    candidates: list[SearchCandidate] = []
    for rank, cid in enumerate(ordered_ids, start=1):
        row = row_by_id.get(cid)
        if not row:
            continue
        sim = max(0.0, min(1.0, score_map[cid]))
        root = resolve_source_path(row["root_path"], row["portable_path"], store.app_root)
        abs_path = str((root / row["path_relatif"]).resolve())
        candidates.append(
            SearchCandidate(
                chunk_id=cid,
                document_id=int(row["document_id"]),
                source_id=int(row["source_id"]),
                path_relatif=row["path_relatif"],
                abs_path=abs_path,
                file_type=row["tipe"],
                tag_matkul=row["tag_matkul"],
                page_number=int(row["halaman"]),
                chapter_title=row["judul_bab"],
                text=row["teks"],
                snippet=_fallback_highlight_snippet(row["teks"], terms),
                vector_score=sim,
                vector_rank=rank,
                final_score=sim,
                metadata={
                    "ocr_used": bool(row["ocr_used"]),
                    "ocr_low_quality": bool(row["ocr_low_quality"]),
                },
            )
        )
    return candidates
