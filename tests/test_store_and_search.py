"""Unit tests for SQLite store, FTS5 BM25, incremental indexing, RRF hybrid, and gate."""

from __future__ import annotations

from pathlib import Path

import numpy as np

from app.config import DEFAULT_CONFIG
from app.index.fts import search_bm25
from app.index.store import IndexStore
from app.retrieval.gate import check_relevance_gate
from app.retrieval.hybrid import reciprocal_rank_fusion, retrieve_candidates


class _DummyEmbedder:
    """Deterministic lightweight embedder for fast offline unit tests."""

    model_id = "dummy-test-embedder"
    is_loaded = True

    @staticmethod
    def _encode(text: str) -> np.ndarray:
        lower = text.lower()
        vec = np.zeros(4, dtype=np.float32)
        if any(k in lower for k in ("enkripsi", "kriptografi", "aes", "cipher", "kunci")):
            vec[0] += 1.0
        if any(k in lower for k in ("penjadwalan", "cpu", "round robin", "quantum")):
            vec[1] += 1.0
        if any(k in lower for k in ("tcp", "jaringan", "handshake", "paket")):
            vec[2] += 1.0
        if np.linalg.norm(vec) == 0:
            vec[3] = 1.0
        return vec / np.linalg.norm(vec)

    def embed_passages(self, texts: list[str], batch_size: int = 32) -> list[np.ndarray]:
        return [self._encode(t) for t in texts]

    def embed_query(self, query: str) -> np.ndarray:
        return self._encode(query)


def test_incremental_indexing_and_deletion(tmp_path: Path) -> None:
    materi = tmp_path / "materi"
    materi.mkdir()
    f1 = materi / "bab1.md"
    f1.write_text("# Bab 1 Kriptografi\n\nAES menggunakan enkripsi simetris.", encoding="utf-8")
    f2 = materi / "bab2.txt"
    f2.write_text("Penjadwalan CPU Round Robin memakai time quantum.", encoding="utf-8")

    store = IndexStore(materi / ".notelens", app_root=tmp_path)
    try:
        store.register_source(materi, tag_matkul="IF301")
        cfg = dict(DEFAULT_CONFIG)
        embedder = _DummyEmbedder()

        s1 = store.index_all(cfg, embedder=embedder, compute_embeddings=True)
        assert s1["total_files"] == 2
        assert s1["indexed_files"] == 2
        assert s1["skipped_unchanged"] == 0

        # Second run with no changes skips both files
        s2 = store.index_all(cfg, embedder=embedder, compute_embeddings=True)
        assert s2["indexed_files"] == 0
        assert s2["skipped_unchanged"] == 2

        # Modify f1 and delete f2
        f1.write_text("# Bab 1 Kriptografi\n\nAES dan RSA adalah contoh kriptografi modern <script>alert(1)</script>.", encoding="utf-8")
        f2.unlink()

        s3 = store.index_all(cfg, embedder=embedder, compute_embeddings=True)
        assert s3["indexed_files"] == 1
        assert s3["deleted_files"] == 1
        stats = store.get_index_stats()
        assert stats["indexed_documents"] == 1

        # Verify XSS escaping in FTS5 snippet highlights
        hits = search_bm25(store, '"kriptografi modern"', top_k=5)
        assert len(hits) == 1
        assert "<script>" not in hits[0].snippet
        assert "&lt;script&gt;" in hits[0].snippet
        assert "<mark>" in hits[0].snippet
    finally:
        store.close()


def test_single_file_does_not_scan_or_backfill_other_sources(tmp_path: Path, monkeypatch) -> None:
    from app.index.vectors import VectorIndexCache, search_vectors

    other = tmp_path / "materi"
    other.mkdir()
    old = other / "lama.md"
    old.write_text("Bab lama tentang penjadwalan CPU.")
    selected = tmp_path / "Bab 1.MD"
    selected.write_text("Protokol jaringan TCP menggunakan handshake.")
    (tmp_path / "abaikan.txt").write_text("Saudara dokumen.")
    store = IndexStore(tmp_path / "index", app_root=tmp_path)
    try:
        store.register_source(other)
        store.index_all(DEFAULT_CONFIG, compute_embeddings=False)
        old.unlink()
        src = store.register_source(selected)
        assert store.register_source(selected)["id"] == src["id"]
        embedder = _DummyEmbedder()

        def unexpected_scan(path):
            raise AssertionError(f"Unexpected folder scan: {path}")

        monkeypatch.setattr("app.index.store.discover_supported_files", unexpected_scan)
        summary = store.index_all(DEFAULT_CONFIG, embedder=embedder, source_id=src["id"])
        assert summary["total_files"] == summary["indexed_files"] == 1
        assert summary["deleted_files"] == summary["embeddings_synced"] == 0
        assert store.get_index_stats()["total_embeddings"] == 1
        assert {d["path_relatif"] for d in store.list_documents()} == {"Bab 1.MD", "lama.md"}
        assert search_bm25(store, "handshake")[0].abs_path == str(selected)
        assert search_vectors(store, embedder, VectorIndexCache(), "TCP")[0].abs_path == str(selected)
        selected.write_text("Perubahan isi file.")
        assert store.index_all(DEFAULT_CONFIG, source_id=src["id"])["indexed_files"] == 1
        assert not search_bm25(store, "handshake")
    finally:
        store.close()


def test_hybrid_search_and_relevance_gate(tmp_path: Path) -> None:
    from app.index.vectors import VectorIndexCache

    materi = tmp_path / "kuliah"
    materi.mkdir()
    (materi / "kripto.md").write_text(
        "# Kriptografi\n\nKriptografi menjaga kerahasiaan pesan memakai kunci rahasia dan algoritma cipher.",
        encoding="utf-8",
    )
    (materi / "os.md").write_text(
        "# Sistem Operasi\n\nPenjadwalan CPU Round Robin membagi waktu eksekusi secara adil.",
        encoding="utf-8",
    )

    store = IndexStore(tmp_path / ".notelens", app_root=tmp_path)
    try:
        store.register_source(materi, tag_matkul="CS101")
        embedder = _DummyEmbedder()
        cache = VectorIndexCache()
        cfg = dict(DEFAULT_CONFIG)
        store.index_all(cfg, embedder=embedder, compute_embeddings=True)

        # Paraphrase query ("cara kerja enkripsi") has no exact word "enkripsi" in kripto.md
        # Keyword alone misses it, while hybrid finds kripto.md via semantic vector!
        kw_res = retrieve_candidates(store, "cara kerja enkripsi", cfg, strategy="keyword")
        assert len(kw_res["candidates"]) == 0

        hy_res = retrieve_candidates(
            store,
            "cara kerja enkripsi",
            cfg,
            embedder=embedder,
            vector_cache=cache,
            strategy="hybrid",
        )
        assert len(hy_res["candidates"]) >= 1
        assert hy_res["candidates"][0].path_relatif == "kripto.md"

        # Relevance gate rejects unrelated out-of-domain query
        oos_res = retrieve_candidates(
            store,
            "resep nasi goreng spesial pedas",
            cfg,
            embedder=embedder,
            vector_cache=cache,
            strategy="hybrid",
        )
        gate = check_relevance_gate(oos_res["candidates"], min_score=0.35)
        assert gate.passed is False
    finally:
        store.close()


def test_rrf_ranking_consensus() -> None:
    from app.models import SearchCandidate

    c1 = SearchCandidate(1, 1, 1, "a.pdf", "a.pdf", "pdf", "", 1, "", "text", "snip", bm25_score=0.8, vector_score=0.7)
    c2 = SearchCandidate(2, 1, 1, "b.pdf", "b.pdf", "pdf", "", 2, "", "text", "snip", bm25_score=0.9, vector_score=0.0)
    c3 = SearchCandidate(3, 1, 1, "c.pdf", "c.pdf", "pdf", "", 3, "", "text", "snip", bm25_score=0.0, vector_score=0.8)

    fused = reciprocal_rank_fusion([c2, c1], [c3, c1], rrf_k=60)
    # c1 appears in both lists so its RRF consensus beats single-list c2 and c3
    assert fused[0].chunk_id == 1
