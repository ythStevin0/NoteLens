"""FastAPI server for NoteLens (bound strictly to 127.0.0.1)."""

from __future__ import annotations

import json
import mimetypes
import os
import subprocess
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import pymupdf as fitz
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, HTMLResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app.api.runtime import AppRuntime
from app.config import SUPPORTED_EMBEDDING_MODELS, SUPPORTED_RERANKER_MODELS
from app.extractors.base import SUPPORTED_DOC_EXTENSIONS
from app.generation.llm_client import LocalLLMError
from app.generation.prompts import (
    build_qa_messages,
    extract_citation_indices,
    rewrite_query_for_retrieval,
)
from app.generation.verify import verify_answer_claims
from app.retrieval.gate import check_relevance_gate
from app.retrieval.hybrid import RetrievalStrategy, retrieve_candidates
from app.study.flashcards import flashcards_to_anki_csv, generate_flashcards
from app.study.quiz import collect_study_chunks, generate_quiz
from app.study.summary import generate_summary

UI_DIR = Path(__file__).resolve().parent.parent / "ui"


class SourceRequest(BaseModel):
    path: str
    tag_matkul: str = ""


class IndexRequest(BaseModel):
    source_id: int | None = Field(default=None, gt=0)
    force_reindex: bool = False
    compute_embeddings: bool = True


class ModeActivateRequest(BaseModel):
    confirmed: bool = False


class SearchRequest(BaseModel):
    query: str
    strategy: RetrievalStrategy = "hybrid"
    top_k: int | None = None
    filters: dict[str, Any] = Field(default_factory=dict)
    record_history: bool = True


class BookmarkRequest(BaseModel):
    chunk_id: int
    catatan: str = ""


class QARequest(BaseModel):
    question: str
    strategy: RetrievalStrategy = "hybrid"
    filters: dict[str, Any] = Field(default_factory=dict)
    detail_level: str = "standar"
    query_rewriting: bool | None = None
    verify_claims: bool | None = None


class QuizRequest(BaseModel):
    document_id: int | None = None
    chapter_title: str | None = None
    num_mcq: int = 3
    num_essay: int = 2


class FlashcardsRequest(BaseModel):
    document_id: int | None = None
    chapter_title: str | None = None
    count: int = 8


class AnkiExportRequest(BaseModel):
    cards: list[dict[str, Any]]


class SummaryRequest(BaseModel):
    document_id: int | None = None
    chapter_title: str | None = None
    level: str = "ringkas"


def _ensure_path_within_sources(runtime: AppRuntime, file_path: Path) -> Path:
    """Single-file sources authorize only that exact file."""
    resolved = file_path.resolve()
    for src in runtime.store.list_sources(detect=False):
        root = Path(src["resolved_path"]).resolve()
        if src["kind"] == "file":
            if resolved == root and root.is_file():
                return resolved
        elif resolved.is_relative_to(root):
            return resolved
    raise HTTPException(status_code=403, detail="Akses file di luar sumber materi ditolak.")


def create_app(
    config_path: str | Path | None = None,
    app_root: Path | None = None,
) -> FastAPI:
    runtime = AppRuntime(config_path=config_path, app_root=app_root)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        yield
        runtime.close()

    app = FastAPI(title="NoteLens Local API", version="1.0.0", lifespan=lifespan)
    app.state.runtime = runtime

    if UI_DIR.exists():
        app.mount("/static", StaticFiles(directory=str(UI_DIR)), name="static")

    @app.get("/", response_class=HTMLResponse)
    def serve_ui() -> HTMLResponse:
        index_file = UI_DIR / "index.html"
        if not index_file.exists():
            return HTMLResponse("<h1>NoteLens UI tidak ditemukan.</h1>", status_code=404)
        return HTMLResponse(index_file.read_text(encoding="utf-8"))

    # ---- Status & Mode Control ----

    @app.get("/api/status")
    def get_status() -> dict[str, Any]:
        return runtime.get_status()

    @app.post("/api/mode/activate")
    def activate_mode(payload: ModeActivateRequest) -> dict[str, Any]:
        if not payload.confirmed:
            raise HTTPException(
                status_code=400,
                detail="Pengguna wajib mengonfirmasi aturan izin akademik sebelum mengaktifkan AI.",
            )
        return runtime.activate_ai(confirmed=True)

    @app.post("/api/mode/deactivate")
    def deactivate_mode() -> dict[str, Any]:
        return runtime.deactivate_ai()

    @app.post("/api/models/unload")
    def unload_models() -> dict[str, Any]:
        runtime.unload_heavy_models()
        return runtime.get_status()

    # ---- Config & Settings ----

    @app.get("/api/config")
    def get_config() -> dict[str, Any]:
        return {
            "config": runtime.config,
            "supported_embeddings": SUPPORTED_EMBEDDING_MODELS,
            "supported_rerankers": SUPPORTED_RERANKER_MODELS,
        }

    @app.put("/api/config")
    def update_config(patch: dict[str, Any]) -> dict[str, Any]:
        # Prevent flipping startup mode to active automatically without modal confirmation
        if "mode" in patch and isinstance(patch["mode"], dict):
            patch["mode"]["default"] = "search_only"
        updated = runtime.update_config(patch)
        return {"config": updated, "status": runtime.get_status()}

    # Keep the original /folders routes compatible with existing clients.

    @app.get("/api/folders")
    def list_sources(detect: bool = True) -> dict[str, Any]:
        return {"folders": runtime.store.list_sources(detect=detect)}

    @app.post("/api/folders")
    def add_source(payload: SourceRequest) -> dict[str, Any]:
        try:
            src = runtime.add_source(payload.path, tag_matkul=payload.tag_matkul)
            return {"folder": src}
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.delete("/api/folders/{source_id}")
    def delete_source(source_id: int) -> dict[str, Any]:
        ok = runtime.remove_source(source_id)
        if not ok:
            raise HTTPException(status_code=404, detail="Sumber materi tidak ditemukan.")
        return {"deleted": True}

    def browse_source(*, single_file: bool) -> dict[str, Any]:
        try:
            import tkinter as tk
            from tkinter import filedialog

            root = tk.Tk()
            try:
                if os.name == "nt":
                    # Windows only propagates topmost to dialogs with a mapped owner.
                    root.overrideredirect(True)
                    root.geometry("1x1")
                    root.attributes("-alpha", 0.0)
                    root.attributes("-topmost", True)
                    root.update()
                    root.lift()
                    root.focus_force()
                else:
                    root.withdraw()
                    root.attributes("-topmost", True)
                if single_file:
                    patterns = tuple(f"*{ext}" for ext in SUPPORTED_DOC_EXTENSIONS)
                    selected = filedialog.askopenfilename(
                        parent=root, title="Pilih File Materi Kuliah",
                        filetypes=[("Materi kuliah", patterns)],
                    )
                else:
                    selected = filedialog.askdirectory(parent=root, title="Pilih Folder Materi Kuliah")
            finally:
                root.destroy()
            return {"path": selected or ""}
        except Exception as exc:
            return {"path": "", "error": f"Dialog tidak tersedia. Masukkan lokasi secara manual. {exc}"}

    @app.post("/api/folders/browse")
    def browse_folder() -> dict[str, Any]:
        return browse_source(single_file=False)

    @app.post("/api/files/browse")
    def browse_file() -> dict[str, Any]:
        return browse_source(single_file=True)

    @app.post("/api/index/start")
    def start_index(payload: IndexRequest) -> dict[str, Any]:
        try:
            return runtime.start_indexing_job(
                force_reindex=payload.force_reindex,
                compute_embeddings=payload.compute_embeddings,
                source_id=payload.source_id,
            )
        except RuntimeError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @app.get("/api/index/progress")
    def get_index_progress() -> dict[str, Any]:
        return dict(runtime.indexing_state)

    @app.get("/api/documents")
    def list_documents(status: str | None = Query(default=None)) -> dict[str, Any]:
        return {"documents": runtime.store.list_documents(status=status)}

    @app.get("/api/documents/{document_id}/preview")
    def preview_document(document_id: int, page: int = Query(default=1, ge=1)) -> dict[str, Any]:
        doc = runtime.store.get_document_pages(document_id)
        if not doc:
            raise HTTPException(status_code=404, detail="Dokumen tidak ditemukan.")
        page_chunks = [c for c in doc["chunks"] if int(c["halaman"]) == page]
        chapters = list(dict.fromkeys(c["judul_bab"] for c in doc["chunks"] if c["judul_bab"]))
        return {
            "document": {
                "id": doc["id"],
                "path_relatif": doc["path_relatif"],
                "tipe": doc["tipe"],
                "jumlah_halaman": doc["jumlah_halaman"],
                "tag_matkul": doc["tag_matkul"],
                "chapters": chapters,
            },
            "page": page,
            "chunks": page_chunks,
            "has_visual_preview": doc["tipe"] in ("pdf", "image"),
        }

    @app.get("/api/documents/{document_id}/file")
    def serve_document_file(document_id: int) -> FileResponse:
        doc = runtime.store.get_document_pages(document_id)
        if not doc:
            raise HTTPException(status_code=404, detail="Dokumen tidak ditemukan.")
        file_path = _ensure_path_within_sources(runtime, Path(doc["abs_path"]))
        if not file_path.exists():
            raise HTTPException(status_code=404, detail="File fisik tidak ditemukan.")
        mime, _ = mimetypes.guess_type(str(file_path))
        return FileResponse(
            path=str(file_path),
            media_type=mime or "application/octet-stream",
            content_disposition_type="inline",
        )

    @app.get("/api/documents/{document_id}/page_image")
    def render_page_image(document_id: int, page: int = Query(default=1, ge=1)) -> Response:
        doc = runtime.store.get_document_pages(document_id)
        if not doc:
            raise HTTPException(status_code=404, detail="Dokumen tidak ditemukan.")
        file_path = _ensure_path_within_sources(runtime, Path(doc["abs_path"]))
        if not file_path.exists():
            raise HTTPException(status_code=404, detail="File fisik tidak ditemukan.")

        if doc["tipe"] == "image":
            mime, _ = mimetypes.guess_type(str(file_path))
            return Response(content=file_path.read_bytes(), media_type=mime or "image/png")

        if doc["tipe"] == "pdf":
            pdf_doc = fitz.open(file_path)
            try:
                if page < 1 or page > pdf_doc.page_count:
                    raise HTTPException(status_code=404, detail="Nomor halaman di luar rentang PDF.")
                pix = pdf_doc.load_page(page - 1).get_pixmap(dpi=150, alpha=False)
                return Response(content=pix.tobytes("png"), media_type="image/png")
            finally:
                pdf_doc.close()

        raise HTTPException(status_code=400, detail="Pratinjau gambar hanya tersedia untuk PDF dan gambar.")

    @app.post("/api/documents/{document_id}/open")
    def open_document_os(document_id: int) -> dict[str, Any]:
        doc = runtime.store.get_document_pages(document_id)
        if not doc:
            raise HTTPException(status_code=404, detail="Dokumen tidak ditemukan.")
        file_path = _ensure_path_within_sources(runtime, Path(doc["abs_path"]))
        if not file_path.exists():
            raise HTTPException(status_code=404, detail="File fisik tidak ditemukan.")
        try:
            if os.name == "nt":
                os.startfile(str(file_path))  # type: ignore[attr-defined]
            else:
                subprocess.Popen(["xdg-open", str(file_path)])
            return {"opened": True, "path": str(file_path)}
        except Exception as exc:
            raise HTTPException(status_code=500, detail=f"Gagal membuka file: {exc}")

    # ---- Search, Bookmarks & History (Always available in Search-only & AI mode) ----

    @app.post("/api/search")
    def search_materials(payload: SearchRequest) -> dict[str, Any]:
        # In search_only mode, keep reranker disabled unless user explicitly toggled it,
        # and NEVER touch generative LLM components.
        embedder = None
        if payload.strategy in ("vector", "hybrid", "hybrid_rerank"):
            embedder = runtime.get_embedder(create_if_missing=True)
        reranker = runtime.get_reranker() if payload.strategy == "hybrid_rerank" or bool(
            runtime.config.get("reranker", {}).get("enabled", False)
        ) else None

        res = retrieve_candidates(
            store=runtime.store,
            query=payload.query,
            config=runtime.config,
            embedder=embedder,
            vector_cache=runtime.vector_cache,
            reranker=reranker,
            strategy=payload.strategy,
            filters=payload.filters,
            top_k_override=payload.top_k,
        )

        candidates_out = [
            {
                "chunk_id": c.chunk_id,
                "document_id": c.document_id,
                "source_id": c.source_id,
                "file": Path(c.path_relatif).name,
                "path_relatif": c.path_relatif,
                "file_type": c.file_type,
                "tag_matkul": c.tag_matkul,
                "page": c.page_number,
                "chapter_title": c.chapter_title,
                "snippet": c.snippet,
                "text": c.text,
                "score": round(c.final_score, 4),
                "bm25_score": round(c.bm25_score, 4),
                "vector_score": round(c.vector_score, 4),
                "rerank_score": round(c.rerank_score, 4) if c.rerank_score is not None else None,
                "ocr_used": bool(c.metadata.get("ocr_used", False)),
                "ocr_low_quality": bool(c.metadata.get("ocr_low_quality", False)),
            }
            for c in res["candidates"]
        ]

        if payload.record_history and payload.query.strip():
            runtime.store.record_search_history(
                query=payload.query,
                mode=res["effective_strategy"],
                filters=payload.filters,
                result_count=len(candidates_out),
            )

        return {
            "query": res["query"],
            "normalized_query": res["normalized_query"],
            "strategy": res["effective_strategy"],
            "latency_ms": res["latency_ms"],
            "warnings": res["warnings"],
            "results": candidates_out,
        }

    @app.get("/api/bookmarks")
    def list_bookmarks() -> dict[str, Any]:
        return {"bookmarks": runtime.store.list_bookmarks()}

    @app.post("/api/bookmarks")
    def add_bookmark(payload: BookmarkRequest) -> dict[str, Any]:
        if not runtime.store.get_chunk_by_id(payload.chunk_id):
            raise HTTPException(status_code=404, detail="Potongan teks tidak ditemukan.")
        return {"bookmark": runtime.store.add_bookmark(payload.chunk_id, payload.catatan)}

    @app.delete("/api/bookmarks/{bookmark_id}")
    def delete_bookmark(bookmark_id: int) -> dict[str, Any]:
        if not runtime.store.remove_bookmark(bookmark_id):
            raise HTTPException(status_code=404, detail="Bookmark tidak ditemukan.")
        return {"deleted": True}

    @app.get("/api/history")
    def list_history() -> dict[str, Any]:
        return {"history": runtime.store.list_search_history()}

    @app.delete("/api/history")
    def clear_history() -> dict[str, Any]:
        runtime.store.clear_search_history()
        return {"cleared": True}

    # ---- AI Q&A & Study Endpoints (Strictly gated by runtime.mode == 'ai_active') ----

    def _require_ai_mode() -> None:
        if runtime.mode != "ai_active":
            raise HTTPException(
                status_code=403,
                detail="Mode Search-only aktif. Aktifkan Mode AI secara sadar setelah konfirmasi izin akademik.",
            )

    @app.get("/api/llm/test")
    async def test_llm_connection() -> dict[str, Any]:
        _require_ai_mode()
        client = runtime.get_llm_client()
        return await client.check_connection()

    async def _prepare_rag_context(payload: QARequest) -> dict[str, Any]:
        llm_cfg = runtime.config.get("llm", {})
        ret_cfg = runtime.config.get("retrieval", {})
        use_rewrite = (
            payload.query_rewriting
            if payload.query_rewriting is not None
            else bool(llm_cfg.get("query_rewriting", False))
        )

        queries = [payload.question]
        if use_rewrite:
            client = runtime.get_llm_client()
            queries = await rewrite_query_for_retrieval(client, payload.question)

        embedder = runtime.get_embedder(create_if_missing=True)
        reranker = runtime.get_reranker()
        merged_by_id: dict[int, Any] = {}
        warnings: list[str] = []
        retrieval_ms = 0.0

        for q in queries:
            res = retrieve_candidates(
                store=runtime.store,
                query=q,
                config=runtime.config,
                embedder=embedder,
                vector_cache=runtime.vector_cache,
                reranker=reranker,
                strategy=payload.strategy,
                filters=payload.filters,
            )
            retrieval_ms += res["latency_ms"]
            warnings.extend(res["warnings"])
            for cand in res["candidates"]:
                existing = merged_by_id.get(cand.chunk_id)
                if existing is None or cand.final_score > existing.final_score:
                    merged_by_id[cand.chunk_id] = cand

        final_k = int(ret_cfg.get("final_k", 6))
        candidates = sorted(
            merged_by_id.values(),
            key=lambda c: c.final_score,
            reverse=True,
        )[:final_k]

        min_score = float(ret_cfg.get("min_score", 0.35))
        gate = check_relevance_gate(candidates, min_score=min_score)
        return {
            "queries": queries,
            "candidates": candidates,
            "gate": gate,
            "warnings": list(dict.fromkeys(warnings)),
            "retrieval_ms": round(retrieval_ms, 2),
        }

    @app.post("/api/qa")
    async def ask_qa(payload: QARequest) -> dict[str, Any]:
        _require_ai_mode()
        prep = await _prepare_rag_context(payload)
        gate = prep["gate"]
        if not gate.passed:
            return {
                "refused": True,
                "answer": f"Tidak ditemukan di materi. {gate.reason}",
                "citations": [],
                "sources": [],
                "gate": {
                    "passed": False,
                    "top_score": gate.top_score,
                    "threshold": gate.threshold,
                    "reason": gate.reason,
                },
                "verification": {"faithfulness_score": 1.0, "is_refusal": True, "claims": []},
                "rewritten_queries": prep["queries"],
                "retrieval_ms": prep["retrieval_ms"],
            }

        language = str(runtime.config.get("ui", {}).get("language", "id"))
        messages, sources = build_qa_messages(
            question=payload.question,
            candidates=prep["candidates"],
            language=language,
            detail_level=payload.detail_level,
        )

        llm_cfg = runtime.config.get("llm", {})
        client = runtime.get_llm_client()
        try:
            answer = await client.complete(
                messages=messages,
                temperature=float(llm_cfg.get("temperature", 0.1)),
                max_tokens=int(llm_cfg.get("max_tokens", 1024)),
            )
        except LocalLLMError as exc:
            raise HTTPException(status_code=503, detail=str(exc))

        citations = extract_citation_indices(answer, max_index=len(sources))
        use_verify = (
            payload.verify_claims
            if payload.verify_claims is not None
            else bool(llm_cfg.get("verify_claims", True))
        )
        verification = (
            await verify_answer_claims(answer, sources, llm_client=client, use_llm_judge=False)
            if use_verify
            else None
        )
        return {
            "refused": False,
            "answer": answer,
            "citations": citations,
            "sources": sources,
            "gate": {
                "passed": True,
                "top_score": gate.top_score,
                "threshold": gate.threshold,
                "reason": gate.reason,
            },
            "verification": verification,
            "rewritten_queries": prep["queries"],
            "retrieval_ms": prep["retrieval_ms"],
            "warnings": prep["warnings"],
        }

    @app.post("/api/qa/stream")
    async def stream_qa(payload: QARequest) -> StreamingResponse:
        _require_ai_mode()
        prep = await _prepare_rag_context(payload)
        gate = prep["gate"]
        language = str(runtime.config.get("ui", {}).get("language", "id"))
        llm_cfg = runtime.config.get("llm", {})

        async def event_stream():
            def _sse(event_name: str, data: dict[str, Any]) -> str:
                return f"event: {event_name}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"

            if not gate.passed:
                yield _sse(
                    "metadata",
                    {
                        "refused": True,
                        "sources": [],
                        "rewritten_queries": prep["queries"],
                        "retrieval_ms": prep["retrieval_ms"],
                        "gate": {
                            "passed": False,
                            "top_score": gate.top_score,
                            "threshold": gate.threshold,
                            "reason": gate.reason,
                        },
                    },
                )
                msg = f"Tidak ditemukan di materi. {gate.reason}"
                yield _sse("token", {"token": msg})
                yield _sse(
                    "done",
                    {
                        "refused": True,
                        "answer": msg,
                        "citations": [],
                        "verification": {"faithfulness_score": 1.0, "is_refusal": True, "claims": []},
                    },
                )
                return

            messages, sources = build_qa_messages(
                question=payload.question,
                candidates=prep["candidates"],
                language=language,
                detail_level=payload.detail_level,
            )
            yield _sse(
                "metadata",
                {
                    "refused": False,
                    "sources": sources,
                    "rewritten_queries": prep["queries"],
                    "retrieval_ms": prep["retrieval_ms"],
                    "warnings": prep["warnings"],
                    "gate": {
                        "passed": True,
                        "top_score": gate.top_score,
                        "threshold": gate.threshold,
                        "reason": gate.reason,
                    },
                },
            )

            client = runtime.get_llm_client()
            collected: list[str] = []
            try:
                async for token in client.stream_complete(
                    messages=messages,
                    temperature=float(llm_cfg.get("temperature", 0.1)),
                    max_tokens=int(llm_cfg.get("max_tokens", 1024)),
                ):
                    collected.append(token)
                    yield _sse("token", {"token": token})
            except LocalLLMError as exc:
                yield _sse("error", {"detail": str(exc)})
                return

            full_answer = "".join(collected).strip()
            citations = extract_citation_indices(full_answer, max_index=len(sources))
            use_verify = (
                payload.verify_claims
                if payload.verify_claims is not None
                else bool(llm_cfg.get("verify_claims", True))
            )
            verification = (
                await verify_answer_claims(full_answer, sources, llm_client=client, use_llm_judge=False)
                if use_verify
                else None
            )
            yield _sse(
                "done",
                {
                    "refused": False,
                    "answer": full_answer,
                    "citations": citations,
                    "verification": verification,
                },
            )

        return StreamingResponse(event_stream(), media_type="text/event-stream")

    # ---- Study Tools (Mode AI) ----

    @app.post("/api/study/quiz")
    async def create_quiz(payload: QuizRequest) -> dict[str, Any]:
        _require_ai_mode()
        chunks = collect_study_chunks(
            runtime.store,
            document_id=payload.document_id,
            chapter_title=payload.chapter_title,
            max_chunks=10,
        )
        if not chunks:
            raise HTTPException(status_code=404, detail="Tidak ada materi ditemukan untuk pilihan tersebut.")
        client = runtime.get_llm_client()
        language = str(runtime.config.get("ui", {}).get("language", "id"))
        try:
            return await generate_quiz(
                client,
                chunks=chunks,
                num_mcq=payload.num_mcq,
                num_essay=payload.num_essay,
                language=language,
            )
        except LocalLLMError as exc:
            raise HTTPException(status_code=503, detail=str(exc))

    @app.post("/api/study/flashcards")
    async def create_flashcards(payload: FlashcardsRequest) -> dict[str, Any]:
        _require_ai_mode()
        chunks = collect_study_chunks(
            runtime.store,
            document_id=payload.document_id,
            chapter_title=payload.chapter_title,
            max_chunks=10,
        )
        if not chunks:
            raise HTTPException(status_code=404, detail="Tidak ada materi ditemukan untuk pilihan tersebut.")
        client = runtime.get_llm_client()
        language = str(runtime.config.get("ui", {}).get("language", "id"))
        try:
            return await generate_flashcards(
                client,
                chunks=chunks,
                count=payload.count,
                language=language,
            )
        except LocalLLMError as exc:
            raise HTTPException(status_code=503, detail=str(exc))

    @app.post("/api/study/flashcards/export")
    def export_flashcards_anki(payload: AnkiExportRequest) -> Response:
        csv_text = flashcards_to_anki_csv(payload.cards)
        return Response(
            content=("\ufeff" + csv_text).encode("utf-8"),
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": 'attachment; filename="notelens_anki_flashcards.csv"'},
        )

    @app.post("/api/study/summary")
    async def create_summary(payload: SummaryRequest) -> dict[str, Any]:
        _require_ai_mode()
        chunks = collect_study_chunks(
            runtime.store,
            document_id=payload.document_id,
            chapter_title=payload.chapter_title,
            max_chunks=12,
        )
        if not chunks:
            raise HTTPException(status_code=404, detail="Tidak ada materi ditemukan untuk pilihan tersebut.")
        client = runtime.get_llm_client()
        language = str(runtime.config.get("ui", {}).get("language", "id"))
        try:
            return await generate_summary(
                client,
                chunks=chunks,
                level=payload.level,
                language=language,
            )
        except LocalLLMError as exc:
            raise HTTPException(status_code=503, detail=str(exc))

    return app


app = create_app()
