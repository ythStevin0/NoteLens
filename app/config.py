"""Configuration management with portable relative path support."""

from __future__ import annotations

import os
from copy import deepcopy
from pathlib import Path
from typing import Any

import yaml

APP_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG_PATH = APP_ROOT / "config.yaml"

SUPPORTED_EMBEDDING_MODELS: list[dict[str, Any]] = [
    {
        "id": "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
        "label": "Multilingual MiniLM-L12 (Ringan, 0.22 GB, ID/EN)",
        "size_gb": 0.22,
        "dim": 384,
    },
    {
        "id": "minishlab/potion-multilingual-128M",
        "label": "Potion Multilingual 128M (Cepat CPU, 0.51 GB, ID/EN)",
        "size_gb": 0.51,
        "dim": 256,
    },
    {
        "id": "sentence-transformers/paraphrase-multilingual-mpnet-base-v2",
        "label": "Multilingual MPNet Base (Akurasi Tinggi, 1.0 GB, ID/EN)",
        "size_gb": 1.0,
        "dim": 768,
    },
    {
        "id": "intfloat/multilingual-e5-large",
        "label": "Multilingual E5 Large (Maksimal, 2.24 GB, ID/EN)",
        "size_gb": 2.24,
        "dim": 1024,
    },
]

SUPPORTED_RERANKER_MODELS: list[dict[str, Any]] = [
    {
        "id": "BAAI/bge-reranker-v2-m3-int8",
        "label": "BGE Reranker v2-M3 INT8 (0.57 GB, Multilingual)",
        "size_gb": 0.57,
    },
    {
        "id": "jinaai/jina-reranker-v2-base-multilingual",
        "label": "Jina Reranker v2 Multilingual (1.11 GB)",
        "size_gb": 1.11,
    },
    {
        "id": "BAAI/bge-reranker-v2-m3",
        "label": "BGE Reranker v2-M3 FP32 (2.27 GB, Multilingual)",
        "size_gb": 2.27,
    },
    {
        "id": "Xenova/ms-marco-MiniLM-L-6-v2",
        "label": "MS-MARCO MiniLM-L6 (0.08 GB, Ringan EN)",
        "size_gb": 0.08,
    },
]

DEFAULT_CONFIG: dict[str, Any] = {
    "llm": {
        "base_url": "http://127.0.0.1:11434/v1",
        "api_key": "local-not-needed",
        "model": "qwen2.5:3b",
        "temperature": 0.1,
        "max_tokens": 1024,
        "timeout_seconds": 120,
        "query_rewriting": False,
        "verify_claims": True,
    },
    "embedding": {
        "provider": "fastembed",
        "model": "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
        "cache_dir": "models/embeddings",
        "batch_size": 32,
    },
    "reranker": {
        "enabled": False,
        "provider": "fastembed",
        "model": "BAAI/bge-reranker-v2-m3-int8",
        "cache_dir": "models/reranker",
        "top_n": 6,
    },
    "retrieval": {
        "bm25_k": 30,
        "vector_k": 30,
        "rrf_k": 60,
        "final_k": 6,
        "min_score": 0.35,
    },
    "chunking": {
        "min_tokens": 180,
        "target_tokens": 340,
        "max_tokens": 500,
        "overlap_ratio": 0.12,
    },
    "ocr": {
        "enabled": True,
        "languages": "ind+eng",
        "min_text_chars_per_page": 40,
        "dpi": 200,
        "tesseract_cmd": "",
    },
    "storage": {
        "index_dir": "data/.notelens",
        "colocate_with_first_folder": False,
        "models_dir": "models",
    },
    "mode": {
        "default": "search_only",
    },
    "ui": {
        "host": "127.0.0.1",
        "port": 8765,
        "language": "id",
    },
    "folders": [],
}


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    merged = deepcopy(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = _deep_merge(merged[key], value)
        else:
            merged[key] = value
    return merged


def resolve_app_path(path_value: str | Path, app_root: Path | None = None) -> Path:
    """Resolve a path relative to app_root if not already absolute."""
    root = app_root or APP_ROOT
    candidate = Path(path_value)
    if candidate.is_absolute():
        return candidate.resolve()
    return (root / candidate).resolve()


def to_portable_path(path_value: str | Path, app_root: Path | None = None) -> str:
    """Convert path to a portable relative path when on the same drive as app_root."""
    root = (app_root or APP_ROOT).resolve()
    target = Path(path_value).resolve()
    try:
        rel = os.path.relpath(target, root)
        # Keep relative if on same drive; os.path.relpath raises ValueError across Windows drives
        return rel.replace("\\", "/")
    except ValueError:
        return str(target)


def load_config(config_path: str | Path | None = None) -> dict[str, Any]:
    """Load config.yaml merged over defaults."""
    path = Path(config_path) if config_path else DEFAULT_CONFIG_PATH
    if not path.exists():
        return deepcopy(DEFAULT_CONFIG)
    with path.open("r", encoding="utf-8") as fh:
        loaded = yaml.safe_load(fh) or {}
    if not isinstance(loaded, dict):
        return deepcopy(DEFAULT_CONFIG)
    return _deep_merge(DEFAULT_CONFIG, loaded)


def save_config(config: dict[str, Any], config_path: str | Path | None = None) -> Path:
    """Persist configuration safely to YAML."""
    path = Path(config_path) if config_path else DEFAULT_CONFIG_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_suffix(".yaml.tmp")
    with tmp_path.open("w", encoding="utf-8") as fh:
        yaml.safe_dump(config, fh, allow_unicode=True, sort_keys=False)
    tmp_path.replace(path)
    return path
