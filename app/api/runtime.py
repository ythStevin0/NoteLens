"""Application runtime coordinator managing mode state, indexing jobs, and retrieval/LLM lifecycle."""

from __future__ import annotations

import threading
from pathlib import Path
from typing import Any

import psutil

from app.config import (
    APP_ROOT,
    DEFAULT_CONFIG_PATH,
    load_config,
    save_config,
)
from app.extractors.ocr import get_ocr_status
from app.generation.llm_client import LocalLLMClient
from app.index.store import IndexStore, resolve_index_dir
from app.index.vectors import EmbeddingEngine, VectorIndexCache
from app.models import ModeType
from app.retrieval.rerank import CrossEncoderReranker


class AppRuntime:
    """Holds shared store, retrieval engines, strict academic mode state, and indexing job status."""

    def __init__(
        self,
        config_path: str | Path | None = None,
        app_root: Path | None = None,
    ) -> None:
        self.app_root = (app_root or APP_ROOT).resolve()
        self.config_path = Path(config_path) if config_path else DEFAULT_CONFIG_PATH
        self.config: dict[str, Any] = load_config(self.config_path)

        # FR-40: Search-only is strict default on startup; AI components never loaded automatically
        self.mode: ModeType = "search_only"
        self.ai_confirmed_once: bool = False

        self._lock = threading.RLock()
        self.index_dir = resolve_index_dir(self.config, self.app_root)
        self.store = IndexStore(self.index_dir, app_root=self.app_root)
        self.vector_cache = VectorIndexCache()

        self._embedder: EmbeddingEngine | None = None
        self._reranker: CrossEncoderReranker | None = None
        self._llm_client: LocalLLMClient | None = None

        self._sync_config_sources_to_store()

        self.indexing_state: dict[str, Any] = {
            "status": "idle",
            "processed": 0,
            "total": 0,
            "percent": 0.0,
            "current_file": "",
            "eta_seconds": None,
            "pages_processed": 0,
            "summary": None,
            "error": None,
        }
        self._index_thread: threading.Thread | None = None

    def _sync_config_sources_to_store(self) -> None:
        """Restore sources without expanding a file into a replacement directory."""
        for entry in self.config.get("folders", []) or []:
            is_file = isinstance(entry, dict) and entry.get("kind") == "file"
            if isinstance(entry, dict):
                raw_path = entry.get("path", "")
                tag = entry.get("tag_matkul", "")
            else:
                raw_path = str(entry)
                tag = ""
            if not raw_path:
                continue
            candidate = Path(raw_path)
            if not candidate.is_absolute():
                candidate = (self.app_root / candidate).resolve()
            if (is_file and not candidate.is_file()) or (not is_file and not candidate.is_dir()):
                continue
            try:
                self.store.register_source(candidate, tag_matkul=tag)
            except Exception:
                pass

    def get_embedder(self, create_if_missing: bool = True) -> EmbeddingEngine | None:
        emb_cfg = self.config.get("embedding", {})
        model_id = str(
            emb_cfg.get("model", "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2")
        )
        cache_dir = str(emb_cfg.get("cache_dir", "models/embeddings"))
        with self._lock:
            if self._embedder is None and create_if_missing:
                self._embedder = EmbeddingEngine(
                    model_id=model_id,
                    cache_dir=cache_dir,
                    app_root=self.app_root,
                )
            elif self._embedder is not None and self._embedder.model_id != model_id:
                self._embedder.unload()
                self._embedder = EmbeddingEngine(
                    model_id=model_id,
                    cache_dir=cache_dir,
                    app_root=self.app_root,
                )
                self.vector_cache.invalidate()
            return self._embedder

    def get_reranker(self) -> CrossEncoderReranker | None:
        rr_cfg = self.config.get("reranker", {})
        if not bool(rr_cfg.get("enabled", False)):
            return None
        model_id = str(rr_cfg.get("model", "BAAI/bge-reranker-v2-m3-int8"))
        cache_dir = str(rr_cfg.get("cache_dir", "models/reranker"))
        with self._lock:
            if self._reranker is None or self._reranker.model_id != model_id:
                if self._reranker is not None:
                    self._reranker.unload()
                self._reranker = CrossEncoderReranker(
                    model_id=model_id,
                    cache_dir=cache_dir,
                    app_root=self.app_root,
                )
            return self._reranker

    def get_llm_client(self) -> LocalLLMClient:
        if self.mode != "ai_active":
            raise PermissionError("Mode Search-only aktif. Aktifkan Mode AI secara eksplisit terlebih dahulu.")
        llm_cfg = self.config.get("llm", {})
        with self._lock:
            self._llm_client = LocalLLMClient(
                base_url=str(llm_cfg.get("base_url", "http://127.0.0.1:11434/v1")),
                model=str(llm_cfg.get("model", "qwen2.5:3b")),
                api_key=str(llm_cfg.get("api_key", "local-not-needed")),
                timeout_seconds=float(llm_cfg.get("timeout_seconds", 120)),
            )
            return self._llm_client

    def activate_ai(self, confirmed: bool) -> dict[str, Any]:
        if not confirmed:
            raise ValueError("Konfirmasi izin penggunaan AI wajib disetujui.")
        with self._lock:
            self.mode = "ai_active"
            self.ai_confirmed_once = True
        return self.get_status()

    def deactivate_ai(self) -> dict[str, Any]:
        """Switch back to Search-only and unload generative LLM / reranker from memory."""
        with self._lock:
            self.mode = "search_only"
            self._llm_client = None
            if self._reranker is not None:
                self._reranker.unload()
                self._reranker = None
        return self.get_status()

    def unload_heavy_models(self) -> None:
        """Release embedding and reranker memory when requested."""
        with self._lock:
            if self._embedder is not None:
                self._embedder.unload()
            if self._reranker is not None:
                self._reranker.unload()
            self._llm_client = None

    def add_source(self, path: str, tag_matkul: str = "") -> dict[str, Any]:
        src = self.store.register_source(path, tag_matkul=tag_matkul)
        portable = src["portable_path"]
        folders = list(self.config.get("folders", []) or [])
        entry = {"path": portable, "tag_matkul": tag_matkul}
        if src["kind"] == "file":
            entry["kind"] = "file"
        for item in folders:
            if isinstance(item, dict) and item.get("path") == portable:
                item.update(entry)
                break
        else:
            folders.append(entry)
        self.config["folders"] = folders
        save_config(self.config, self.config_path)

        # If colocate_with_first_folder is enabled and this is the first folder, rebind index store
        new_index_dir = resolve_index_dir(self.config, self.app_root)
        if new_index_dir != self.index_dir:
            self._switch_index_dir(new_index_dir)
            src = self.store.register_source(path, tag_matkul=tag_matkul)
        return src

    def remove_source(self, source_id: int) -> bool:
        removed_src = next(iter(self.store.list_sources(detect=False, source_id=source_id)), None)
        ok = self.store.remove_source(source_id)
        if ok and removed_src:
            self.vector_cache.invalidate()
            folders = [
                f
                for f in (self.config.get("folders", []) or [])
                if not (
                    isinstance(f, dict)
                    and f.get("path") in (removed_src["portable_path"], removed_src["root_path"])
                )
            ]
            self.config["folders"] = folders
            save_config(self.config, self.config_path)
        return ok

    def _switch_index_dir(self, new_dir: Path) -> None:
        with self._lock:
            self.store.close()
            self.index_dir = new_dir
            self.store = IndexStore(self.index_dir, app_root=self.app_root)
            self.vector_cache.invalidate()
            self._sync_config_sources_to_store()

    def update_config(self, patch: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            for section, values in patch.items():
                if isinstance(values, dict) and isinstance(self.config.get(section), dict):
                    self.config[section].update(values)
                else:
                    self.config[section] = values
            save_config(self.config, self.config_path)

            # Reset reranker if disabled or model changed
            if not bool(self.config.get("reranker", {}).get("enabled", False)):
                if self._reranker is not None:
                    self._reranker.unload()
                    self._reranker = None

            new_index_dir = resolve_index_dir(self.config, self.app_root)
            if new_index_dir != self.index_dir:
                self._switch_index_dir(new_index_dir)
        return self.config

    def start_indexing_job(
        self,
        force_reindex: bool = False,
        compute_embeddings: bool = True,
        source_id: int | None = None,
    ) -> dict[str, Any]:
        with self._lock:
            if self.indexing_state.get("status") == "running":
                raise RuntimeError("Pengindeksan masih berjalan. Tunggu sampai selesai lalu coba lagi.")
            self.indexing_state = {
                "status": "running",
                "source_id": source_id,
                "processed": 0,
                "total": 0,
                "percent": 0.0,
                "current_file": "",
                "eta_seconds": None,
                "pages_processed": 0,
                "summary": None,
                "error": None,
            }

        def _worker() -> None:
            try:
                embedder = self.get_embedder() if compute_embeddings else None

                def _on_progress(progress: dict[str, Any]) -> None:
                    with self._lock:
                        self.indexing_state.update(progress)

                summary = self.store.index_all(
                    config=self.config,
                    embedder=embedder,
                    force_reindex=force_reindex,
                    compute_embeddings=compute_embeddings,
                    progress_cb=_on_progress,
                    source_id=source_id,
                )
                self.vector_cache.invalidate()
                with self._lock:
                    self.indexing_state["status"] = "completed"
                    self.indexing_state["percent"] = 100.0
                    self.indexing_state["summary"] = summary
            except Exception as exc:
                with self._lock:
                    self.indexing_state["status"] = "error"
                    self.indexing_state["error"] = str(exc)

        thread = threading.Thread(target=_worker, daemon=True, name="notelens-indexer")
        self._index_thread = thread
        thread.start()
        return dict(self.indexing_state)

    def get_status(self) -> dict[str, Any]:
        proc = psutil.Process()
        rss_mb = round(proc.memory_info().rss / (1024 * 1024), 1)
        ocr_cfg = self.config.get("ocr", {})
        return {
            "mode": self.mode,
            "ai_confirmed_once": self.ai_confirmed_once,
            "language": self.config.get("ui", {}).get("language", "id"),
            "ram_rss_mb": rss_mb,
            "components": {
                "llm_loaded": self._llm_client is not None and self.mode == "ai_active",
                "embedding_loaded": self._embedder.is_loaded if self._embedder else False,
                "reranker_loaded": self._reranker.is_loaded if self._reranker else False,
            },
            "ocr": get_ocr_status(str(ocr_cfg.get("tesseract_cmd", ""))),
            "index": self.store.get_index_stats(),
        }

    def close(self) -> None:
        self.unload_heavy_models()
        self.store.close()
