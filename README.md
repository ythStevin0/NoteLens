# NoteLens — Search dan Asisten Belajar Offline untuk Materi Kuliah

NoteLens adalah aplikasi desktop web lokal yang berjalan 100% offline untuk mencari dan mempelajari materi kuliah (`PDF`, `DOCX`, `PPTX`, `TXT`, `MD`, dan gambar/PDF hasil scan via OCR) yang tersimpan di folder lokal maupun flashdisk.

## Prinsip Integritas Akademik
- **Mode Search-only adalah mode default** saat aplikasi dibuka dan **tidak memuat/memanggil LLM sama sekali**.
- Fitur AI generatif (**Tanya AI** dan **Belajar**) wajib diaktifkan secara sadar melalui dialog konfirmasi izin penggunaan akademik.
- Indikator mode (`Search-only` atau `AI Aktif`) selalu tampil di pojok kanan atas antarmuka, disertai tombol satu klik untuk mematikan AI kapan saja.
- NoteLens tidak menyediakan mode tersembunyi atau penyamaran. Sebelum menggunakan fitur AI saat ujian *open note*, pastikan Anda telah meminta izin tertulis atau konfirmasi dari dosen/pengawas.

## Struktur Proyek
- `app/extractors/` — Ekstraktor PDF (PyMuPDF), DOCX, PPTX (termasuk speaker notes), TXT/MD, dan OCR Tesseract (`ind+eng`).
- `app/chunking/` — Pemotongan teks sadar struktur (target 200–500 token, overlap 10–15%, menyertakan judul bab).
- `app/index/` — Penyimpanan atomik SQLite (`index.db`), indeks keyword FTS5 (BM25), dan embedding semantik (`fastembed` ONNX).
- `app/retrieval/` — Hybrid search dengan Reciprocal Rank Fusion (`k=60`), cross-encoder reranker opsional, dan gerbang relevansi (`min_score`).
- `app/generation/` — Klien OpenAI-compatible lokal (`127.0.0.1` only), prompt bersitasi ketat, *query rewriting*, dan verifikasi klaim.
- `app/study/` — Generator soal latihan (pilihan ganda & esai), flashcard + ekspor CSV Anki, dan ringkasan bab dengan tingkat penjelasan teratur.
- `app/api/` & `app/ui/` — Server FastAPI (`127.0.0.1:8765`) dan antarmuka web lokal tanpa ketergantungan internet/CDN.
- `eval/` — Skrip evaluasi metrik (`Hit@5`, `MRR`, `Akurasi Penolakan`, `Latensi`, `Faithfulness`).

## Menjalankan Aplikasi
1. Jalankan double-click `run_notelens.bat` atau lewat terminal:
   ```powershell
   .venv\Scripts\python.exe notelens.py serve --open-browser
   ```
2. Buka `http://127.0.0.1:8765` di browser.

## Mengindeks satu file

Di **Beranda / Indexing**, klik **Pilih File...** atau tempel lokasi lengkap dokumen.
Isi tag mata kuliah bila perlu, lalu klik **Tambah & Indeks**. NoteLens hanya memproses
file tersebut. Di tab **Search**, pilih nama file di filter **Semua Sumber** untuk
membatasi pencarian ke dokumen itu. **Indeks Perubahan** dan **Indeks Ulang Penuh**
tetap berlaku untuk semua sumber terdaftar.

Lewat PowerShell, jalankan dari folder proyek

```powershell
.venv\Scripts\python.exe notelens.py index "D:\Kuliah\Bab 1.pdf"
```

## Persiapan Offline & Model
- **Embedding offline**: jalankan `scripts\prepare_models.py` saat masih terhubung internet agar bobot model embedding tersimpan di `models/embeddings/`.
- **Backend LLM lokal** (opsional untuk Mode AI): jalankan Ollama (`http://127.0.0.1:11434/v1`), `llama.cpp` server / `llamafile` (`http://127.0.0.1:8080/v1`), atau LM Studio (`http://127.0.0.1:1234/v1`), lalu pilih di menu **Pengaturan**.
- **OCR Tesseract** (opsional untuk PDF scan/gambar): pasang Tesseract dengan paket bahasa `ind` + `eng` atau letakkan portabel di `models\tesseract\tesseract.exe`.

## Evaluasi & Pengujian
```powershell
.venv\Scripts\pytest.exe -v
.venv\Scripts\python.exe eval\run_eval.py --cases eval\sample_eval_cases.json
```
