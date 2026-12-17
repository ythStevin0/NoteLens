(() => {
  const I18N = {
    id: {
      brandSub: "Search & Asisten Belajar Offline",
      navHome: "Beranda / Indexing",
      navSearch: "Search",
      navQA: "Tanya AI",
      navStudy: "Belajar",
      navSettings: "Pengaturan",
      homeHeading: "Manajemen Materi & Indeks",
      homeSubheading: "Tambahkan file atau folder dari komputer atau flashdisk untuk pencarian dan tanya jawab.",
      searchOnly: "Search-only",
      aiActive: "AI Aktif",
      activateAiBtn: "Aktifkan AI",
      deactivateAiBtn: "Matikan AI",
      foldersTitle: "Materi Kuliah",
      foldersHint: "Pilih satu file untuk mengindeksnya saja, atau pilih folder untuk menambahkan seluruh isinya.",
      browseFileBtn: "Pilih File...",
      browsePending: "Menunggu pilihan di jendela NoteLens. Jika tidak terlihat, tekan Alt + Tab.",
      browseBtn: "Pilih Folder...",
      addFolderBtn: "Tambah & Indeks",
      indexStatusTitle: "Status & Proses Indexing",
      statDocs: "Dokumen",
      statPages: "Halaman/Slide",
      statChunks: "Potongan",
      statVectors: "Vektor",
      computeEmbeddingsLbl: "Buat embedding semantik (Hybrid Search)",
      indexIncBtn: "Indeks Perubahan",
      indexFullBtn: "Indeks Ulang Penuh",
      docLogTitle: "Daftar Dokumen & Log Kegagalan / OCR",
      searchBtn: "Cari",
      resultsTab: "Hasil Pencarian",
      bookmarksTab: "Bookmark",
      historyTab: "Riwayat",
      previewTitle: "Pratinjau Halaman",
      previewEmpty: "Pilih salah satu hasil pencarian untuk melihat teks halaman atau gambar asli.",
      aiLockedTitle: "Mode Search-only sedang aktif.",
      aiLockedDesc: "Fitur Tanya AI tidak dimuat dan tidak dapat dipanggil sebelum Anda mengonfirmasi izin akademik.",
      studyLockedDesc: "Generator soal, flashcard, dan ringkasan membutuhkan Mode AI aktif.",
      qaTitle: "Tanya-Jawab Bersitasi",
      qaWelcome: "Ajukan pertanyaan tentang materi kuliah Anda. Jawaban hanya bersumber dari dokumen terindeks dan disertai nomor sitasi yang dapat diklik.",
      askBtn: "Tanya",
      stopBtn: "Batalkan",
      sourcePanelTitle: "Panel Sumber & Verifikasi",
      sourcePanelEmpty: "Klik nomor sitasi [1], [2] pada jawaban untuk memeriksa potongan teks asli dan halaman rujukan.",
      quizTab: "Generator Soal Latihan",
      flashcardsTab: "Flashcard & Anki",
      summaryTab: "Ringkasan Bab / File",
      genQuizBtn: "Buat Latihan Soal",
      genFlashcardsBtn: "Buat Flashcard",
      exportAnkiBtn: "Ekspor CSV (Anki)",
      genSummaryBtn: "Buat Ringkasan",
      llmSettingsTitle: "Backend LLM Lokal (OpenAI-Compatible)",
      retrievalSettingsTitle: "Retrieval, Embedding, OCR & Mode",
      saveSettingsBtn: "Simpan Pengaturan",
      modalTitle: "Konfirmasi Integritas Akademik",
      modalBody: "Mode Search-only adalah mode default NoteLens dan tidak memanggil AI generatif sama sekali. Sebelum mengaktifkan Mode AI, pastikan penggunaan AI diizinkan oleh dosen atau aturan ujian yang berlaku.",
      modalPolicy: "NoteLens tidak menyediakan mode tersembunyi atau penyamaran. Status 'AI Aktif' akan selalu terlihat di pojok atas layar dan dapat dimatikan kapan saja dengan satu klik.",
      modalCheck: "Saya memahami dan memastikan penggunaan AI diizinkan di tempat dan waktu ini.",
      cancelBtn: "Tetap Search-only",
      confirmAiBtn: "Aktifkan Mode AI"
    },
    en: {
      brandSub: "Offline Search & Study Assistant",
      navHome: "Home / Indexing",
      navSearch: "Search",
      navQA: "Ask AI",
      navStudy: "Study",
      navSettings: "Settings",
      homeHeading: "Materials & Index Workspace",
      homeSubheading: "Add files or folders from your computer or USB drive for search and Q&A.",
      searchOnly: "Search-only",
      aiActive: "AI Active",
      activateAiBtn: "Enable AI",
      deactivateAiBtn: "Turn Off AI",
      foldersTitle: "Lecture Materials",
      foldersHint: "Choose one file to index it alone, or choose a folder to add all its contents.",
      browseFileBtn: "Browse File...",
      browsePending: "Waiting for your selection in NoteLens. If the dialog is hidden, press Alt + Tab.",
      browseBtn: "Browse Folder...",
      addFolderBtn: "Add & Index",
      indexStatusTitle: "Index Status & Progress",
      statDocs: "Documents",
      statPages: "Pages/Slides",
      statChunks: "Chunks",
      statVectors: "Vectors",
      computeEmbeddingsLbl: "Compute semantic embeddings (Hybrid Search)",
      indexIncBtn: "Index Changes",
      indexFullBtn: "Full Re-index",
      docLogTitle: "Documents & Failure / OCR Log",
      searchBtn: "Search",
      resultsTab: "Search Results",
      bookmarksTab: "Bookmarks",
      historyTab: "History",
      previewTitle: "Page Preview",
      previewEmpty: "Select a search result to preview extracted page text or original image.",
      aiLockedTitle: "Search-only mode is active.",
      aiLockedDesc: "Ask AI is unloaded and disabled until you confirm academic permission.",
      studyLockedDesc: "Quiz, flashcards, and summary tools require AI mode to be enabled.",
      qaTitle: "Cited Q&A",
      qaWelcome: "Ask questions about your lecture materials. Answers are strictly grounded in indexed files with clickable citations.",
      askBtn: "Ask",
      stopBtn: "Cancel",
      sourcePanelTitle: "Sources & Claim Verification",
      sourcePanelEmpty: "Click citation badges [1], [2] in an answer to inspect the exact source chunk and page.",
      quizTab: "Practice Quiz",
      flashcardsTab: "Flashcards & Anki",
      summaryTab: "Chapter / File Summary",
      genQuizBtn: "Generate Quiz",
      genFlashcardsBtn: "Generate Flashcards",
      exportAnkiBtn: "Export CSV (Anki)",
      genSummaryBtn: "Generate Summary",
      llmSettingsTitle: "Local LLM Backend (OpenAI-Compatible)",
      retrievalSettingsTitle: "Retrieval, Embedding, OCR & Mode",
      saveSettingsBtn: "Save Settings",
      modalTitle: "Academic Integrity Confirmation",
      modalBody: "Search-only mode is the default and never invokes generative AI. Before enabling AI mode, ensure AI assistance is permitted by your lecturer or exam rules.",
      modalPolicy: "NoteLens provides no stealth or hidden mode. The 'AI Active' badge always stays visible in the top bar and can be switched off with one click.",
      modalCheck: "I confirm that AI usage is permitted for my current study or exam context.",
      cancelBtn: "Stay Search-only",
      confirmAiBtn: "Enable AI Mode"
    }
  };

  const state = {
    mode: "search_only",
    lang: "id",
    config: null,
    pollTimer: null,
    qaAbortController: null,
    currentSources: [],
    currentFlashcards: []
  };

  const $ = (id) => document.getElementById(id);

  function esc(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function showToast(message, variant = "default") {
    const stack = $("toastStack");
    if (!stack) return;
    const item = document.createElement("div");
    item.className = `toast ${variant}`;
    item.textContent = message;
    stack.appendChild(item);
    setTimeout(() => {
      item.remove();
    }, 3400);
  }

  function openMobileDrawer() {
    $("mobileNavBackdrop").classList.remove("hidden");
    $("mobileNavDrawer").classList.remove("hidden");
    $("mobileMenuBtn")?.setAttribute("aria-expanded", "true");
  }

  function closeMobileDrawer() {
    $("mobileNavBackdrop")?.classList.add("hidden");
    $("mobileNavDrawer")?.classList.add("hidden");
    $("mobileMenuBtn")?.setAttribute("aria-expanded", "false");
  }

  function activateTab(tabName) {
    document.querySelectorAll(".nav-btn").forEach((b) => {
      b.classList.toggle("active", b.dataset.tab === tabName);
    });
    document.querySelectorAll(".tab-panel").forEach((p) => {
      p.classList.toggle("active", p.id === `tab-${tabName}`);
    });
    closeMobileDrawer();
  }

  function applyTheme(theme) {
    const resolved = theme === "dark" ? "dark" : "light";
    document.documentElement.setAttribute("data-theme", resolved);
    localStorage.setItem("notelens-theme", resolved);
    $("themeIconSun").classList.toggle("hidden", resolved === "light");
    $("themeIconMoon").classList.toggle("hidden", resolved === "dark");
    const mobileThemeBtn = $("mobileThemeToggleBtn");
    if (mobileThemeBtn) {
      mobileThemeBtn.textContent = resolved === "dark" ? "Tema: Gelap" : "Tema: Terang";
    }
  }

  async function api(url, opts = {}) {
    const res = await fetch(url, {
      headers: { "Content-Type": "application/json", ...(opts.headers || {}) },
      ...opts
    });
    if (!res.ok) {
      let detail = `HTTP ${res.status}`;
      try {
        const body = await res.json();
        if (body.detail) detail = body.detail;
      } catch (_) {}
      throw new Error(detail);
    }
    return res.json();
  }

  function applyI18n() {
    const dict = I18N[state.lang] || I18N.id;
    document.querySelectorAll("[data-i18n]").forEach((el) => {
      const key = el.getAttribute("data-i18n");
      if (dict[key]) el.textContent = dict[key];
    });
    updateModeUI();
  }

  function updateModeUI() {
    const dict = I18N[state.lang] || I18N.id;
    const badge = $("modeBadge");
    const badgeText = $("modeBadgeText");
    const toggleBtn = $("modeToggleBtn");
    const isAi = state.mode === "ai_active";

    badge.classList.toggle("ai-active", isAi);
    badge.classList.toggle("search-only", !isAi);
    badgeText.textContent = isAi ? dict.aiActive : dict.searchOnly;
    toggleBtn.textContent = isAi ? dict.deactivateAiBtn : dict.activateAiBtn;
    const mobileToggle = $("mobileModeToggleBtn");
    if (mobileToggle) {
      mobileToggle.textContent = isAi ? dict.deactivateAiBtn : dict.activateAiBtn;
    }

    $("qaLockedBanner").classList.toggle("hidden", isAi);
    $("studyLockedBanner").classList.toggle("hidden", isAi);
    $("qaSendBtn").disabled = !isAi;
    $("genQuizBtn").disabled = !isAi;
    $("genFlashcardsBtn").disabled = !isAi;
    $("genSummaryBtn").disabled = !isAi;
  }

  function openAiModal() {
    $("aiConsentCheck").checked = false;
    $("aiConfirmBtn").disabled = true;
    $("aiConsentModal").classList.remove("hidden");
  }

  function closeAiModal() {
    $("aiConsentModal").classList.add("hidden");
  }

  async function refreshStatus() {
    const status = await api("/api/status");
    state.mode = status.mode;
    state.lang = status.language || state.lang;
    $("ramBadge").textContent = `RAM: ${status.ram_rss_mb} MB`;
    const mobileRam = $("mobileRamBadge");
    if (mobileRam) mobileRam.textContent = `RAM: ${status.ram_rss_mb} MB`;

    const idx = status.index;
    $("statDocs").textContent = idx.indexed_documents;
    $("statPages").textContent = idx.total_pages;
    $("statChunks").textContent = idx.total_chunks;
    $("statVectors").textContent = idx.total_embeddings;
    $("indexDirBadge").textContent = idx.index_dir;

    const ocr = status.ocr;
    $("ocrStatusInfo").textContent = ocr.available
      ? `OCR Ready (${ocr.tesseract_cmd}) — Bahasa: ${(ocr.languages || []).join(", ")}`
      : ocr.message;
    $("ocrStatusInfo").className = `alert small mt-12 ${ocr.available ? "" : "alert-warning"}`;

    applyI18n();
  }

  async function refreshFolders(detect = true) {
    const { folders } = await api(detect ? "/api/folders" : "/api/folders?detect=false");
    const list = $("folderList");
    const filterSel = $("filterSource");
    const previous = filterSel.value;
    filterSel.innerHTML = `<option value="">Semua Sumber</option>`;

    if (!folders.length) {
      list.innerHTML = `<div class="empty-state compact"><div class="muted small">Belum ada file atau folder materi.</div></div>`;
      return;
    }

    list.innerHTML = folders
      .map(
        (f) => `
      <div class="folder-item">
        <div class="result-header">
          <div>
            <div class="result-title">${esc(f.name)} <span class="badge badge-secondary">${f.kind === "file" ? "File" : "Folder"}</span> ${f.tag_matkul ? `<span class="badge badge-secondary">${esc(f.tag_matkul)}</span>` : ""}</div>
            <div class="muted small mono">${esc(f.resolved_path)}</div>
            <div class="muted small tabular mt-6">Portabel: ${esc(f.portable_path)} · ${f.detected_count == null ? "" : f.detected_count + " terdeteksi · "}${f.ok_count || 0} file ok, ${f.error_count || 0} gagal, ${f.total_pages || 0} hal.</div>
          </div>
          <button class="btn btn-xs btn-outline remove-folder-btn" data-id="${f.id}">Hapus</button>
        </div>
      </div>`
      )
      .join("");

    folders.forEach((f) => {
      const opt = document.createElement("option");
      opt.value = f.id;
      opt.textContent = f.tag_matkul ? `${f.name} (${f.tag_matkul})` : f.name;
      filterSel.appendChild(opt);
    });
    if (folders.some((f) => String(f.id) === previous)) filterSel.value = previous;

    list.querySelectorAll(".remove-folder-btn").forEach((btn) => {
      btn.addEventListener("click", async () => {
        await api(`/api/folders/${btn.dataset.id}`, { method: "DELETE" });
        await refreshFolders();
        await refreshDocuments();
        await refreshStatus();
        showToast("Sumber dihapus dari indeks.");
      });
    });
  }

  async function refreshDocuments() {
    const statusFilter = $("docStatusFilter").value;
    const qs = statusFilter ? `?status=${encodeURIComponent(statusFilter)}` : "";
    const { documents } = await api(`/api/documents${qs}`);

    const studySelect = $("studyDocSelect");
    const prevStudyDoc = studySelect.value;
    studySelect.innerHTML = `<option value="">Semua Dokumen Terindeks (Sampel)</option>`;
    documents
      .filter((d) => d.status_indexing === "ok")
      .forEach((d) => {
        const opt = document.createElement("option");
        opt.value = d.id;
        opt.textContent = `${d.path_relatif} (${d.jumlah_halaman} hal.)`;
        studySelect.appendChild(opt);
      });
    studySelect.value = prevStudyDoc;

    if (!documents.length) {
      $("documentsTableWrap").innerHTML = `<div class="empty-state compact"><p class="muted small">Belum ada dokumen terindeks.</p></div>`;
      return;
    }

    const rows = documents
      .map((d) => {
        let badge = `<span class="badge ok">OK</span>`;
        let note = `${d.chunk_count} chunk`;
        if (d.status_indexing === "error") {
          badge = `<span class="badge err">Gagal</span>`;
          note = esc(d.error_message);
        } else if (d.ocr_low_quality_pages && d.ocr_low_quality_pages.length) {
          badge = `<span class="badge warn">OCR Rendah</span>`;
          note = `Hal. OCR rendah: ${d.ocr_low_quality_pages.join(", ")}`;
        }
        return `
          <tr>
            <td><strong>${esc(d.path_relatif)}</strong></td>
            <td class="mono">${esc(d.tipe.toUpperCase())}</td>
            <td class="tabular">${d.jumlah_halaman}</td>
            <td>${badge}</td>
            <td class="small muted">${note}</td>
          </tr>`;
      })
      .join("");

    $("documentsTableWrap").innerHTML = `
      <table>
        <thead><tr><th>File</th><th>Tipe</th><th>Hal/Slide</th><th>Status</th><th>Catatan</th></tr></thead>
        <tbody>${rows}</tbody>
      </table>`;
  }

  async function pollIndexingProgress() {
    const prog = await api("/api/index/progress");
    const wrap = $("progressWrap");
    if (prog.status === "idle") {
      wrap.classList.add("hidden");
      return;
    }
    wrap.classList.remove("hidden");
    $("progressFill").style.width = `${prog.percent || 0}%`;
    $("progressLabel").textContent = `${prog.processed}/${prog.total} file (${prog.percent || 0}%)`;
    $("progressEta").textContent = prog.eta_seconds != null ? `ETA: ${prog.eta_seconds}s` : "ETA: --";
    $("progressFile").textContent = prog.current_file || "";

    if (prog.status === "completed") {
      clearInterval(state.pollTimer);
      state.pollTimer = null;
      const s = prog.summary || {};
      $("indexSummaryBanner").classList.remove("hidden");
      $("indexSummaryBanner").className = "alert mt-12";
      $("indexSummaryBanner").textContent =
        `Selesai dalam ${s.elapsed_seconds || 0}s (${s.pages_per_minute || 0} hal/menit): ` +
        `${s.indexed_files || 0} baru/diubah, ${s.skipped_unchanged || 0} dilewati, ` +
        `${s.deleted_files || 0} dihapus, ${(s.failed_files || []).length} gagal.`;
      await refreshStatus();
      await refreshFolders(prog.source_id == null);
      await refreshDocuments();
      if (s.failed_files?.length) showToast(s.failed_files[0].error, "error");
      else showToast("Indexing selesai.", "success");
    } else if (prog.status === "error") {
      clearInterval(state.pollTimer);
      state.pollTimer = null;
      $("indexSummaryBanner").classList.remove("hidden");
      $("indexSummaryBanner").className = "alert alert-error mt-12";
      $("indexSummaryBanner").textContent = `Indexing gagal: ${prog.error}`;
      showToast(`Indexing gagal: ${prog.error}`, "error");
    }
  }

  async function startIndexing(forceReindex, sourceId = null) {
    $("indexSummaryBanner").classList.add("hidden");
    await api("/api/index/start", {
      method: "POST",
      body: JSON.stringify({
        source_id: sourceId,
        force_reindex: forceReindex,
        compute_embeddings: $("computeEmbeddingsCheck").checked
      })
    });
    if (state.pollTimer) clearInterval(state.pollTimer);
    state.pollTimer = setInterval(pollIndexingProgress, 500);
    await pollIndexingProgress();
  }

  async function runSearch() {
    const query = $("searchInput").value.trim();
    if (!query) return;

    switchSearchSubtab("results");
    const filters = {};
    if ($("filterSource").value) filters.source_id = Number($("filterSource").value);
    if ($("filterType").value) filters.file_type = $("filterType").value;
    if ($("filterTag").value.trim()) filters.tag_matkul = $("filterTag").value.trim();

    const data = await api("/api/search", {
      method: "POST",
      body: JSON.stringify({
        query,
        strategy: $("searchStrategy").value,
        filters
      })
    });

    $("searchLatency").textContent = `${data.results.length} hasil · ${data.latency_ms} ms (${data.strategy})`;
    const warnEl = $("searchWarnings");
    if (data.warnings && data.warnings.length) {
      warnEl.classList.remove("hidden");
      warnEl.textContent = data.warnings.join(" ");
    } else {
      warnEl.classList.add("hidden");
    }

    const list = $("searchResultsList");
    if (!data.results.length) {
      list.innerHTML = `<div class="empty-state compact">Tidak ditemukan hasil yang cocok untuk "${esc(query)}".</div>`;
      return;
    }

    list.innerHTML = data.results
      .map(
        (r) => `
      <div class="result-card" data-doc="${r.document_id}" data-page="${r.page}">
        <div class="result-header">
          <div>
            <div class="result-title">
              <span>${esc(r.file)}</span>
              <span class="badge badge-secondary tabular">${r.file_type === "pptx" ? "Slide" : "Hal."} ${r.page}</span>
            </div>
            <div class="muted small">${esc(r.chapter_title || r.path_relatif)} ${r.tag_matkul ? `· ${esc(r.tag_matkul)}` : ""}</div>
          </div>
          <span class="badge ok tabular">Skor ${r.score.toFixed(2)}</span>
        </div>
        <div class="result-snippet">${r.snippet}</div>
        <div class="result-actions">
          <button class="btn btn-xs btn-outline preview-btn" data-doc="${r.document_id}" data-page="${r.page}">Pratinjau</button>
          <a class="btn btn-xs btn-outline" href="/api/documents/${r.document_id}/file#page=${r.page}" target="_blank" rel="noopener">Buka File (Hal. ${r.page})</a>
          <button class="btn btn-xs btn-outline bookmark-btn" data-chunk="${r.chunk_id}">Bookmark</button>
          ${r.ocr_low_quality ? `<span class="badge warn">OCR Kualitas Rendah</span>` : ""}
        </div>
      </div>`
      )
      .join("");

    list.querySelectorAll(".preview-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        list.querySelectorAll(".result-card").forEach((c) => c.classList.remove("active"));
        btn.closest(".result-card")?.classList.add("active");
        loadPreview(Number(btn.dataset.doc), Number(btn.dataset.page));
      });
    });
    list.querySelectorAll(".bookmark-btn").forEach((btn) => {
      btn.addEventListener("click", async () => {
        await api("/api/bookmarks", {
          method: "POST",
          body: JSON.stringify({ chunk_id: Number(btn.dataset.chunk), catatan: "" })
        });
        btn.textContent = "Tersimpan";
        showToast("Potongan teks disimpan ke bookmark.", "success");
      });
    });

    await refreshStatus();
  }

  async function loadPreview(docId, page) {
    const data = await api(`/api/documents/${docId}/preview?page=${page}`);
    const doc = data.document;
    $("previewActions").innerHTML = `
      <a class="btn btn-xs btn-outline" href="/api/documents/${doc.id}/file#page=${page}" target="_blank" rel="noopener">Buka di Tab</a>
      <button class="btn btn-xs btn-outline" id="osOpenDocBtn">Aplikasi Sistem</button>`;
    $("osOpenDocBtn").addEventListener("click", () => api(`/api/documents/${doc.id}/open`, { method: "POST" }));

    const textHtml = data.chunks
      .map((c) => {
        const ocrWarn = c.ocr_low_quality ? `<div class="alert alert-warning small mb-12">Kualitas OCR rendah pada halaman ini. Periksa gambar asli di atas.</div>` : "";
        return `${ocrWarn}<div class="preview-text">${esc(c.teks)}</div>`;
      })
      .join("");

    const imgHtml = data.has_visual_preview
      ? `<img class="preview-img" src="/api/documents/${doc.id}/page_image?page=${page}" alt="Pratinjau Halaman ${page}" />`
      : "";

    $("previewBody").innerHTML = `
      <div class="small muted mb-12 mono"><strong>${esc(doc.path_relatif)}</strong> · Halaman ${page} / ${doc.jumlah_halaman}</div>
      ${imgHtml}
      ${textHtml || `<p class="muted small">Tidak ada teks pada halaman ini.</p>`}`;
  }

  function switchSearchSubtab(name) {
    document.querySelectorAll("[data-searchsub]").forEach((b) => {
      b.classList.toggle("active", b.dataset.searchsub === name);
    });
    $("searchResultsList").classList.toggle("hidden", name !== "results");
    $("bookmarksList").classList.toggle("hidden", name !== "bookmarks");
    $("historyList").classList.toggle("hidden", name !== "history");
    if (name === "bookmarks") loadBookmarks();
    if (name === "history") loadHistory();
  }

  async function loadBookmarks() {
    const { bookmarks } = await api("/api/bookmarks");
    const box = $("bookmarksList");
    if (!bookmarks.length) {
      box.innerHTML = `<div class="empty-state compact">Belum ada bookmark.</div>`;
      return;
    }
    box.innerHTML = bookmarks
      .map(
        (b) => `
      <div class="result-card">
        <div class="result-header">
          <strong class="result-title">${esc(b.path_relatif)} <span class="badge badge-secondary">Hal. ${b.halaman}</span></strong>
          <button class="btn btn-xs btn-outline del-bm-btn" data-id="${b.id}">Hapus</button>
        </div>
        <div class="result-snippet mt-8">${esc(b.teks.slice(0, 260))}...</div>
      </div>`
      )
      .join("");
    box.querySelectorAll(".del-bm-btn").forEach((btn) => {
      btn.addEventListener("click", async () => {
        await api(`/api/bookmarks/${btn.dataset.id}`, { method: "DELETE" });
        loadBookmarks();
      });
    });
  }

  async function loadHistory() {
    const { history } = await api("/api/history");
    const box = $("historyList");
    if (!history.length) {
      box.innerHTML = `<div class="empty-state compact">Riwayat pencarian masih kosong.</div>`;
      return;
    }
    box.innerHTML = `
      <div class="form-row end"><button id="clearHistBtn" class="btn btn-xs btn-outline">Hapus Riwayat</button></div>
      ${history
        .map(
          (h) => `
        <div class="folder-item form-row">
          <div class="grow">
            <strong>${esc(h.query)}</strong>
            <div class="muted small">${esc(h.mode)} · ${h.result_count} hasil</div>
          </div>
          <button class="btn btn-xs btn-outline rerun-hist-btn" data-q="${esc(h.query)}">Cari Ulang</button>
        </div>`
        )
        .join("")}`;
    $("clearHistBtn").addEventListener("click", async () => {
      await api("/api/history", { method: "DELETE" });
      loadHistory();
    });
    box.querySelectorAll(".rerun-hist-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        $("searchInput").value = btn.dataset.q;
        runSearch();
      });
    });
  }

  function renderAnswerWithCitations(text) {
    const escaped = esc(text).replace(/\n/g, "<br>");
    return escaped.replace(/\[(\d+(?:\s*,\s*\d+)*)\]/g, (match, group) => {
      return group
        .split(",")
        .map((n) => `<button type="button" class="cit-pill" data-cit="${n.trim()}">[${n.trim()}]</button>`)
        .join("");
    });
  }

  function renderSourcesPanel(sources, highlightIndex = null) {
    state.currentSources = sources || [];
    const panel = $("qaSourcesPanel");
    if (!state.currentSources.length) {
      panel.innerHTML = `<p class="muted small">Tidak ada potongan sumber untuk pertanyaan ini.</p>`;
      return;
    }
    panel.innerHTML = state.currentSources
      .map(
        (s) => `
      <div class="result-card ${highlightIndex === s.index ? "active" : ""}" id="src-card-${s.index}">
        <div class="result-header">
          <strong class="result-title">[${s.index}] ${esc(s.file)} <span class="badge badge-secondary">${esc(s.location_label)}</span></strong>
          <span class="badge badge-outline tabular">${Number(s.score).toFixed(2)}</span>
        </div>
        <div class="muted small">${esc(s.chapter_title || s.path_relatif)}</div>
        <div class="preview-text mt-8">${esc(s.text)}</div>
      </div>`
      )
      .join("");
  }

  function renderVerificationPanel(verification) {
    const box = $("qaVerifyPanel");
    if (!verification || verification.is_refusal) {
      box.innerHTML = "";
      return;
    }
    const pct = Math.round((verification.faithfulness_score || 0) * 100);
    const items = (verification.claims || [])
      .map((c) => {
        const cls = c.status === "supported" ? "ok" : c.status === "weak" ? "warn" : "err";
        const lbl = c.status === "supported" ? "Terdukung" : c.status === "weak" ? "Lemah" : "Tidak Terverifikasi";
        return `<div class="small mt-8"><span class="badge ${cls}">${lbl}</span> ${esc(c.sentence)}</div>`;
      })
      .join("");
    box.innerHTML = `<div class="separator my-14"></div><div class="card-header"><h4 class="card-title">Verifikasi Klaim (${pct}%)</h4></div>${items}`;
  }

  async function askAI() {
    if (state.mode !== "ai_active") {
      openAiModal();
      return;
    }
    const question = $("qaInput").value.trim();
    if (!question) return;

    const messagesBox = $("qaMessages");
    const emptyState = messagesBox.querySelector(".empty-state");
    if (emptyState) emptyState.remove();

    const userMsg = document.createElement("div");
    userMsg.className = "msg user";
    userMsg.textContent = question;
    messagesBox.appendChild(userMsg);

    const botMsg = document.createElement("div");
    botMsg.className = "msg assistant";
    botMsg.innerHTML = `<span class="muted">Mencari materi &amp; menyusun jawaban...</span>`;
    messagesBox.appendChild(botMsg);
    messagesBox.scrollTop = messagesBox.scrollHeight;

    $("qaInput").value = "";
    $("qaSendBtn").classList.add("hidden");
    $("qaStopBtn").classList.remove("hidden");
    $("qaVerifyPanel").innerHTML = "";

    const controller = new AbortController();
    state.qaAbortController = controller;
    let accumulated = "";

    try {
      const response = await fetch("/api/qa/stream", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        signal: controller.signal,
        body: JSON.stringify({
          question,
          strategy: $("qaStrategy").value,
          detail_level: $("qaLevel").value
        })
      });
      if (!response.ok) {
        const err = await response.json().catch(() => ({}));
        throw new Error(err.detail || `HTTP ${response.status}`);
      }

      const reader = response.body.getReader();
      const decoder = new TextDecoder("utf-8");
      let buffer = "";

      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const events = buffer.split("\n\n");
        buffer = events.pop() || "";

        for (const rawEvent of events) {
          const lines = rawEvent.split("\n");
          let evName = "message";
          let dataStr = "";
          for (const line of lines) {
            if (line.startsWith("event:")) evName = line.slice(6).trim();
            if (line.startsWith("data:")) dataStr += line.slice(5).trim();
          }
          if (!dataStr) continue;
          const payload = JSON.parse(dataStr);

          if (evName === "metadata") {
            renderSourcesPanel(payload.sources);
          } else if (evName === "token") {
            accumulated += payload.token || "";
            botMsg.innerHTML = renderAnswerWithCitations(accumulated);
            messagesBox.scrollTop = messagesBox.scrollHeight;
          } else if (evName === "error") {
            botMsg.innerHTML = `<div class="alert alert-error">${esc(payload.detail)}</div>`;
          } else if (evName === "done") {
            botMsg.innerHTML = renderAnswerWithCitations(payload.answer || accumulated);
            botMsg.querySelectorAll(".cit-pill").forEach((pill) => {
              pill.addEventListener("click", () => {
                const idx = Number(pill.dataset.cit);
                renderSourcesPanel(state.currentSources, idx);
                const el = $(`src-card-${idx}`);
                if (el) el.scrollIntoView({ behavior: "smooth", block: "nearest" });
              });
            });
            renderVerificationPanel(payload.verification);
          }
        }
      }
    } catch (err) {
      if (err.name === "AbortError") {
        botMsg.innerHTML = renderAnswerWithCitations(accumulated) + `<div class="muted small mt-8">[Generasi dibatalkan oleh pengguna]</div>`;
      } else {
        botMsg.innerHTML = `<div class="alert alert-error">${esc(err.message)}</div>`;
      }
    } finally {
      state.qaAbortController = null;
      $("qaSendBtn").classList.remove("hidden");
      $("qaStopBtn").classList.add("hidden");
    }
  }

  async function loadChaptersForStudyDoc() {
    const docId = $("studyDocSelect").value;
    const chSelect = $("studyChapterSelect");
    chSelect.innerHTML = `<option value="">Semua Bab / Bagian</option>`;
    if (!docId) return;
    const data = await api(`/api/documents/${docId}/preview?page=1`);
    (data.document.chapters || []).forEach((ch) => {
      const opt = document.createElement("option");
      opt.value = ch;
      opt.textContent = ch;
      chSelect.appendChild(opt);
    });
  }

  async function runQuizGenerator() {
    const out = $("quizOutput");
    out.innerHTML = `<div class="muted small">Menyusun soal latihan dari materi...</div>`;
    try {
      const data = await api("/api/study/quiz", {
        method: "POST",
        body: JSON.stringify({
          document_id: $("studyDocSelect").value ? Number($("studyDocSelect").value) : null,
          chapter_title: $("studyChapterSelect").value || null,
          num_mcq: Number($("quizMcqCount").value || 3),
          num_essay: Number($("quizEssayCount").value || 2)
        })
      });
      if (!data.questions.length) {
        out.innerHTML = `<div class="empty-state compact">Tidak ada soal dihasilkan.</div>`;
        return;
      }
      out.innerHTML = data.questions
        .map(
          (q, idx) => `
        <div class="result-card">
          <div class="result-header">
            <strong>Soal ${idx + 1} · ${q.type === "mcq" ? "Pilihan Ganda" : "Esai Singkat"}</strong>
            <span class="badge badge-secondary">${esc(q.citation)}</span>
          </div>
          <div class="mt-8">${esc(q.question)}</div>
          ${q.options && q.options.length ? `<ul class="small">${q.options.map((o) => `<li>${esc(o)}</li>`).join("")}</ul>` : ""}
          <details class="mt-8">
            <summary class="small" style="cursor:pointer;font-weight:600">Lihat Kunci Jawaban &amp; Pembahasan</summary>
            <div class="mt-8 small"><strong>Jawaban:</strong> ${esc(q.answer)}</div>
            <div class="small muted">${esc(q.explanation)}</div>
          </details>
        </div>`
        )
        .join("");
    } catch (err) {
      out.innerHTML = `<div class="alert alert-error">${esc(err.message)}</div>`;
    }
  }

  async function runFlashcardGenerator() {
    const out = $("flashcardsOutput");
    out.innerHTML = `<div class="muted small">Mengekstrak istilah &amp; definisi...</div>`;
    $("exportAnkiBtn").classList.add("hidden");
    try {
      const data = await api("/api/study/flashcards", {
        method: "POST",
        body: JSON.stringify({
          document_id: $("studyDocSelect").value ? Number($("studyDocSelect").value) : null,
          chapter_title: $("studyChapterSelect").value || null,
          count: Number($("flashcardCount").value || 8)
        })
      });
      state.currentFlashcards = data.flashcards || [];
      if (!state.currentFlashcards.length) {
        out.innerHTML = `<div class="empty-state compact">Tidak ada flashcard dihasilkan.</div>`;
        return;
      }
      $("exportAnkiBtn").classList.remove("hidden");
      out.innerHTML = state.currentFlashcards
        .map(
          (c) => `
        <div class="flashcard" title="Klik untuk balik kartu">
          <div class="flashcard-front">${esc(c.front)}</div>
          <div class="flashcard-back hidden">
            <div>${esc(c.back)}</div>
            <div class="muted small mt-8">Sumber: ${esc(c.citation)}</div>
          </div>
        </div>`
        )
        .join("");
      out.querySelectorAll(".flashcard").forEach((card) => {
        card.addEventListener("click", () => {
          card.querySelector(".flashcard-back").classList.toggle("hidden");
        });
      });
    } catch (err) {
      out.innerHTML = `<div class="alert alert-error">${esc(err.message)}</div>`;
    }
  }

  async function exportFlashcardsAnki() {
    const res = await fetch("/api/study/flashcards/export", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ cards: state.currentFlashcards })
    });
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "notelens_anki_flashcards.csv";
    a.click();
    URL.revokeObjectURL(url);
    showToast("CSV Anki berhasil diekspor.", "success");
  }

  async function runSummaryGenerator() {
    const out = $("summaryOutput");
    out.innerHTML = `<div class="muted small">Menyusun ringkasan bersitasi...</div>`;
    try {
      const data = await api("/api/study/summary", {
        method: "POST",
        body: JSON.stringify({
          document_id: $("studyDocSelect").value ? Number($("studyDocSelect").value) : null,
          chapter_title: $("studyChapterSelect").value || null,
          level: $("summaryLevel").value
        })
      });
      const sourcesHtml = (data.sources || [])
        .map((s) => `<div class="small muted">[${s.index}] ${esc(s.file)} (${esc(s.location_label)})</div>`)
        .join("");
      out.innerHTML = `
        <div class="preview-text">${esc(data.summary)}</div>
        <div class="mt-10">${sourcesHtml}</div>`;
    } catch (err) {
      out.innerHTML = `<div class="alert alert-error">${esc(err.message)}</div>`;
    }
  }

  async function loadSettingsForm() {
    const data = await api("/api/config");
    state.config = data.config;
    const c = data.config;

    $("cfgEmbeddingModel").innerHTML = data.supported_embeddings
      .map((m) => `<option value="${esc(m.id)}">${esc(m.label)}</option>`)
      .join("");
    $("cfgRerankerModel").innerHTML = data.supported_rerankers
      .map((m) => `<option value="${esc(m.id)}">${esc(m.label)}</option>`)
      .join("");

    $("cfgLlmUrl").value = c.llm.base_url;
    $("cfgLlmModel").value = c.llm.model;
    $("cfgTemp").value = c.llm.temperature;
    $("cfgMaxTokens").value = c.llm.max_tokens;
    $("cfgQueryRewrite").checked = Boolean(c.llm.query_rewriting);
    $("cfgVerifyClaims").checked = Boolean(c.llm.verify_claims);

    $("cfgEmbeddingModel").value = c.embedding.model;
    $("cfgRerankerModel").value = c.reranker.model;
    $("cfgRerankerEnabled").checked = Boolean(c.reranker.enabled);

    $("cfgMinScore").value = c.retrieval.min_score;
    $("cfgFinalK").value = c.retrieval.final_k;
    $("cfgOcrLangs").value = c.ocr.languages;
    $("cfgOcrEnabled").checked = Boolean(c.ocr.enabled);
    $("cfgColocateIndex").checked = Boolean(c.storage.colocate_with_first_folder);
    $("cfgUiLang").value = c.ui.language;
  }

  async function saveSettings() {
    const patch = {
      llm: {
        base_url: $("cfgLlmUrl").value.trim(),
        model: $("cfgLlmModel").value.trim(),
        temperature: Number($("cfgTemp").value),
        max_tokens: Number($("cfgMaxTokens").value),
        query_rewriting: $("cfgQueryRewrite").checked,
        verify_claims: $("cfgVerifyClaims").checked
      },
      embedding: { model: $("cfgEmbeddingModel").value },
      reranker: {
        enabled: $("cfgRerankerEnabled").checked,
        model: $("cfgRerankerModel").value
      },
      retrieval: {
        min_score: Number($("cfgMinScore").value),
        final_k: Number($("cfgFinalK").value)
      },
      ocr: {
        enabled: $("cfgOcrEnabled").checked,
        languages: $("cfgOcrLangs").value.trim() || "ind+eng"
      },
      storage: {
        colocate_with_first_folder: $("cfgColocateIndex").checked
      },
      ui: {
        language: $("cfgUiLang").value
      }
    };
    const res = await api("/api/config", { method: "PUT", body: JSON.stringify(patch) });
    state.lang = res.config.ui.language;
    await refreshStatus();
    await refreshFolders();
    await refreshDocuments();
    showToast("Pengaturan berhasil disimpan.", "success");
  }

  function bindEvents() {
    const toggleTheme = () => {
      const current = document.documentElement.getAttribute("data-theme") || "light";
      applyTheme(current === "dark" ? "light" : "dark");
    };
    $("themeToggleBtn").addEventListener("click", toggleTheme);
    $("mobileThemeToggleBtn")?.addEventListener("click", toggleTheme);

    $("mobileMenuBtn")?.addEventListener("click", openMobileDrawer);
    $("mobileMenuCloseBtn")?.addEventListener("click", closeMobileDrawer);
    $("mobileNavBackdrop")?.addEventListener("click", closeMobileDrawer);
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape") closeMobileDrawer();
    });

    document.querySelectorAll(".nav-btn").forEach((btn) => {
      btn.addEventListener("click", () => activateTab(btn.dataset.tab));
    });

    document.querySelectorAll("[data-searchsub]").forEach((btn) => {
      btn.addEventListener("click", () => switchSearchSubtab(btn.dataset.searchsub));
    });

    document.querySelectorAll("[data-studysub]").forEach((btn) => {
      btn.addEventListener("click", () => {
        document.querySelectorAll("[data-studysub]").forEach((b) => b.classList.remove("active"));
        document.querySelectorAll(".study-panel").forEach((p) => p.classList.add("hidden"));
        btn.classList.add("active");
        $(`study-${btn.dataset.studysub}`).classList.remove("hidden");
      });
    });

    const toggleLang = async () => {
      const next = state.lang === "id" ? "en" : "id";
      await api("/api/config", { method: "PUT", body: JSON.stringify({ ui: { language: next } }) });
      state.lang = next;
      $("cfgUiLang").value = next;
      applyI18n();
    };
    $("langToggleBtn").addEventListener("click", toggleLang);
    $("mobileLangToggleBtn")?.addEventListener("click", toggleLang);

    const toggleMode = async () => {
      closeMobileDrawer();
      if (state.mode === "ai_active") {
        await api("/api/mode/deactivate", { method: "POST" });
        await refreshStatus();
        showToast("Mode AI dimatikan. Kembali ke Search-only.");
      } else {
        openAiModal();
      }
    };
    $("modeToggleBtn").addEventListener("click", toggleMode);
    $("mobileModeToggleBtn")?.addEventListener("click", toggleMode);

    $("qaUnlockBtn").addEventListener("click", openAiModal);
    $("studyUnlockBtn").addEventListener("click", openAiModal);
    $("aiCancelBtn").addEventListener("click", closeAiModal);
    $("aiConsentCheck").addEventListener("change", () => {
      $("aiConfirmBtn").disabled = !$("aiConsentCheck").checked;
    });
    $("aiConfirmBtn").addEventListener("click", async () => {
      await api("/api/mode/activate", { method: "POST", body: JSON.stringify({ confirmed: true }) });
      closeAiModal();
      await refreshStatus();
      showToast("Mode AI aktif.", "success");
    });

    async function browseSource(endpoint) {
      const status = $("browseStatus");
      const controls = [$("browseFileBtn"), $("browseFolderBtn"), $("addFolderBtn")];
      if ($("addFolderBtn").disabled) return;
      controls.forEach(btn => { btn.disabled = true; });
      status.textContent = (I18N[state.lang] || I18N.id).browsePending;
      status.classList.remove("hidden");
      try {
        const res = await api(endpoint, { method: "POST" });
        if (res.path) {
          const input = $("folderPathInput");
          input.value = res.path;
          input.scrollLeft = input.scrollWidth;
        } else if (res.error) showToast(res.error, "error");
      } catch (err) {
        showToast(err.message, "error");
      } finally {
        status.classList.add("hidden");
        controls.forEach(btn => { btn.disabled = false; });
      }
    }
    $("browseFileBtn").addEventListener("click", () => browseSource("/api/files/browse"));
    $("browseFolderBtn").addEventListener("click", () => browseSource("/api/folders/browse"));

    $("addFolderBtn").addEventListener("click", async () => {
      const p = $("folderPathInput").value.trim().replace(/^"(.+)"$/, "$1");
      if (!p) return showToast("Pilih file atau folder terlebih dahulu.");
      if (state.pollTimer) return showToast("Tunggu hingga pengindeksan selesai.");
      $("addFolderBtn").disabled = true;
      try {
        const { folder: source } = await api("/api/folders", {
          method: "POST",
          body: JSON.stringify({ path: p, tag_matkul: $("folderTagInput").value.trim() })
        });
        await startIndexing(false, source.kind === "file" ? source.id : null);
        $("folderPathInput").value = "";
        $("folderTagInput").value = "";
      } catch (err) {
        showToast(err.message, "error");
      } finally {
        $("addFolderBtn").disabled = false;
      }
    });

    $("indexIncBtn").addEventListener("click", () => startIndexing(false).catch(err => showToast(err.message, "error")));
    $("indexFullBtn").addEventListener("click", () => startIndexing(true).catch(err => showToast(err.message, "error")));
    $("docStatusFilter").addEventListener("change", refreshDocuments);

    $("searchBtn").addEventListener("click", runSearch);
    $("searchInput").addEventListener("keydown", (e) => {
      if (e.key === "Enter") runSearch();
    });

    $("qaSendBtn").addEventListener("click", askAI);
    $("qaStopBtn").addEventListener("click", () => state.qaAbortController?.abort());
    $("qaInput").addEventListener("keydown", (e) => {
      if (e.key === "Enter" && !e.shiftKey) {
        e.preventDefault();
        askAI();
      }
    });

    $("studyDocSelect").addEventListener("change", loadChaptersForStudyDoc);
    $("genQuizBtn").addEventListener("click", runQuizGenerator);
    $("genFlashcardsBtn").addEventListener("click", runFlashcardGenerator);
    $("exportAnkiBtn").addEventListener("click", exportFlashcardsAnki);
    $("genSummaryBtn").addEventListener("click", runSummaryGenerator);

    document.querySelectorAll(".preset-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        $("cfgLlmUrl").value = btn.dataset.url;
        $("cfgLlmModel").value = btn.dataset.model;
        showToast(`Preset ${btn.textContent} dipilih. Klik Simpan Pengaturan.`);
      });
    });

    $("testLlmBtn").addEventListener("click", async () => {
      const el = $("llmTestStatus");
      if (state.mode !== "ai_active") {
        el.textContent = "Aktifkan Mode AI dulu untuk menguji koneksi LLM.";
        return;
      }
      el.textContent = "Menguji koneksi...";
      try {
        const res = await api("/api/llm/test");
        el.textContent = res.connected
          ? `Terhubung! Model tersedia: ${(res.models || []).slice(0, 5).join(", ") || "(default)"}`
          : res.message;
      } catch (err) {
        el.textContent = err.message;
      }
    });

    $("saveSettingsBtn").addEventListener("click", saveSettings);
    $("unloadModelsBtn").addEventListener("click", async () => {
      await api("/api/models/unload", { method: "POST" });
      await refreshStatus();
      showToast("Model dilepas dari RAM.");
    });
    $("forceSearchOnlyBtn").addEventListener("click", async () => {
      await api("/api/mode/deactivate", { method: "POST" });
      await refreshStatus();
      showToast("Kembali ke Mode Search-only.");
    });
  }

  async function init() {
    applyTheme(localStorage.getItem("notelens-theme") || "light");
    bindEvents();
    await loadSettingsForm();
    await refreshStatus();
    await refreshFolders();
    await refreshDocuments();
  }

  init().catch((err) => console.error("NoteLens init failed:", err));
})();
