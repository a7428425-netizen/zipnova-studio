// ZipNova Studio Pro - Unified Client State Machine & HCI Controller

let appState = {
  activeMode: "books", // "books" or "files"
  sourcePaths: [],
  outputPath: "",
  isCompressing: false,
  isSinglePdf: false,
  analysis: null
};

// Mode Elements
const tabBooks = document.getElementById('tabBooks');
const tabFiles = document.getElementById('tabFiles');
const panelBooks = document.getElementById('panelBooks');
const panelFiles = document.getElementById('panelFiles');

// Books Elements
const btnSelectBook = document.getElementById('btnSelectBook');
const bookDiagCard = document.getElementById('bookDiagCard');
const bookTypeBadge = document.getElementById('bookTypeBadge');
const bookFileName = document.getElementById('bookFileName');
const bookPageCount = document.getElementById('bookPageCount');
const bookOrigSize = document.getElementById('bookOrigSize');
const bookRecommendation = document.getElementById('bookRecommendation');
const btnClearBook = document.getElementById('btnClearBook');
const chkGrayscale = document.getElementById('chkGrayscale');

// Files Elements
const btnSelectFiles = document.getElementById('btnSelectFiles');
const btnSelectFolder = document.getElementById('btnSelectFolder');
const filesSummaryCard = document.getElementById('filesSummaryCard');
const filesSummaryTitle = document.getElementById('filesSummaryTitle');
const filesSizeBadge = document.getElementById('filesSizeBadge');
const filesSummaryList = document.getElementById('filesSummaryList');
const btnClearFiles = document.getElementById('btnClearFiles');

// Common Destination & Action Elements
const destinationArea = document.getElementById('destinationArea');
const destPathDisplay = document.getElementById('destPathDisplay');
const btnChangeDest = document.getElementById('btnChangeDest');
const btnAction = document.getElementById('btnAction');
const btnActionText = document.getElementById('btnActionText');
const btnCancel = document.getElementById('btnCancel');
const errorCard = document.getElementById('errorCard');
const errorText = document.getElementById('errorText');

// Progress & Results Elements
const progressArea = document.getElementById('progressArea');
const progressStatus = document.getElementById('progressStatus');
const progressPercent = document.getElementById('progressPercent');
const progressBarFill = document.getElementById('progressBarFill');
const progressSub = document.getElementById('progressSub');
const resultCard = document.getElementById('resultCard');
const statOriginal = document.getElementById('statOriginal');
const statCompressed = document.getElementById('statCompressed');
const statSaved = document.getElementById('statSaved');
const resultMeta = document.getElementById('resultMeta');
const btnOpenBookAction = document.getElementById('btnOpenBookAction');
const btnOpenFolderAction = document.getElementById('btnOpenFolderAction');
const btnResetAction = document.getElementById('btnResetAction');

// Radio cards styling
document.querySelectorAll('.radio-card').forEach(card => {
  card.addEventListener('click', () => {
    const groupName = card.querySelector('input').name;
    document.querySelectorAll(`input[name="${groupName}"]`).forEach(inp => {
      inp.closest('.radio-card').classList.remove('selected');
    });
    card.classList.add('selected');
    card.querySelector('input').checked = true;
  });
});

// Mode Switching
function switchMode(mode) {
  if (appState.isCompressing) return;
  appState.activeMode = mode;

  if (mode === "books") {
    tabBooks.classList.add('active');
    tabFiles.classList.remove('active');
    panelBooks.classList.remove('hidden');
    panelBooks.classList.add('active');
    panelFiles.classList.add('hidden');
    panelFiles.classList.remove('active');
  } else {
    tabFiles.classList.add('active');
    tabBooks.classList.remove('active');
    panelFiles.classList.remove('hidden');
    panelFiles.classList.add('active');
    panelBooks.classList.add('hidden');
    panelBooks.classList.remove('active');
  }

  updateActionState();
}

tabBooks.addEventListener('click', () => switchMode("books"));
tabFiles.addEventListener('click', () => switchMode("files"));

// Prevent native drop navigation
window.addEventListener('dragover', (e) => e.preventDefault(), false);
window.addEventListener('drop', (e) => e.preventDefault(), false);

function showError(msg) {
  errorText.textContent = msg;
  errorCard.classList.remove('hidden');
}

function clearError() {
  errorCard.classList.add('hidden');
  errorText.textContent = "";
}

function resetAll() {
  appState.sourcePaths = [];
  appState.outputPath = "";
  appState.isCompressing = false;
  appState.isSinglePdf = false;
  appState.analysis = null;

  bookDiagCard.classList.add('hidden');
  filesSummaryCard.classList.add('hidden');
  destinationArea.classList.add('hidden');
  progressArea.classList.add('hidden');
  resultCard.classList.add('hidden');
  clearError();

  updateActionState();
}

btnClearBook.addEventListener('click', resetAll);
btnClearFiles.addEventListener('click', resetAll);
btnResetAction.addEventListener('click', resetAll);

function updateActionState() {
  if (appState.sourcePaths.length === 0) {
    btnAction.disabled = true;
    btnActionText.textContent = appState.activeMode === "books" ? "اختر كتاباً إلكترونياً للبدء" : "اختر ملفات أو مجلد للبدء";
  } else {
    btnAction.disabled = false;
    btnActionText.textContent = appState.activeMode === "books" ? "بدء ضغط الكتاب الآن 🚀" : "بدء ضغط الملفات والأرشيف 🚀";
  }
}

// -------------------------------------------------------------
// SELECTION HANDLERS
// -------------------------------------------------------------
function applySelection(data, isBookModeHint = true) {
  if (!data || !data.paths || data.paths.length === 0) return;

  clearError();
  appState.sourcePaths = data.paths;
  appState.isSinglePdf = data.is_single_pdf || false;
  appState.outputPath = data.default_output || "";
  appState.analysis = data.analysis || {};

  resultCard.classList.add('hidden');
  progressArea.classList.add('hidden');
  destinationArea.classList.remove('hidden');
  destPathDisplay.textContent = appState.outputPath;

  // Auto-switch mode based on file type
  if (appState.isSinglePdf && isBookModeHint) {
    switchMode("books");
    bookDiagCard.classList.remove('hidden');
    filesSummaryCard.classList.add('hidden');

    bookTypeBadge.textContent = appState.analysis.bookTypeLabel || "كتاب رقمي";
    bookFileName.textContent = appState.analysis.fileName || appState.sourcePaths[0].split(/[\\/]/).pop();
    bookPageCount.textContent = appState.analysis.pageCount ? `${appState.analysis.pageCount} صفحة` : "-";
    bookOrigSize.textContent = appState.analysis.fileSizeStr || "-";
    bookRecommendation.textContent = appState.analysis.recommendation || "جاهز للضغط المتقدم.";

    if (appState.analysis.bookType === "scanned_images") {
      chkGrayscale.checked = true;
    }
  } else {
    switchMode("files");
    filesSummaryCard.classList.remove('hidden');
    bookDiagCard.classList.add('hidden');

    if (data.is_folder) {
      filesSummaryTitle.textContent = `📂 مجلد: ${data.folder_name || 'مجلد'}`;
      filesSizeBadge.textContent = `${data.file_count || 0} ملف (${data.total_size_str || '0 B'})`;
      filesSummaryList.textContent = `المسار: ${appState.sourcePaths[0]}`;
    } else {
      filesSummaryTitle.textContent = `📄 تم اختيار (${appState.sourcePaths.length}) ملف`;
      filesSizeBadge.textContent = data.total_size_str || "-";
      const names = data.names || [];
      filesSummaryList.textContent = names.slice(0, 8).join('\n') + (names.length > 8 ? `\n... و ${names.length - 8} ملفات أخرى` : '');
    }
  }

  updateActionState();
}

// Select Book (PDF)
btnSelectBook.addEventListener('click', async () => {
  try {
    if (window.pywebview && window.pywebview.api) {
      const res = await window.pywebview.api.select_book();
      applySelection(res, true);
    }
  } catch (err) {
    showError("فشل فتح نافذة اختيار الكتاب: " + err);
  }
});

// Select Multiple Files
btnSelectFiles.addEventListener('click', async () => {
  try {
    if (window.pywebview && window.pywebview.api) {
      const res = await window.pywebview.api.select_files();
      applySelection(res, false);
    }
  } catch (err) {
    showError("فشل اختيار الملفات: " + err);
  }
});

// Select Folder
btnSelectFolder.addEventListener('click', async () => {
  try {
    if (window.pywebview && window.pywebview.api) {
      const res = await window.pywebview.api.select_folder();
      applySelection(res, false);
    }
  } catch (err) {
    showError("فشل اختيار المجلد: " + err);
  }
});

// Change Destination
btnChangeDest.addEventListener('click', async () => {
  try {
    if (window.pywebview && window.pywebview.api) {
      const isBook = (appState.activeMode === "books" && appState.isSinglePdf);
      const newPath = await window.pywebview.api.change_output_path(appState.outputPath, isBook);
      if (newPath) {
        appState.outputPath = newPath;
        destPathDisplay.textContent = newPath;
      }
    }
  } catch (err) {
    showError("فشل تغيير مسار الحفظ: " + err);
  }
});

// -------------------------------------------------------------
// EXECUTE COMPRESSION
// -------------------------------------------------------------
btnAction.addEventListener('click', async () => {
  if (appState.sourcePaths.length === 0 || !appState.outputPath || appState.isCompressing) return;

  clearError();
  appState.isCompressing = true;
  btnAction.disabled = true;
  btnActionText.textContent = "⏳ جاري المعالجة والضغط...";
  progressArea.classList.remove('hidden');
  resultCard.classList.add('hidden');

  progressBarFill.style.width = "0%";
  progressPercent.textContent = "0%";
  progressStatus.textContent = "جاري تهيئة المحرك وفحص البنية الداخلية...";
  progressSub.textContent = "";

  const isBook = (appState.activeMode === "books" && appState.isSinglePdf);
  const preset = isBook
    ? document.querySelector('input[name="bookPreset"]:checked').value
    : document.querySelector('input[name="archiveLevel"]:checked').value;
  const grayscale = chkGrayscale.checked;

  try {
    if (window.pywebview && window.pywebview.api) {
      const resp = await window.pywebview.api.start_compression({
        source_paths: appState.sourcePaths,
        output_path: appState.outputPath,
        preset: preset,
        grayscale: grayscale,
        is_book: isBook
      });
      if (resp && !resp.success) {
        showError(resp.error || "فشل بدء العملية");
        appState.isCompressing = false;
        updateActionState();
        progressArea.classList.add('hidden');
      }
    }
  } catch (err) {
    showError("خطأ في بدء الضغط: " + err);
    appState.isCompressing = false;
    updateActionState();
    progressArea.classList.add('hidden');
  }
});

// Cancel Compression
btnCancel.addEventListener('click', async () => {
  try {
    if (window.pywebview && window.pywebview.api) {
      await window.pywebview.api.cancel_compression();
      progressStatus.textContent = "جاري الإلغاء الآمن للعملية...";
    }
  } catch (err) {
    console.error(err);
  }
});

// Progress Callback from Python
window.onCompressionProgress = function(data) {
  if (!data) return;
  const pct = data.percent || 0;
  progressBarFill.style.width = `${pct}%`;
  progressPercent.textContent = `${pct}%`;
  progressStatus.textContent = data.stage || "جاري معالجة البيانات...";
  if (data.currentPage && data.totalPages) {
    progressSub.textContent = `العنصر ${data.currentPage} من ${data.totalPages}`;
  }
};

// Completion Callback from Python
window.onCompressionComplete = function(data) {
  appState.isCompressing = false;
  updateActionState();
  progressArea.classList.add('hidden');

  if (data.success) {
    statOriginal.textContent = data.originalSizeStr || "-";
    statCompressed.textContent = data.compressedSizeStr || "-";
    statSaved.textContent = `${data.savedPercent || 0}%`;
    resultMeta.textContent = `تم معالجة ${data.pagesProcessed || 0} صفحة/ملف في ${data.durationSeconds || 0} ثانية`;

    // Show 'Read Book' only if it was a PDF/Book
    if (appState.activeMode === "books" && appState.isSinglePdf) {
      btnOpenBookAction.classList.remove('hidden');
    } else {
      btnOpenBookAction.classList.add('hidden');
    }

    resultCard.classList.remove('hidden');
  } else {
    showError(data.error || "حدث خطأ غير متوقع أثناء العملية");
  }
};

// Open Book directly
btnOpenBookAction.addEventListener('click', async () => {
  if (appState.outputPath && window.pywebview && window.pywebview.api) {
    await window.pywebview.api.open_book_file(appState.outputPath);
  }
});

// Open Output Folder
btnOpenFolderAction.addEventListener('click', async () => {
  if (appState.outputPath && window.pywebview && window.pywebview.api) {
    await window.pywebview.api.open_output_folder(appState.outputPath);
  }
});
