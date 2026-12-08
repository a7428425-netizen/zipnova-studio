"""
ZipNova Studio Pro - Main Application Entrypoint (hardened revision)
Unified Book Optimizer & High-Performance Files/Folders Compressor.
"""

import os
import re
import sys
import json
import time
import subprocess
import threading
from pathlib import Path

# Resolve base directory (works in both normal Python run and PyInstaller bundle)
APP_DIR = os.path.dirname(os.path.abspath(__file__))
if getattr(sys, "frozen", False):
    BASE_DIR = getattr(sys, "_MEIPASS", APP_DIR)
else:
    BASE_DIR = APP_DIR

if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

APP_TITLE = "ZipNova Studio Pro"
_PRESET_RE = re.compile(r"^[A-Za-z0-9_-]{1,32}$")
_TMP_MARK = ".zipnova-tmp"


def _fatal(message: str):
    """Show a native error box (works with --noconsole builds where print() is invisible)."""
    try:
        import ctypes
        ctypes.windll.user32.MessageBoxW(0, message, APP_TITLE, 0x10)
    except Exception:
        print(message, file=sys.stderr)


try:
    import webview
    from core.unified_engine import UnifiedEngine
    from core.compressor import format_size
    from core.dialogs import select_files_dialog, select_folder_dialog, save_zip_dialog
except Exception as _imp_err:  # missing dependency / broken bundle
    _fatal(f"فشل تحميل مكونات البرنامج:\n{type(_imp_err).__name__}: {_imp_err}")
    sys.exit(1)


# ───────────────────────────── helpers ─────────────────────────────

def _norm(p: str) -> str:
    return os.path.normcase(os.path.realpath(os.path.abspath(p)))


def _is_inside(child: str, parent: str) -> bool:
    """True if child == parent or child is under parent (both already normalized)."""
    try:
        return os.path.commonpath([child, parent]) == parent
    except ValueError:  # different drives
        return False


def _unique_path(path: str) -> str:
    """Never propose an existing file as default output (prevents silent overwrite)."""
    if not os.path.exists(path):
        return path
    base, ext = os.path.splitext(path)
    i = 2
    while os.path.exists(f"{base} ({i}){ext}"):
        i += 1
    return f"{base} ({i}){ext}"


def _temp_path(final_path: str) -> str:
    base, ext = os.path.splitext(final_path)
    return f"{base}{_TMP_MARK}{ext}"  # keeps the extension so the engine behaves the same


def _safe_remove(path: str):
    try:
        if os.path.isfile(path):
            os.remove(path)
    except OSError:
        pass


class UnifiedStudioAPI:
    """API bridge connecting Frontend (HTML/JS) to Python Core.

    SECURITY NOTE: every public method here is callable from JavaScript.
    Treat all arguments as untrusted input.
    """

    def __init__(self):
        self._window = None
        self._cancel_event = threading.Event()
        self._busy = threading.Lock()          # only one job at a time
        self._thread = None
        self._produced = set()                 # outputs created by this app (allowed to be opened)

    def set_window(self, window):
        self._window = window

    # ───────────── pickers ─────────────

    def select_book(self):
        try:
            files = select_files_dialog("اختر الكتاب الإلكتروني (PDF)")
            if not files:
                return {"success": False}

            first_file = files[0]
            is_single_pdf = (len(files) == 1 and Path(first_file).suffix.lower() == ".pdf")

            if is_single_pdf:
                try:
                    analysis = UnifiedEngine.analyze(first_file)
                except Exception:
                    # Corrupt / encrypted PDF must not block the user completely
                    size = os.path.getsize(first_file)
                    analysis = {
                        "bookType": "generic",
                        "bookTypeLabel": "تعذّر تحليل الملف (قد يكون مشفراً أو تالفاً)",
                        "pageCount": 0,
                        "fileSizeBytes": size,
                        "fileSizeStr": format_size(size),
                        "recommendation": "لم يتم تحليل الملف؛ يمكنك ضغطه كأرشيف ZIP.",
                    }
                base, ext = os.path.splitext(first_file)
                default_output = _unique_path(f"{base}_مضغوط{ext}")
            else:
                total_size = sum(os.path.getsize(f) for f in files if os.path.exists(f))
                first_dir = os.path.dirname(first_file)
                default_output = _unique_path(os.path.join(first_dir, "archive_books.zip"))
                analysis = {
                    "bookType": "generic",
                    "bookTypeLabel": f"مجموعة ملفات ({len(files)} عناصر)",
                    "pageCount": len(files),
                    "fileSizeBytes": total_size,
                    "fileSizeStr": format_size(total_size),
                    "recommendation": "مجموعة ملفات؛ سيتم تجميعها وضغطها في أرشيف عالي الكفاءة.",
                }

            return {
                "success": True,
                "paths": files,
                "is_single_pdf": is_single_pdf,
                "analysis": analysis,
                "default_output": default_output,
            }
        except Exception as e:
            return {"success": False, "error": str(e)}

    def select_files(self):
        try:
            files = select_files_dialog("اختر الملفات المراد ضغطها")
            if not files:
                return {"success": False}

            total_size = sum(os.path.getsize(f) for f in files if os.path.exists(f))
            first_dir = os.path.dirname(files[0])
            first_stem = Path(files[0]).stem
            name = f"{first_stem}.zip" if len(files) == 1 else "archive.zip"
            # _unique_path: picking "x.zip" must NOT propose "x.zip" as output (would destroy the source)
            default_output = _unique_path(os.path.join(first_dir, name))

            return {
                "success": True,
                "paths": files,
                "names": [os.path.basename(f) for f in files],
                "is_folder": False,
                "is_single_pdf": (len(files) == 1 and Path(files[0]).suffix.lower() == ".pdf"),
                "total_size": total_size,
                "total_size_str": format_size(total_size),
                "default_output": default_output,
            }
        except Exception as e:
            return {"success": False, "error": str(e)}

    def select_folder(self):
        try:
            folder = select_folder_dialog("اختر المجلد المراد ضغطه")
            if not folder or not os.path.isdir(folder):
                return {"success": False}

            norm = os.path.normpath(folder)
            if os.path.dirname(norm) == norm:  # drive root such as C:\
                return {"success": False, "error": "لا يمكن ضغط جذر قرص كامل. اختر مجلداً محدداً."}

            total_size = 0
            file_count = 0
            for r, _, fnames in os.walk(norm, onerror=lambda e: None):
                for f in fnames:
                    fp = os.path.join(r, f)
                    try:
                        if os.path.islink(fp):
                            continue
                        total_size += os.path.getsize(fp)
                        file_count += 1
                    except OSError:
                        pass

            folder_name = os.path.basename(norm)
            default_output = _unique_path(os.path.join(os.path.dirname(norm), f"{folder_name}.zip"))

            return {
                "success": True,
                "paths": [folder],
                "folder_name": folder_name,
                "is_folder": True,
                "is_single_pdf": False,
                "file_count": file_count,
                "total_size": total_size,
                "total_size_str": format_size(total_size),
                "default_output": default_output,
            }
        except Exception as e:
            return {"success": False, "error": str(e)}

    def change_output_path(self, current_path="", is_book=False):
        try:
            current_path = current_path if isinstance(current_path, str) else ""
            init_dir = os.path.dirname(current_path) if current_path else ""
            default_name = os.path.basename(current_path) if current_path else (
                "book_compressed.pdf" if is_book else "archive.zip")
            chosen = save_zip_dialog("اختر مكان حفظ الملف الناتج", default_name, init_dir)
            if not chosen:
                return current_path
            want = ".pdf" if is_book else ".zip"
            if os.path.splitext(chosen)[1].lower() != want:
                chosen += want  # the dialog may be zip-only; enforce the right extension
            return chosen
        except Exception:
            return current_path

    # ───────────── compression ─────────────

    @staticmethod
    def _validate_job(options):
        """Returns (error_message, clean_values). Never trust the JS side."""
        if not isinstance(options, dict):
            return "طلب غير صالح", None

        sources = options.get("source_paths")
        output = options.get("output_path")
        preset = options.get("preset", "balanced")
        grayscale = bool(options.get("grayscale", False))

        if (not isinstance(sources, list) or not sources
                or not all(isinstance(s, str) and s.strip() for s in sources)):
            return "المسارات غير مكتملة", None
        if not isinstance(output, str) or not output.strip():
            return "مسار الحفظ غير محدد", None
        if not isinstance(preset, str) or not _PRESET_RE.match(preset):
            return "إعداد الضغط غير صالح", None

        for s in sources:
            if not os.path.exists(s):
                return f"المصدر غير موجود: {s}", None

        out_ext = os.path.splitext(output)[1].lower()
        if out_ext not in (".pdf", ".zip"):
            return "صيغة الملف الناتج يجب أن تكون PDF أو ZIP", None

        single_pdf = (len(sources) == 1 and os.path.isfile(sources[0])
                      and Path(sources[0]).suffix.lower() == ".pdf")
        if out_ext == ".pdf" and not single_pdf:
            return "إخراج PDF متاح فقط عند اختيار كتاب PDF واحد", None

        out_norm = _norm(output)
        for s in sources:
            s_norm = _norm(s)
            if out_norm == s_norm:
                return "ملف الحفظ هو نفسه ملف المصدر! اختر اسماً آخر لتفادي ضياع الملف الأصلي.", None
            if os.path.isdir(s) and _is_inside(out_norm, s_norm):
                return "لا يمكن حفظ الأرشيف داخل المجلد الذي يتم ضغطه.", None

        out_dir = os.path.dirname(os.path.abspath(output))
        if not os.path.isdir(out_dir) or not os.access(out_dir, os.W_OK):
            return "مجلد الحفظ غير موجود أو لا تملك صلاحية الكتابة فيه", None

        return None, {"sources": sources, "output": os.path.abspath(output),
                      "preset": preset, "grayscale": grayscale}

    def start_compression(self, options):
        try:
            err, job = self._validate_job(options)
            if err:
                return {"success": False, "error": err}

            if not self._busy.acquire(blocking=False):
                return {"success": False, "error": "هناك عملية ضغط قيد التنفيذ بالفعل"}

            self._cancel_event.clear()
            final_output = job["output"]
            tmp_output = _temp_path(final_output)
            _safe_remove(tmp_output)

            last_sent = [0.0]

            def on_progress(pdata):
                now = time.monotonic()
                if now - last_sent[0] < 0.12:  # real throttle (max ~8 updates/sec)
                    return
                last_sent[0] = now
                self._dispatch("window.onCompressionProgress", pdata)

            def worker():
                res = {"success": False, "error": "فشل غير معروف"}
                try:
                    res = UnifiedEngine.compress(
                        source_paths=job["sources"],
                        output_path=tmp_output,           # write to temp, publish atomically
                        preset=job["preset"],
                        grayscale=job["grayscale"],
                        on_progress=on_progress,
                        cancel_event=self._cancel_event,
                    )
                    ok = (isinstance(res, dict) and res.get("success", True) is not False
                          and os.path.isfile(tmp_output))
                    if ok:
                        os.replace(tmp_output, final_output)
                        self._produced.add(_norm(final_output))
                        for k, v in list(res.items()):
                            if isinstance(v, str) and os.path.normcase(v) == os.path.normcase(tmp_output):
                                res[k] = final_output
                except Exception as e:
                    res = {"success": False, "error": f"{type(e).__name__}: {e}"}
                finally:
                    _safe_remove(tmp_output)  # nothing half-written is ever left behind
                    self._busy.release()
                self._dispatch("window.onCompressionComplete", res)

            self._thread = threading.Thread(target=worker, daemon=True)
            self._thread.start()
            return {"success": True}

        except Exception as e:
            if self._busy.locked() and not (self._thread and self._thread.is_alive()):
                self._busy.release()
            return {"success": False, "error": str(e)}

    def cancel_compression(self):
        self._cancel_event.set()
        return True

    def shutdown(self):
        """Called when the window closes: cancel and give the worker time to clean up."""
        self._cancel_event.set()
        t = self._thread
        if t and t.is_alive():
            t.join(timeout=5)

    # ───────────── OS integration ─────────────

    def open_output_folder(self, target_path=""):
        """Reveal file in Explorer. No shell=True, no string interpolation -> no command injection."""
        try:
            if not isinstance(target_path, str) or not target_path:
                return False
            p = os.path.abspath(target_path)
            if os.path.exists(p):
                subprocess.Popen(["explorer", "/select,", p])
            elif os.path.isdir(os.path.dirname(p)):
                subprocess.Popen(["explorer", os.path.dirname(p)])
            return True
        except Exception as e:
            print("Error opening folder:", e, file=sys.stderr)
            return False

    def open_book_file(self, target_path=""):
        """Open ONLY a PDF that this app produced (os.startfile on arbitrary paths = code execution)."""
        try:
            if not isinstance(target_path, str) or not target_path:
                return False
            p = os.path.abspath(target_path)
            if (Path(p).suffix.lower() != ".pdf" or _norm(p) not in self._produced
                    or not os.path.isfile(p)):
                return False
            os.startfile(p)
            return True
        except Exception as e:
            print("Error opening book file:", e, file=sys.stderr)
            return False

    def _dispatch(self, function_name: str, data):
        if not self._window:
            return
        try:
            payload = json.dumps(data, ensure_ascii=False, default=str)
            payload = payload.replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
            script = f"if (typeof {function_name} === 'function') {{ {function_name}({payload}); }}"
            self._window.evaluate_js(script)
        except Exception as e:
            print(f"Error dispatching JS: {e}", file=sys.stderr)


def main():
    if sys.platform != "win32":
        _fatal("هذا البرنامج يعمل على Windows فقط.")
        return

    index_html = os.path.join(BASE_DIR, "ui", "index.html")
    if not os.path.isfile(index_html):
        _fatal(f"ملف الواجهة غير موجود:\n{index_html}")
        return

    api = UnifiedStudioAPI()
    window = webview.create_window(
        title="ZipNova Studio Pro | الاستوديو الشامل للكتب والملفات",
        url=index_html,
        js_api=api,
        width=740,
        height=880,
        min_size=(660, 760),
        background_color="#080C14",
    )
    api.set_window(window)
    window.events.closing += api.shutdown

    try:
        # Force WebView2 (Chromium). Without it pywebview silently falls back to the old IE engine
        # and the whole modern UI breaks.
        webview.start(gui="edgechromium", debug=False)
    except Exception as e:
        _fatal("تعذّر تشغيل الواجهة. تأكد من تثبيت Microsoft Edge WebView2 Runtime:\n"
               "https://developer.microsoft.com/microsoft-edge/webview2/\n\n"
               f"{type(e).__name__}: {e}")


if __name__ == "__main__":
    main()
