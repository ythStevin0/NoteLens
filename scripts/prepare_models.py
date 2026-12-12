"""Pre-download embedding (and optional reranker) weights into models/ for offline USB portability."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

os.environ.setdefault("HF_HUB_DISABLE_XET", "1")
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")

APP_ROOT = Path(__file__).resolve().parent.parent
if str(APP_ROOT) not in sys.path:
    sys.path.insert(0, str(APP_ROOT))

from app.config import load_config
from app.index.vectors import EmbeddingEngine
from app.retrieval.rerank import CrossEncoderReranker


def main() -> None:
    parser = argparse.ArgumentParser(description="Unduh model offline ke folder models/ NoteLens")
    parser.add_argument("--include-reranker", action="store_true", help="Unduh juga model cross-encoder reranker")
    args = parser.parse_args()

    cfg = load_config()
    emb_cfg = cfg.get("embedding", {})
    model_id = str(emb_cfg.get("model"))
    cache_dir = str(emb_cfg.get("cache_dir", "models/embeddings"))

    print(f"Mengunduh model embedding: {model_id} -> {cache_dir}")
    embedder = EmbeddingEngine(model_id=model_id, cache_dir=cache_dir, app_root=APP_ROOT)
    vec = embedder.embed_query("uji embedding offline NoteLens")
    print(f"Embedding siap! Dimensi vektor: {vec.shape[0]}")

    if args.include_reranker:
        rr_cfg = cfg.get("reranker", {})
        rr_id = str(rr_cfg.get("model", "BAAI/bge-reranker-v2-m3-int8"))
        rr_cache = str(rr_cfg.get("cache_dir", "models/reranker"))
        print(f"Mengunduh model reranker: {rr_id} -> {rr_cache}")
        reranker = CrossEncoderReranker(model_id=rr_id, cache_dir=rr_cache, app_root=APP_ROOT)
        reranker._ensure_loaded()
        print("Reranker siap!")


if __name__ == "__main__":
    main()
