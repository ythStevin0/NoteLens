"""API tests covering Academic Integrity mode gate, search, Q&A grounding, study tools, and Anki CSV."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.api.main import _ensure_path_within_sources, create_app
from app.generation.verify import verify_answer_claims_lexical
from app.study.flashcards import flashcards_to_anki_csv


def _setup_app(tmp_path: Path):
    materi = tmp_path / "materi"
    materi.mkdir()
    (materi / "jaringan.md").write_text(
        "# Layer Transport\n\nProtokol TCP menggunakan three-way handshake (SYN, SYN-ACK, ACK) sebelum mengirim data.",
        encoding="utf-8",
    )

    cfg_path = tmp_path / "config.yaml"
    cfg_path.write_text(
        yaml.safe_dump(
            {
                "storage": {"index_dir": str(tmp_path / "data" / ".notelens")},
                "mode": {"default": "search_only"},
                "ocr": {"enabled": False},
                "retrieval": {"min_score": 0.35},
            }
        ),
        encoding="utf-8",
    )
    app = create_app(config_path=cfg_path, app_root=tmp_path)
    return app, materi


def test_single_file_source_lifecycle(tmp_path: Path) -> None:
    app, materi = _setup_app(tmp_path)
    selected = materi / "jaringan.md"
    sibling = materi / "lain.txt"
    sibling.write_text("Materi lain.")
    unsupported = materi / "data.zip"
    unsupported.touch()
    with TestClient(app) as client:
        for invalid in (unsupported, materi / "missing.pdf", ""):
            assert client.post("/api/folders", json={"path": str(invalid)}).status_code == 400
        payload = {"path": str(selected), "tag_matkul": "JARKOM"}
        src = client.post("/api/folders", json=payload).json()["folder"]
        assert src["kind"] == "file"
        assert src["portable_path"] == "materi/jaringan.md"
        assert client.get("/api/folders").json()["folders"][0]["detected_count"] == 1
        runtime = app.state.runtime
        with pytest.raises(HTTPException) as exc:
            _ensure_path_within_sources(runtime, sibling)
        assert exc.value.status_code == 403
        job = {"source_id": src["id"], "compute_embeddings": False}
        assert client.post("/api/index/start", json=job).status_code == 200
        runtime._index_thread.join(timeout=5)
        assert client.get("/api/index/progress").json()["summary"]["total_files"] == 1
        hit = client.post("/api/search", json={"query": "TCP", "strategy": "keyword"}).json()["results"][0]
        assert hit["tag_matkul"] == "JARKOM"
        assert client.get(f"/api/documents/{hit['document_id']}/file").content == selected.read_bytes()
        client.post("/api/bookmarks", json={"chunk_id": hit["chunk_id"]})
        assert client.get("/api/bookmarks").json()["bookmarks"][0]["abs_path"] == str(selected)
        assert runtime.store.get_chunk_by_id(hit["chunk_id"])["abs_path"] == str(selected)

    restored = create_app(config_path=tmp_path / "config.yaml", app_root=tmp_path)
    with TestClient(restored) as client:
        runtime = restored.state.runtime
        assert runtime.store.index_all(runtime.config, force_reindex=True, compute_embeddings=False)["total_files"] == 1
        assert client.delete(f"/api/folders/{src['id']}").status_code == 200
        assert client.get("/api/documents").json()["documents"] == []
        assert yaml.safe_load((tmp_path / "config.yaml").read_text())["folders"] == []
        assert selected.exists() and sibling.exists()


def test_academic_integrity_mode_gate_and_search(tmp_path: Path) -> None:
    app, materi = _setup_app(tmp_path)
    with TestClient(app) as client:
        # 1. Startup must strictly default to search_only with no LLM loaded
        st = client.get("/api/status").json()
        assert st["mode"] == "search_only"
        assert st["components"]["llm_loaded"] is False

        # 2. AI endpoints must be blocked (HTTP 403) in search_only mode
        assert client.post("/api/qa", json={"question": "Apa itu TCP?"}).status_code == 403
        assert client.post("/api/study/quiz", json={}).status_code == 403
        assert client.post("/api/study/flashcards", json={}).status_code == 403
        assert client.post("/api/study/summary", json={}).status_code == 403
        assert client.get("/api/llm/test").status_code == 403

        # 3. Activation without explicit confirmation must fail
        assert client.post("/api/mode/activate", json={"confirmed": False}).status_code == 400

        # 4. Register folder and index in keyword mode
        add_res = client.post("/api/folders", json={"path": str(materi), "tag_matkul": "JARKOM"})
        assert add_res.status_code == 200
        folders_before = client.get("/api/folders").json()["folders"]
        assert folders_before[0]["detected_count"] == 1
        assert folders_before[0]["ok_count"] == 0

        runtime = client.app.state.runtime
        summary = runtime.store.index_all(runtime.config, compute_embeddings=False)
        assert summary["indexed_files"] == 1

        # 5. Search works in search_only mode
        s_res = client.post(
            "/api/search",
            json={"query": '"three-way handshake"', "strategy": "keyword"},
        )
        assert s_res.status_code == 200
        body = s_res.json()
        assert len(body["results"]) == 1
        hit = body["results"][0]
        assert hit["file"] == "jaringan.md"
        assert hit["page"] == 1
        assert "<mark>" in hit["snippet"]

        # 6. Bookmarks, history, and document preview work
        bm = client.post("/api/bookmarks", json={"chunk_id": hit["chunk_id"], "catatan": "Penting"})
        assert bm.status_code == 200
        assert len(client.get("/api/bookmarks").json()["bookmarks"]) == 1
        assert len(client.get("/api/history").json()["history"]) == 1

        prev = client.get(f"/api/documents/{hit['document_id']}/preview?page=1")
        assert prev.status_code == 200
        assert "SYN-ACK" in prev.json()["chunks"][0]["teks"]

        # 7. Confirming academic integrity activates AI mode; deactivating returns to search_only
        act = client.post("/api/mode/activate", json={"confirmed": True})
        assert act.status_code == 200
        assert act.json()["mode"] == "ai_active"

        # 8. Out-of-scope Q&A is rejected by relevance gate WITHOUT calling LLM
        oos_qa = client.post(
            "/api/qa",
            json={"question": "Siapa pemenang Piala Dunia 2022?", "strategy": "keyword"},
        )
        assert oos_qa.status_code == 200
        assert oos_qa.json()["refused"] is True

        deact = client.post("/api/mode/deactivate")
        assert deact.status_code == 200
        assert deact.json()["mode"] == "search_only"
        assert deact.json()["components"]["llm_loaded"] is False


def test_qa_and_study_endpoints_with_mock_llm(tmp_path: Path, monkeypatch) -> None:
    app, materi = _setup_app(tmp_path)

    class _FakeLLM:
        async def complete(self, messages, temperature=0.1, max_tokens=1024):
            user_prompt = messages[-1]["content"]
            if "pilihan ganda" in user_prompt.lower():
                return '[{"type":"mcq","question":"Apa mekanisme TCP?","options":["A. Handshake","B. Broadcast"],"answer":"A. Handshake","explanation":"Sesuai materi [1]","source_index":1}]'
            if "flashcard" in user_prompt.lower():
                return '[{"front":"Three-way Handshake","back":"SYN, SYN-ACK, ACK sebelum kirim data.","source_index":1}]'
            if "tingkat penjelasan" in user_prompt.lower():
                return "- TCP memakai three-way handshake (SYN, SYN-ACK, ACK) sebelum mengirim data [1]."
            return "Protokol TCP menggunakan three-way handshake (SYN, SYN-ACK, ACK) sebelum mengirim data [1]."

    with TestClient(app) as client:
        client.post("/api/folders", json={"path": str(materi), "tag_matkul": "JARKOM"})
        runtime = client.app.state.runtime
        runtime.store.index_all(runtime.config, compute_embeddings=False)
        client.post("/api/mode/activate", json={"confirmed": True})
        monkeypatch.setattr(runtime, "get_llm_client", lambda: _FakeLLM())

        qa = client.post("/api/qa", json={"question": "Bagaimana TCP memulai koneksi?", "strategy": "keyword"})
        assert qa.status_code == 200
        qa_body = qa.json()
        assert qa_body["refused"] is False
        assert qa_body["citations"] == [1]
        assert qa_body["sources"][0]["file"] == "jaringan.md"
        assert qa_body["verification"]["faithfulness_score"] >= 0.9

        quiz = client.post("/api/study/quiz", json={"num_mcq": 1, "num_essay": 0})
        assert quiz.status_code == 200
        assert len(quiz.json()["questions"]) == 1

        cards = client.post("/api/study/flashcards", json={"count": 1})
        assert cards.status_code == 200
        assert len(cards.json()["flashcards"]) == 1

        summary = client.post("/api/study/summary", json={"level": "ringkas"})
        assert summary.status_code == 200
        assert summary.json()["citations"] == [1]


def test_claim_verification_and_anki_csv_export() -> None:
    sources = [
        {
            "index": 1,
            "text": "Protokol TCP menjamin keandalan pengiriman paket menggunakan acknowledgement dan retransmisi.",
        }
    ]
    supported_ans = "Protokol TCP menjamin keandalan pengiriman paket melalui acknowledgement [1]."
    ver_ok = verify_answer_claims_lexical(supported_ans, sources)
    assert ver_ok["faithfulness_score"] == 1.0
    assert ver_ok["claims"][0]["status"] == "supported"

    unsupported_ans = "TCP ditemukan pada tahun 1995 oleh perusahaan komersial."
    ver_bad = verify_answer_claims_lexical(unsupported_ans, sources)
    assert ver_bad["faithfulness_score"] == 0.0
    assert ver_bad["claims"][0]["status"] == "unsupported"

    csv_out = flashcards_to_anki_csv(
        [
            {
                "front": "Three-way Handshake",
                "back": "Mekanisme SYN, SYN-ACK, ACK pada TCP.",
                "citation": "jaringan.md, hal. 1",
                "tags": "notelens jaringan",
            }
        ]
    )
    assert "Three-way Handshake" in csv_out
    assert "Sumber: jaringan.md, hal. 1" in csv_out
