"""SQLite atomic storage for documents, chunks, FTS5, embeddings, bookmarks, settings, and eval cases."""

from __future__ import annotations

import json
import logging
import shutil
import sqlite3
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from app.chunking.chunker import chunk_pages
from app.config import APP_ROOT, resolve_app_path, to_portable_path
from app.extractors import extract_document
from app.extractors.base import classify_file_type, compute_file_sha256, discover_supported_files, normalize_rel_path
from app.index.vectors import EmbeddingEngine, serialize_vector

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS sources (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    root_path TEXT NOT NULL,
    portable_path TEXT NOT NULL UNIQUE,
    kind TEXT NOT NULL DEFAULT 'folder',
    tag_matkul TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS documents (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_id INTEGER NOT NULL REFERENCES sources(id) ON DELETE CASCADE,
    path_relatif TEXT NOT NULL,
    tipe TEXT NOT NULL,
    hash TEXT NOT NULL,
    mtime REAL NOT NULL,
    jumlah_halaman INTEGER NOT NULL DEFAULT 0,
    status_indexing TEXT NOT NULL DEFAULT 'pending',
    error_message TEXT NOT NULL DEFAULT '',
    ocr_low_quality_pages TEXT NOT NULL DEFAULT '[]',
    tag_matkul TEXT NOT NULL DEFAULT '',
    updated_at TEXT NOT NULL,
    UNIQUE(source_id, path_relatif)
);

CREATE TABLE IF NOT EXISTS chunks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    document_id INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    halaman INTEGER NOT NULL,
    judul_bab TEXT NOT NULL DEFAULT '',
    teks TEXT NOT NULL,
    jumlah_token INTEGER NOT NULL DEFAULT 0,
    urutan INTEGER NOT NULL DEFAULT 0,
    ocr_used INTEGER NOT NULL DEFAULT 0,
    ocr_low_quality INTEGER NOT NULL DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_chunks_document_id ON chunks(document_id);
CREATE INDEX IF NOT EXISTS idx_chunks_doc_page ON chunks(document_id, halaman);

CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts USING fts5(
    teks,
    judul_bab,
    content='chunks',
    content_rowid='id',
    tokenize='unicode61 remove_diacritics 2'
);

CREATE TRIGGER IF NOT EXISTS chunks_ai AFTER INSERT ON chunks BEGIN
    INSERT INTO chunks_fts(rowid, teks, judul_bab)
    VALUES (new.id, new.teks, new.judul_bab);
END;

CREATE TRIGGER IF NOT EXISTS chunks_ad AFTER DELETE ON chunks BEGIN
    INSERT INTO chunks_fts(chunks_fts, rowid, teks, judul_bab)
    VALUES ('delete', old.id, old.teks, old.judul_bab);
END;

CREATE TRIGGER IF NOT EXISTS chunks_au AFTER UPDATE ON chunks BEGIN
    INSERT INTO chunks_fts(chunks_fts, rowid, teks, judul_bab)
    VALUES ('delete', old.id, old.teks, old.judul_bab);
    INSERT INTO chunks_fts(rowid, teks, judul_bab)
    VALUES (new.id, new.teks, new.judul_bab);
END;

CREATE TABLE IF NOT EXISTS embeddings (
    chunk_id INTEGER PRIMARY KEY REFERENCES chunks(id) ON DELETE CASCADE,
    vektor BLOB NOT NULL,
    model_id TEXT NOT NULL,
    dim INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS bookmarks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    chunk_id INTEGER NOT NULL REFERENCES chunks(id) ON DELETE CASCADE,
    catatan TEXT NOT NULL DEFAULT '',
    waktu TEXT NOT NULL,
    UNIQUE(chunk_id)
);

CREATE TABLE IF NOT EXISTS search_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    query TEXT NOT NULL,
    mode TEXT NOT NULL,
    filters_json TEXT NOT NULL DEFAULT '{}',
    result_count INTEGER NOT NULL DEFAULT 0,
    waktu TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS eval_cases (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    pertanyaan TEXT NOT NULL,
    file_benar TEXT NOT NULL DEFAULT '',
    halaman_benar INTEGER NOT NULL DEFAULT 0,
    jawaban_acuan TEXT NOT NULL DEFAULT '',
    kategori TEXT NOT NULL DEFAULT 'in_scope',
    bahasa TEXT NOT NULL DEFAULT 'id'
);
"""


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def resolve_index_dir(config: dict[str, Any], app_root: Path | None = None) -> Path:
    """Resolve the .notelens index directory, supporting colocation alongside primary material folder."""
    root = app_root or APP_ROOT
    storage = config.get("storage", {})
    colocate = bool(storage.get("colocate_with_first_folder", False))
    folders = [
        entry for entry in config.get("folders", []) or []
        if not isinstance(entry, dict) or entry.get("kind") != "file"
    ]
    if colocate and folders:
        first = folders[0]
        raw_path = first.get("path") if isinstance(first, dict) else str(first)
        if raw_path:
            candidate = resolve_app_path(raw_path, root)
            if candidate.exists() and candidate.is_dir():
                return (candidate / ".notelens").resolve()
    return resolve_app_path(storage.get("index_dir", "data/.notelens"), root)


def resolve_source_path(root_path: str, portable_path: str, app_root: Path | None = None) -> Path:
    """Resolve a registered source path across portable drive-letter changes."""
    root = app_root or APP_ROOT
    if portable_path:
        candidate = resolve_app_path(portable_path, root)
        if candidate.exists():
            return candidate
    fallback = Path(root_path)
    if fallback.exists():
        return fallback.resolve()
    return resolve_app_path(portable_path or root_path, root)


class IndexStore:
    """Thread-safe SQLite store with flashdisk-safe journaling and corruption recovery."""

    def __init__(self, index_dir: Path, app_root: Path | None = None) -> None:
        self.index_dir = Path(index_dir).resolve()
        self.app_root = (app_root or APP_ROOT).resolve()
        self.index_dir.mkdir(parents=True, exist_ok=True)
        self.db_path = self.index_dir / "index.db"
        self.log_path = self.index_dir / "indexing.log"
        self._lock = threading.RLock()
        self._logger = self._setup_logger()
        self.recovered_from_corruption = False
        self.recovery_backup_path: str | None = None
        self._ensure_initialized()

    def _setup_logger(self) -> logging.Logger:
        logger = logging.getLogger(f"notelens.store.{self.index_dir}")
        logger.setLevel(logging.INFO)
        if not logger.handlers:
            handler = logging.FileHandler(self.log_path, encoding="utf-8")
            handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
            logger.addHandler(handler)
            logger.propagate = False
        return logger

    def connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=30.0, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        # TRUNCATE + FULL synchronous avoids orphaned -wal/-shm files on removable USB drives
        conn.execute("PRAGMA journal_mode = TRUNCATE;")
        conn.execute("PRAGMA synchronous = FULL;")
        return conn

    def _ensure_initialized(self) -> None:
        with self._lock:
            if self.db_path.exists():
                try:
                    conn = self.connect()
                    try:
                        check = conn.execute("PRAGMA quick_check;").fetchone()
                        if not check or str(check[0]).lower() != "ok":
                            raise sqlite3.DatabaseError(f"Integrity check failed: {check}")
                    finally:
                        conn.close()
                except sqlite3.DatabaseError as exc:
                    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
                    backup = self.index_dir / f"index.db.corrupt.{stamp}"
                    try:
                        shutil.move(str(self.db_path), str(backup))
                        self.recovery_backup_path = str(backup)
                    except Exception:
                        self.db_path.unlink(missing_ok=True)
                    self.recovered_from_corruption = True
                    self._logger.error("Corrupt index detected (%s); recreated clean database.", exc)

            conn = self.connect()
            try:
                with conn:
                    conn.executescript(SCHEMA_SQL)
                    if "kind" not in {col["name"] for col in conn.execute("PRAGMA table_info(sources)")}:
                        conn.execute("ALTER TABLE sources ADD COLUMN kind TEXT NOT NULL DEFAULT 'folder'")
            finally:
                conn.close()

    def close(self) -> None:
        for handler in list(self._logger.handlers):
            handler.close()
            self._logger.removeHandler(handler)

    # ---- Material sources ----

    def register_source(self, source_path: str | Path, tag_matkul: str = "") -> dict[str, Any]:
        if not str(source_path).strip():
            raise ValueError("Pilih file atau folder materi.")
        resolved = Path(source_path).resolve()
        if resolved.is_file():
            if not classify_file_type(resolved):
                raise ValueError(f"Format file tidak didukung: {resolved.name}")
            kind = "file"
        elif resolved.is_dir():
            kind = "folder"
        else:
            raise ValueError(f"File atau folder tidak ditemukan: {source_path}")

        portable = to_portable_path(resolved, self.app_root)
        name = resolved.name or str(resolved)
        now = _utc_now()

        with self._lock:
            conn = self.connect()
            try:
                with conn:
                    existing = conn.execute(
                        "SELECT * FROM sources WHERE portable_path = ? OR root_path = ?",
                        (portable, str(resolved)),
                    ).fetchone()
                    if existing:
                        if existing["kind"] != kind:
                            raise ValueError("Jenis sumber berubah. Hapus sumber lama dari indeks terlebih dahulu.")
                        conn.execute(
                            "UPDATE sources SET name = ?, root_path = ?, portable_path = ?, tag_matkul = ? WHERE id = ?",
                            (name, str(resolved), portable, tag_matkul, existing["id"]),
                        )
                        source_id = existing["id"]
                    else:
                        cur = conn.execute(
                            "INSERT INTO sources (name, root_path, portable_path, kind, tag_matkul, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                            (name, str(resolved), portable, kind, tag_matkul, now),
                        )
                        source_id = int(cur.lastrowid)
                row = conn.execute("SELECT * FROM sources WHERE id = ?", (source_id,)).fetchone()
                return dict(row)
            finally:
                conn.close()

    def remove_source(self, source_id: int) -> bool:
        with self._lock:
            conn = self.connect()
            try:
                with conn:
                    cur = conn.execute("DELETE FROM sources WHERE id = ?", (source_id,))
                    return cur.rowcount > 0
            finally:
                conn.close()

    def list_sources(self, *, detect: bool = True, source_id: int | None = None) -> list[dict[str, Any]]:
        conn = self.connect()
        try:
            rows = conn.execute(
                """
                SELECT s.*,
                       COUNT(d.id) AS file_count,
                       SUM(CASE WHEN d.status_indexing = 'ok' THEN 1 ELSE 0 END) AS ok_count,
                       SUM(CASE WHEN d.status_indexing = 'error' THEN 1 ELSE 0 END) AS error_count,
                       COALESCE(SUM(d.jumlah_halaman), 0) AS total_pages
                FROM sources s
                LEFT JOIN documents d ON d.source_id = s.id
                WHERE (:source_id IS NULL OR s.id = :source_id)
                GROUP BY s.id
                ORDER BY s.id ASC
                """,
                {"source_id": source_id},
            ).fetchall()
            result: list[dict[str, Any]] = []
            for row in rows:
                item = dict(row)
                resolved = resolve_source_path(item["root_path"], item["portable_path"], self.app_root)
                item["resolved_path"] = str(resolved)
                if item["kind"] == "file":
                    item["detected_count"] = int(resolved.is_file())
                elif detect:
                    item["detected_count"] = len(discover_supported_files(resolved))
                result.append(item)
            return result
        finally:
            conn.close()

    def document_path(self, row: sqlite3.Row) -> str:
        root = resolve_source_path(row["root_path"], row["portable_path"], self.app_root)
        if row["kind"] == "file":
            return str(root)
        return str((root / row["path_relatif"]).resolve())

    # ---- Status & Logs ----

    def get_index_stats(self) -> dict[str, Any]:
        conn = self.connect()
        try:
            doc_stats = conn.execute(
                """
                SELECT COUNT(*) AS total_docs,
                       SUM(CASE WHEN status_indexing = 'ok' THEN 1 ELSE 0 END) AS ok_docs,
                       SUM(CASE WHEN status_indexing = 'error' THEN 1 ELSE 0 END) AS error_docs,
                       COALESCE(SUM(jumlah_halaman), 0) AS total_pages
                FROM documents
                """
            ).fetchone()
            chunk_count = conn.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]
            emb_row = conn.execute(
                "SELECT COUNT(*) AS cnt, MAX(model_id) AS model_id FROM embeddings"
            ).fetchone()
            bookmark_count = conn.execute("SELECT COUNT(*) FROM bookmarks").fetchone()[0]
            return {
                "index_dir": str(self.index_dir),
                "db_size_bytes": self.db_path.stat().st_size if self.db_path.exists() else 0,
                "recovered_from_corruption": self.recovered_from_corruption,
                "recovery_backup_path": self.recovery_backup_path,
                "total_documents": int(doc_stats["total_docs"] or 0),
                "indexed_documents": int(doc_stats["ok_docs"] or 0),
                "failed_documents": int(doc_stats["error_docs"] or 0),
                "total_pages": int(doc_stats["total_pages"] or 0),
                "total_chunks": int(chunk_count or 0),
                "total_embeddings": int(emb_row["cnt"] or 0),
                "embedding_model": emb_row["model_id"] or "",
                "total_bookmarks": int(bookmark_count or 0),
            }
        finally:
            conn.close()

    def list_documents(self, status: str | None = None) -> list[dict[str, Any]]:
        conn = self.connect()
        try:
            sql = """
                SELECT d.*, s.name AS source_name, s.root_path, s.portable_path, s.kind,
                       (SELECT COUNT(*) FROM chunks c WHERE c.document_id = d.id) AS chunk_count
                FROM documents d
                JOIN sources s ON s.id = d.source_id
            """
            params: list[Any] = []
            if status:
                sql += " WHERE d.status_indexing = ?"
                params.append(status)
            sql += " ORDER BY d.updated_at DESC, d.id DESC"
            rows = conn.execute(sql, params).fetchall()
            out: list[dict[str, Any]] = []
            for row in rows:
                item = dict(row)
                item["abs_path"] = self.document_path(row)
                item["ocr_low_quality_pages"] = json.loads(item["ocr_low_quality_pages"] or "[]")
                out.append(item)
            return out
        finally:
            conn.close()

    def get_failed_documents(self) -> list[dict[str, Any]]:
        return self.list_documents(status="error")

    def get_document_pages(self, document_id: int) -> dict[str, Any] | None:
        conn = self.connect()
        try:
            doc = conn.execute(
                """
                SELECT d.*, s.name AS source_name, s.root_path, s.portable_path, s.kind
                FROM documents d
                JOIN sources s ON s.id = d.source_id
                WHERE d.id = ?
                """,
                (document_id,),
            ).fetchone()
            if not doc:
                return None
            chunks = conn.execute(
                """
                SELECT id, halaman, judul_bab, teks, jumlah_token, urutan, ocr_used, ocr_low_quality
                FROM chunks
                WHERE document_id = ?
                ORDER BY halaman ASC, urutan ASC
                """,
                (document_id,),
            ).fetchall()
            item = dict(doc)
            item["abs_path"] = self.document_path(doc)
            item["chunks"] = [dict(c) for c in chunks]
            return item
        finally:
            conn.close()

    def get_chunk_by_id(self, chunk_id: int) -> dict[str, Any] | None:
        conn = self.connect()
        try:
            row = conn.execute(
                """
                SELECT c.*, d.path_relatif, d.tipe, d.tag_matkul, d.source_id,
                       s.root_path, s.portable_path, s.kind, s.name AS source_name
                FROM chunks c
                JOIN documents d ON d.id = c.document_id
                JOIN sources s ON s.id = d.source_id
                WHERE c.id = ?
                """,
                (chunk_id,),
            ).fetchone()
            if not row:
                return None
            item = dict(row)
            item["abs_path"] = self.document_path(row)
            return item
        finally:
            conn.close()

    # ---- Bookmarks & Search History (FR-17) ----

    def add_bookmark(self, chunk_id: int, catatan: str = "") -> dict[str, Any]:
        now = _utc_now()
        with self._lock:
            conn = self.connect()
            try:
                with conn:
                    conn.execute(
                        """
                        INSERT INTO bookmarks (chunk_id, catatan, waktu)
                        VALUES (?, ?, ?)
                        ON CONFLICT(chunk_id) DO UPDATE SET catatan = excluded.catatan, waktu = excluded.waktu
                        """,
                        (chunk_id, catatan, now),
                    )
                row = conn.execute("SELECT * FROM bookmarks WHERE chunk_id = ?", (chunk_id,)).fetchone()
                return dict(row)
            finally:
                conn.close()

    def remove_bookmark(self, bookmark_id: int) -> bool:
        with self._lock:
            conn = self.connect()
            try:
                with conn:
                    cur = conn.execute("DELETE FROM bookmarks WHERE id = ?", (bookmark_id,))
                    return cur.rowcount > 0
            finally:
                conn.close()

    def list_bookmarks(self) -> list[dict[str, Any]]:
        conn = self.connect()
        try:
            rows = conn.execute(
                """
                SELECT b.id, b.chunk_id, b.catatan, b.waktu,
                       c.document_id, c.halaman, c.judul_bab, c.teks,
                       d.path_relatif, d.tipe, d.tag_matkul,
                       s.root_path, s.portable_path, s.kind
                FROM bookmarks b
                JOIN chunks c ON c.id = b.chunk_id
                JOIN documents d ON d.id = c.document_id
                JOIN sources s ON s.id = d.source_id
                ORDER BY b.waktu DESC
                """
            ).fetchall()
            out: list[dict[str, Any]] = []
            for row in rows:
                item = dict(row)
                item["abs_path"] = self.document_path(row)
                out.append(item)
            return out
        finally:
            conn.close()

    def record_search_history(
        self,
        query: str,
        mode: str,
        filters: dict[str, Any] | None,
        result_count: int,
    ) -> None:
        if not query.strip():
            return
        with self._lock:
            conn = self.connect()
            try:
                with conn:
                    conn.execute(
                        """
                        INSERT INTO search_history (query, mode, filters_json, result_count, waktu)
                        VALUES (?, ?, ?, ?, ?)
                        """,
                        (query.strip(), mode, json.dumps(filters or {}), result_count, _utc_now()),
                    )
                    # Keep latest 100 entries
                    conn.execute(
                        """
                        DELETE FROM search_history
                        WHERE id NOT IN (
                            SELECT id FROM search_history ORDER BY id DESC LIMIT 100
                        )
                        """
                    )
            finally:
                conn.close()

    def list_search_history(self, limit: int = 20) -> list[dict[str, Any]]:
        conn = self.connect()
        try:
            rows = conn.execute(
                "SELECT * FROM search_history ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
            out: list[dict[str, Any]] = []
            for row in rows:
                item = dict(row)
                item["filters"] = json.loads(item.pop("filters_json") or "{}")
                out.append(item)
            return out
        finally:
            conn.close()

    def clear_search_history(self) -> None:
        with self._lock:
            conn = self.connect()
            try:
                with conn:
                    conn.execute("DELETE FROM search_history")
            finally:
                conn.close()

    # ---- Settings & Eval cases ----

    def set_setting(self, key: str, value: Any) -> None:
        with self._lock:
            conn = self.connect()
            try:
                with conn:
                    conn.execute(
                        """
                        INSERT INTO settings (key, value) VALUES (?, ?)
                        ON CONFLICT(key) DO UPDATE SET value = excluded.value
                        """,
                        (key, json.dumps(value)),
                    )
            finally:
                conn.close()

    def get_setting(self, key: str, default: Any = None) -> Any:
        conn = self.connect()
        try:
            row = conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
            if not row:
                return default
            return json.loads(row["value"])
        finally:
            conn.close()

    def list_eval_cases(self) -> list[dict[str, Any]]:
        conn = self.connect()
        try:
            rows = conn.execute("SELECT * FROM eval_cases ORDER BY id ASC").fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()

    # ---- Incremental Indexing Pipeline (FR-01..FR-08) ----

    def index_all(
        self,
        config: dict[str, Any],
        embedder: EmbeddingEngine | None = None,
        force_reindex: bool = False,
        compute_embeddings: bool = True,
        progress_cb: Callable[[dict[str, Any]], None] | None = None,
        source_id: int | None = None,
    ) -> dict[str, Any]:
        """Limit both discovery and deletion to the requested source when specified."""
        sources = self.list_sources(detect=False, source_id=source_id)
        if source_id is not None and not sources:
            raise ValueError("Sumber materi tidak ditemukan.")
        start_ts = time.perf_counter()

        discovered_entries: list[tuple[dict[str, Any], Path, str]] = []
        for src in sources:
            src_root = Path(src["resolved_path"])
            if src["kind"] == "file":
                if src_root.is_file():
                    discovered_entries.append((src, src_root, src_root.name))
                elif source_id is not None:
                    raise ValueError(f"File tidak ditemukan: {src_root}")
                continue
            if not src_root.is_dir():
                self._logger.warning("Source folder missing: %s", src_root)
                continue
            for file_path in discover_supported_files(src_root):
                rel = normalize_rel_path(file_path, src_root)
                discovered_entries.append((src, file_path, rel))

        total_files = len(discovered_entries)
        processed = 0
        indexed_new_or_changed = 0
        skipped_unchanged = 0
        deleted_count = 0
        failed_files: list[dict[str, str]] = []
        warnings_list: list[dict[str, Any]] = []
        total_pages_processed = 0

        if progress_cb:
            progress_cb(
                {
                    "status": "running",
                    "processed": 0,
                    "total": total_files,
                    "percent": 0.0,
                    "current_file": "",
                    "eta_seconds": None,
                    "pages_processed": 0,
                }
            )

        # Step 1: Clean up deleted files per source
        active_rels_by_source: dict[int, set[str]] = {s["id"]: set() for s in sources}
        for src, _, rel in discovered_entries:
            active_rels_by_source[src["id"]].add(rel)

        with self._lock:
            conn = self.connect()
            try:
                with conn:
                    for src_id, active_rels in active_rels_by_source.items():
                        existing_rows = conn.execute(
                            "SELECT id, path_relatif FROM documents WHERE source_id = ?",
                            (src_id,),
                        ).fetchall()
                        for row in existing_rows:
                            if row["path_relatif"] not in active_rels:
                                conn.execute("DELETE FROM documents WHERE id = ?", (row["id"],))
                                deleted_count += 1
            finally:
                conn.close()

        chunk_cfg = config.get("chunking", {})
        min_tokens = int(chunk_cfg.get("min_tokens", 180))
        target_tokens = int(chunk_cfg.get("target_tokens", 340))
        max_tokens = int(chunk_cfg.get("max_tokens", 500))
        overlap_ratio = float(chunk_cfg.get("overlap_ratio", 0.12))

        target_model_id = str(config.get("embedding", {}).get("model", ""))
        batch_size = int(config.get("embedding", {}).get("batch_size", 32))

        for src, file_path, rel_path in discovered_entries:
            file_start = time.perf_counter()
            src_id = int(src["id"])
            tag_matkul = str(src.get("tag_matkul", ""))

            try:
                stat = file_path.stat()
                mtime = float(stat.st_mtime)
                file_hash = compute_file_sha256(file_path)

                conn = self.connect()
                try:
                    existing_doc = conn.execute(
                        "SELECT id, hash, mtime, tag_matkul, status_indexing, jumlah_halaman FROM documents WHERE source_id = ? AND path_relatif = ?",
                        (src_id, rel_path),
                    ).fetchone()
                finally:
                    conn.close()

                if (
                    not force_reindex
                    and existing_doc is not None
                    and existing_doc["status_indexing"] == "ok"
                    and existing_doc["hash"] == file_hash
                ):
                    # Update mtime/tag if changed without content change
                    if abs(float(existing_doc["mtime"]) - mtime) > 1e-3 or existing_doc["tag_matkul"] != tag_matkul:
                        with self._lock:
                            conn = self.connect()
                            try:
                                with conn:
                                    conn.execute(
                                        "UPDATE documents SET mtime = ?, tag_matkul = ? WHERE id = ?",
                                        (mtime, tag_matkul, existing_doc["id"]),
                                    )
                            finally:
                                conn.close()
                    skipped_unchanged += 1
                    processed += 1
                    self._emit_progress(progress_cb, processed, total_files, rel_path, start_ts, total_pages_processed)
                    continue

                extraction = extract_document(file_path, config=config)
                if extraction.error:
                    self._upsert_failed_document(
                        source_id=src_id,
                        rel_path=rel_path,
                        file_type=extraction.file_type,
                        file_hash=file_hash,
                        mtime=mtime,
                        page_count=extraction.page_count,
                        tag_matkul=tag_matkul,
                        error_message=extraction.error,
                    )
                    failed_files.append({"file": rel_path, "error": extraction.error})
                    self._logger.warning("Extraction failed for %s: %s", rel_path, extraction.error)
                    processed += 1
                    self._emit_progress(progress_cb, processed, total_files, rel_path, start_ts, total_pages_processed)
                    continue

                chunks = chunk_pages(
                    extraction.pages,
                    min_tokens=min_tokens,
                    target_tokens=target_tokens,
                    max_tokens=max_tokens,
                    overlap_ratio=overlap_ratio,
                )

                low_quality_pages = [
                    p.page_number for p in extraction.pages if p.ocr_low_quality
                ]
                ocr_by_page = {
                    p.page_number: (p.ocr_used, p.ocr_low_quality) for p in extraction.pages
                }

                # Compute embeddings before taking SQLite write lock to minimize lock duration
                vectors_bytes: list[bytes] | None = None
                if compute_embeddings and embedder is not None and chunks:
                    try:
                        vecs = embedder.embed_passages(
                            [c.text for c in chunks],
                            batch_size=batch_size,
                        )
                        vectors_bytes = [serialize_vector(vec) for vec in vecs]
                    except Exception as emb_exc:
                        warnings_list.append(
                            {"file": rel_path, "warnings": [f"Embedding dilewati: {emb_exc}"]}
                        )
                        self._logger.warning("Embedding skipped for %s: %s", rel_path, emb_exc)

                with self._lock:
                    conn = self.connect()
                    try:
                        with conn:
                            conn.execute(
                                """
                                INSERT INTO documents (
                                    source_id, path_relatif, tipe, hash, mtime, jumlah_halaman,
                                    status_indexing, error_message, ocr_low_quality_pages, tag_matkul, updated_at
                                ) VALUES (?, ?, ?, ?, ?, ?, 'ok', '', ?, ?, ?)
                                ON CONFLICT(source_id, path_relatif) DO UPDATE SET
                                    tipe = excluded.tipe,
                                    hash = excluded.hash,
                                    mtime = excluded.mtime,
                                    jumlah_halaman = excluded.jumlah_halaman,
                                    status_indexing = 'ok',
                                    error_message = '',
                                    ocr_low_quality_pages = excluded.ocr_low_quality_pages,
                                    tag_matkul = excluded.tag_matkul,
                                    updated_at = excluded.updated_at
                                """,
                                (
                                    src_id,
                                    rel_path,
                                    extraction.file_type,
                                    file_hash,
                                    mtime,
                                    extraction.page_count,
                                    json.dumps(low_quality_pages),
                                    tag_matkul,
                                    _utc_now(),
                                ),
                            )
                            doc_row = conn.execute(
                                "SELECT id FROM documents WHERE source_id = ? AND path_relatif = ?",
                                (src_id, rel_path),
                            ).fetchone()
                            doc_id = int(doc_row["id"])
                            conn.execute("DELETE FROM chunks WHERE document_id = ?", (doc_id,))

                            for idx_chunk, chunk in enumerate(chunks):
                                ocr_used, ocr_low = ocr_by_page.get(chunk.page_number, (False, False))
                                cur = conn.execute(
                                    """
                                    INSERT INTO chunks (
                                        document_id, halaman, judul_bab, teks, jumlah_token, urutan, ocr_used, ocr_low_quality
                                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                                    """,
                                    (
                                        doc_id,
                                        chunk.page_number,
                                        chunk.chapter_title,
                                        chunk.text,
                                        chunk.token_count,
                                        chunk.order_index,
                                        1 if ocr_used else 0,
                                        1 if ocr_low else 0,
                                    ),
                                )
                                chunk_id = int(cur.lastrowid)
                                if vectors_bytes is not None:
                                    blob = vectors_bytes[idx_chunk]
                                    dim = len(blob) // 4
                                    conn.execute(
                                        """
                                        INSERT INTO embeddings (chunk_id, vektor, model_id, dim)
                                        VALUES (?, ?, ?, ?)
                                        """,
                                        (chunk_id, blob, embedder.model_id if embedder else target_model_id, dim),
                                    )
                    finally:
                        conn.close()

                indexed_new_or_changed += 1
                total_pages_processed += extraction.page_count
                if extraction.warnings:
                    warnings_list.append({"file": rel_path, "warnings": extraction.warnings})
                self._logger.info(
                    "Indexed %s (%d pages, %d chunks) in %.2fs",
                    rel_path,
                    extraction.page_count,
                    len(chunks),
                    time.perf_counter() - file_start,
                )
            except Exception as exc:
                err_msg = str(exc)
                self._upsert_failed_document(
                    source_id=src_id,
                    rel_path=rel_path,
                    file_type=file_path.suffix.lstrip(".").lower() or "unknown",
                    file_hash="",
                    mtime=0.0,
                    page_count=0,
                    tag_matkul=tag_matkul,
                    error_message=err_msg,
                )
                failed_files.append({"file": rel_path, "error": err_msg})
                self._logger.exception("Unexpected error indexing %s", rel_path)

            processed += 1
            self._emit_progress(progress_cb, processed, total_files, rel_path, start_ts, total_pages_processed)

        # Step 2: Backfill or refresh embeddings if model changed or chunks are missing vectors
        backfilled = 0
        if compute_embeddings and embedder is not None:
            backfilled = self.sync_missing_or_stale_embeddings(
                embedder, batch_size=batch_size, source_id=source_id
            )

        elapsed = time.perf_counter() - start_ts
        pages_per_min = (total_pages_processed / elapsed * 60.0) if elapsed > 0 and total_pages_processed else 0.0
        summary = {
            "status": "completed",
            "total_files": total_files,
            "indexed_files": indexed_new_or_changed,
            "skipped_unchanged": skipped_unchanged,
            "deleted_files": deleted_count,
            "failed_files": failed_files,
            "warnings": warnings_list,
            "pages_processed": total_pages_processed,
            "embeddings_synced": backfilled,
            "elapsed_seconds": round(elapsed, 3),
            "pages_per_minute": round(pages_per_min, 1),
        }
        if progress_cb:
            progress_cb(
                {
                    "status": "completed",
                    "processed": total_files,
                    "total": total_files,
                    "percent": 100.0,
                    "current_file": "",
                    "eta_seconds": 0.0,
                    "pages_processed": total_pages_processed,
                    "summary": summary,
                }
            )
        return summary

    def sync_missing_or_stale_embeddings(
        self,
        embedder: EmbeddingEngine,
        batch_size: int = 32,
        source_id: int | None = None,
    ) -> int:
        """Compute embeddings for any chunks missing vectors or generated with another model."""
        conn = self.connect()
        try:
            rows = conn.execute(
                """
                SELECT c.id, c.teks
                FROM chunks c
                JOIN documents d ON d.id = c.document_id
                LEFT JOIN embeddings e ON e.chunk_id = c.id
                WHERE (e.chunk_id IS NULL OR e.model_id != :model_id)
                  AND (:source_id IS NULL OR d.source_id = :source_id)
                ORDER BY c.id ASC
                """,
                {"model_id": embedder.model_id, "source_id": source_id},
            ).fetchall()
        finally:
            conn.close()

        if not rows:
            return 0

        updated = 0
        for start in range(0, len(rows), batch_size):
            batch = rows[start : start + batch_size]
            texts = [r["teks"] for r in batch]
            vecs = embedder.embed_passages(texts, batch_size=batch_size)
            with self._lock:
                conn = self.connect()
                try:
                    with conn:
                        for row, vec in zip(batch, vecs):
                            blob = serialize_vector(vec)
                            conn.execute(
                                """
                                INSERT INTO embeddings (chunk_id, vektor, model_id, dim)
                                VALUES (?, ?, ?, ?)
                                ON CONFLICT(chunk_id) DO UPDATE SET
                                    vektor = excluded.vektor,
                                    model_id = excluded.model_id,
                                    dim = excluded.dim
                                """,
                                (row["id"], blob, embedder.model_id, int(vec.shape[0])),
                            )
                finally:
                    conn.close()
            updated += len(batch)
        return updated

    def _upsert_failed_document(
        self,
        source_id: int,
        rel_path: str,
        file_type: str,
        file_hash: str,
        mtime: float,
        page_count: int,
        tag_matkul: str,
        error_message: str,
    ) -> None:
        with self._lock:
            conn = self.connect()
            try:
                with conn:
                    conn.execute(
                        """
                        INSERT INTO documents (
                            source_id, path_relatif, tipe, hash, mtime, jumlah_halaman,
                            status_indexing, error_message, ocr_low_quality_pages, tag_matkul, updated_at
                        ) VALUES (?, ?, ?, ?, ?, ?, 'error', ?, '[]', ?, ?)
                        ON CONFLICT(source_id, path_relatif) DO UPDATE SET
                            tipe = excluded.tipe,
                            hash = excluded.hash,
                            mtime = excluded.mtime,
                            jumlah_halaman = excluded.jumlah_halaman,
                            status_indexing = 'error',
                            error_message = excluded.error_message,
                            tag_matkul = excluded.tag_matkul,
                            updated_at = excluded.updated_at
                        """,
                        (
                            source_id,
                            rel_path,
                            file_type,
                            file_hash,
                            mtime,
                            page_count,
                            error_message,
                            tag_matkul,
                            _utc_now(),
                        ),
                    )
            finally:
                conn.close()

    @staticmethod
    def _emit_progress(
        progress_cb: Callable[[dict[str, Any]], None] | None,
        processed: int,
        total: int,
        current_file: str,
        start_ts: float,
        pages_processed: int,
    ) -> None:
        if not progress_cb:
            return
        elapsed = time.perf_counter() - start_ts
        eta = ((elapsed / processed) * (total - processed)) if processed > 0 and total > processed else 0.0
        pct = (processed / total * 100.0) if total > 0 else 100.0
        progress_cb(
            {
                "status": "running",
                "processed": processed,
                "total": total,
                "percent": round(pct, 1),
                "current_file": current_file,
                "eta_seconds": round(eta, 1),
                "pages_processed": pages_processed,
            }
        )
