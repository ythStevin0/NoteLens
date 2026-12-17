"""NoteLens CLI and local server entrypoint."""

from __future__ import annotations

import argparse
import threading
import time
import webbrowser
from pathlib import Path

import uvicorn

from app.config import APP_ROOT, load_config
from app.index.store import IndexStore, resolve_index_dir
from app.index.vectors import EmbeddingEngine, VectorIndexCache
from app.retrieval.hybrid import retrieve_candidates


def cmd_serve(args: argparse.Namespace) -> None:
    cfg = load_config(args.config)
    ui_cfg = cfg.get("ui", {})
    host = args.host or str(ui_cfg.get("host", "127.0.0.1"))
    if host not in ("127.0.0.1", "localhost", "::1"):
        raise SystemExit("Keamanan NoteLens: server lokal hanya boleh mengikat ke 127.0.0.1 / localhost.")
    port = int(args.port or ui_cfg.get("port", 8765))

    if args.open_browser:
        url = f"http://{host}:{port}"
        threading.Timer(1.2, lambda: webbrowser.open(url)).start()

    uvicorn.run("app.api.main:app", host=host, port=port, reload=False, log_level="info")


def cmd_index(args: argparse.Namespace) -> None:
    cfg = load_config(args.config)
    index_dir = resolve_index_dir(cfg, APP_ROOT)
    store = IndexStore(index_dir, app_root=APP_ROOT)
    try:
        sources = [store.register_source(Path(path), tag_matkul=args.tag or "") for path in args.folders]

        embedder = None
        if not args.no_embeddings:
            emb_cfg = cfg.get("embedding", {})
            embedder = EmbeddingEngine(
                model_id=str(emb_cfg.get("model")),
                cache_dir=str(emb_cfg.get("cache_dir", "models/embeddings")),
                app_root=APP_ROOT,
            )

        if any(src["kind"] == "file" for src in sources):
            source_ids = list(dict.fromkeys(src["id"] for src in sources))
        else:
            source_ids = [None]
        for source_id in source_ids:
            summary = store.index_all(
                config=cfg,
                embedder=embedder,
                force_reindex=args.force,
                compute_embeddings=not args.no_embeddings,
                source_id=source_id,
            )
            _print_index_summary(summary)
    finally:
        store.close()


def _print_index_summary(summary: dict) -> None:
    print("Indexing selesai:")
    print(
        f"  Total file: {summary['total_files']} | "
        f"Baru/diubah: {summary['indexed_files']} | "
        f"Dilewati: {summary['skipped_unchanged']} | "
        f"Dihapus: {summary['deleted_files']} | "
        f"Gagal: {len(summary['failed_files'])} | "
        f"Kecepatan: {summary['pages_per_minute']} hal/menit"
    )
    if summary["failed_files"]:
        print("File gagal:")
        for item in summary["failed_files"]:
            print(f"  - {item['file']}: {item['error']}")


def cmd_search(args: argparse.Namespace) -> None:
    cfg = load_config(args.config)
    index_dir = resolve_index_dir(cfg, APP_ROOT)
    store = IndexStore(index_dir, app_root=APP_ROOT)
    try:
        embedder = None
        cache = None
        if args.strategy in ("vector", "hybrid", "hybrid_rerank"):
            emb_cfg = cfg.get("embedding", {})
            embedder = EmbeddingEngine(
                model_id=str(emb_cfg.get("model")),
                cache_dir=str(emb_cfg.get("cache_dir", "models/embeddings")),
                app_root=APP_ROOT,
            )
            cache = VectorIndexCache()

        t0 = time.perf_counter()
        res = retrieve_candidates(
            store=store,
            query=args.query,
            config=cfg,
            embedder=embedder,
            vector_cache=cache,
            strategy=args.strategy,
            top_k_override=args.top_k,
        )
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        print(f"Strategi: {res['effective_strategy']} | Latensi: {elapsed_ms:.1f} ms")
        for idx, cand in enumerate(res["candidates"], start=1):
            print(
                f"[{idx}] {cand.path_relatif} (hal. {cand.page_number}, skor={cand.final_score:.3f})"
            )
            if cand.chapter_title:
                print(f"    Bab: {cand.chapter_title}")
            preview = " ".join(cand.text.split())[:200]
            print(f"    {preview}")
    finally:
        store.close()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="NoteLens — Search & Asisten Belajar Offline")
    parser.add_argument("--config", default=None, help="Path ke config.yaml")
    sub = parser.add_subparsers(dest="command", required=True)

    p_serve = sub.add_parser("serve", help="Jalankan server web lokal NoteLens")
    p_serve.add_argument("--host", default="127.0.0.1")
    p_serve.add_argument("--port", type=int, default=None)
    p_serve.add_argument("--open-browser", action="store_true")
    p_serve.set_defaults(func=cmd_serve)

    p_index = sub.add_parser("index", help="Indeks file atau folder materi kuliah lewat CLI")
    p_index.add_argument("folders", nargs="+", metavar="path", help="File atau folder materi")
    p_index.add_argument("--tag", default="", help="Tag mata kuliah")
    p_index.add_argument("--force", action="store_true", help="Indeks ulang semua file")
    p_index.add_argument("--no-embeddings", action="store_true", help="Hanya indeks keyword FTS5")
    p_index.set_defaults(func=cmd_index)

    p_search = sub.add_parser("search", help="Cari materi lewat CLI")
    p_search.add_argument("query", help="Kata kunci atau pertanyaan")
    p_search.add_argument(
        "--strategy",
        choices=["hybrid", "keyword", "vector", "hybrid_rerank"],
        default="hybrid",
    )
    p_search.add_argument("--top-k", type=int, default=5)
    p_search.set_defaults(func=cmd_search)
    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
