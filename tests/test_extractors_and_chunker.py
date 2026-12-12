"""Unit tests for document extractors (PDF, DOCX, PPTX, TXT, MD) and structure chunker."""

from __future__ import annotations

from pathlib import Path

import pymupdf as fitz
from docx import Document
from pptx import Presentation

from app.chunking.chunker import chunk_pages, estimate_tokens
from app.extractors import extract_document


def test_pdf_extraction_with_headings_and_corrupt_handling(tmp_path: Path) -> None:
    pdf_path = tmp_path / "kriptografi.pdf"
    doc = fitz.open()
    page1 = doc.new_page()
    page1.insert_text((72, 72), "Bab 1 Kriptografi Simetris", fontsize=20)
    page1.insert_text(
        (72, 110),
        "Enkripsi simetris menggunakan kunci rahasia yang sama untuk enkripsi dan dekripsi.",
        fontsize=11,
    )
    page2 = doc.new_page()
    page2.insert_text((72, 72), "AES memproses blok data berukuran 128 bit dalam beberapa putaran.", fontsize=11)
    doc.set_toc([[1, "Bab 1 Kriptografi Simetris", 1]])
    doc.save(str(pdf_path))
    doc.close()

    res = extract_document(pdf_path, config={"ocr": {"enabled": False}})
    assert res.error is None
    assert res.file_type == "pdf"
    assert res.page_count == 2
    assert res.pages[0].chapter_title == "Bab 1 Kriptografi Simetris"
    assert "kunci rahasia" in res.pages[0].text
    assert res.pages[1].chapter_title == "Bab 1 Kriptografi Simetris"

    corrupt_pdf = tmp_path / "rusak.pdf"
    corrupt_pdf.write_bytes(b"not a real pdf file")
    bad = extract_document(corrupt_pdf, config={"ocr": {"enabled": False}})
    assert bad.error is not None


def test_docx_and_pptx_extraction(tmp_path: Path) -> None:
    docx_path = tmp_path / "catatan.docx"
    d = Document()
    d.add_heading("Bab 2 Penjadwalan CPU", level=1)
    d.add_paragraph("Round Robin membagi waktu CPU menggunakan time quantum yang tetap.")
    table = d.add_table(rows=2, cols=2)
    table.cell(0, 0).text = "Algoritma"
    table.cell(0, 1).text = "Sifat"
    table.cell(1, 0).text = "SJF"
    table.cell(1, 1).text = "Meminimalkan waktu tunggu rata-rata"
    d.save(str(docx_path))

    d_res = extract_document(docx_path)
    assert d_res.error is None
    assert d_res.file_type == "docx"
    assert d_res.pages[0].chapter_title == "Bab 2 Penjadwalan CPU"
    assert "Round Robin" in d_res.pages[0].text
    assert "SJF | Meminimalkan waktu tunggu rata-rata" in d_res.pages[0].text

    pptx_path = tmp_path / "slide_jarkom.pptx"
    prs = Presentation()
    slide = prs.slides.add_slide(prs.slide_layouts[1])
    slide.shapes.title.text = "Protokol TCP dan UDP"
    slide.placeholders[1].text = "TCP menjamin pengiriman terurut dengan three-way handshake."
    slide.notes_slide.notes_text_frame.text = "UDP lebih cepat untuk streaming video karena tanpa koneksi."
    prs.save(str(pptx_path))

    p_res = extract_document(pptx_path)
    assert p_res.error is None
    assert p_res.file_type == "pptx"
    assert p_res.page_count == 1
    assert p_res.pages[0].chapter_title == "Protokol TCP dan UDP"
    assert "three-way handshake" in p_res.pages[0].text
    assert "streaming video" in p_res.pages[0].text


def test_markdown_extraction_and_chunker_overlap(tmp_path: Path) -> None:
    md_path = tmp_path / "basis_data.md"
    para = " ".join(f"normalisasi relasi tabel indeks B-tree nomor {i}." for i in range(45))
    md_path.write_text(f"# Normalisasi Basis Data\n\n{para}\n\n{para}\n", encoding="utf-8")

    res = extract_document(md_path)
    assert res.error is None
    assert res.file_type == "md"
    assert res.pages[0].chapter_title == "Normalisasi Basis Data"

    chunks = chunk_pages(
        res.pages,
        min_tokens=180,
        target_tokens=300,
        max_tokens=500,
        overlap_ratio=0.12,
    )
    assert len(chunks) >= 2
    for ch in chunks:
        assert "Normalisasi Basis Data" in ch.text
        assert ch.chapter_title == "Normalisasi Basis Data"
        assert estimate_tokens(ch.text) <= 520
