"""Unit tests for evaluation metrics, CLI argument parsing, and flashdisk path portability."""

from __future__ import annotations

from pathlib import Path

from app.config import DEFAULT_CONFIG
from app.index.store import IndexStore
from eval.run_eval import evaluate_retrieval_strategy, format_markdown_table
from notelens import build_parser
from tests.test_store_and_search import _DummyEmbedder
from app.index.vectors import VectorIndexCache


def test_eval_metrics_and_markdown_table(tmp_path: Path) -> None:
    materi = tmp_path / "materi"
    materi.mkdir()
    (materi / "kripto.md").write_text(
        "# Kriptografi\n\nAlgoritma AES adalah cipher simetris dengan blok 128 bit.",
        encoding="utf-8",
    )

    store = IndexStore(tmp_path / ".notelens", app_root=tmp_path)
    try:
        store.register_source(materi)
        embedder = _DummyEmbedder()
        cache = VectorIndexCache()
        cfg = dict(DEFAULT_CONFIG)
        store.index_all(cfg, embedder=embedder, compute_embeddings=True)

        cases = [
            {
                "pertanyaan": "cara kerja enkripsi blok simetris",
                "file_benar": "kripto.md",
                "halaman_benar": 1,
                "kategori": "in_scope",
            },
            {
                "pertanyaan": "resep masakan rendang padang",
                "file_benar": "",
                "halaman_benar": 0,
                "kategori": "out_of_scope",
            },
        ]
        kw_row = evaluate_retrieval_strategy(store, cases, cfg, "keyword", embedder, cache, None)
        hy_row = evaluate_retrieval_strategy(store, cases, cfg, "hybrid", embedder, cache, None)
        assert hy_row["hit_at_5"] == 1.0
        assert hy_row["mrr"] == 1.0
        assert hy_row["rejection_accuracy"] == 1.0
        assert hy_row["hit_at_5"] >= kw_row["hit_at_5"]

        table = format_markdown_table([kw_row, hy_row])
        assert "| `hybrid` |" in table
        assert "100.0%" in table
    finally:
        store.close()


def test_cli_parser_commands() -> None:
    parser = build_parser()
    serve_args = parser.parse_args(["serve", "--port", "8765"])
    assert serve_args.command == "serve"
    assert serve_args.port == 8765

    idx_args = parser.parse_args(["index", "data/materi", "--no-embeddings"])
    assert idx_args.command == "index"
    assert idx_args.no_embeddings is True

    search_args = parser.parse_args(["search", "algoritma dijkstra", "--strategy", "hybrid"])
    assert search_args.command == "search"
    assert search_args.strategy == "hybrid"
