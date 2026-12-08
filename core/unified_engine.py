"""
Unified Compression Router & Dispatcher.
Automatically routes input to either the specialized Book/PDF Compressor
or the Archive/Directory Compressor based on document classification.
"""

import os
from pathlib import Path
from typing import List, Dict, Any, Optional, Callable
import threading

from .models import CompressionOptions, CompressionResult, BookType
from .book_analyzer import BookAnalyzer
from .book_compressor import BookCompressor
from .compressor import CompressionTask


class UnifiedEngine:
    """
    Central facade for all document and book compression operations.
    """

    @staticmethod
    def analyze(file_path: str) -> Dict[str, Any]:
        """Inspects target file to provide pre-flight analytics for the UI."""
        if not os.path.exists(file_path):
            return {"error": "الملف غير موجود"}

        ext = Path(file_path).suffix.lower()
        if ext == '.pdf':
            analysis = BookAnalyzer.analyze_pdf(file_path)
            return analysis.to_dict()
        elif os.path.isdir(file_path):
            total_size = sum(
                os.path.getsize(os.path.join(r, f))
                for r, _, fnames in os.walk(file_path)
                for f in fnames
                if os.path.exists(os.path.join(r, f))
            )
            return {
                "filePath": file_path,
                "fileName": os.path.basename(file_path),
                "fileSizeBytes": total_size,
                "fileSizeStr": BookCompressor._has_transparency.__name__,  # placeholder
                "pageCount": 0,
                "bookType": "folder",
                "bookTypeLabel": "مجلد ملفات",
                "recommendation": "مجلد كامل؛ سيتم ضغطه وحفظ هيكل المجلدات."
            }
        else:
            return {
                "filePath": file_path,
                "fileName": os.path.basename(file_path),
                "fileSizeBytes": os.path.getsize(file_path),
                "bookType": "generic",
                "bookTypeLabel": "ملف مستند عام",
                "recommendation": "مستند عادي؛ سيتم ضغطه بأعلى كفاءة."
            }

    @staticmethod
    def compress(
        source_paths: List[str],
        output_path: str,
        preset: str = "balanced",
        grayscale: bool = False,
        on_progress: Optional[Callable[[Dict[str, Any]], None]] = None,
        cancel_event: Optional[threading.Event] = None
    ) -> Dict[str, Any]:
        if not source_paths:
            return {"success": False, "error": "لم يتم اختيار أي ملف"}

        # If single PDF book: use specialized BookCompressor
        if len(source_paths) == 1 and Path(source_paths[0]).suffix.lower() == '.pdf':
            options = CompressionOptions.from_preset(
                preset_name=preset,
                grayscale=grayscale,
                output_path=output_path
            )
            compressor = BookCompressor(
                source_path=source_paths[0],
                options=options,
                on_progress=on_progress,
                cancel_event=cancel_event
            )
            result = compressor.run()
            return result.to_dict()

        else:
            # Fallback to general file/folder compressor
            def general_prog(pdata):
                if on_progress:
                    on_progress({
                        "percent": pdata["percent"],
                        "currentPage": pdata["files_packed"],
                        "totalPages": pdata["total_files"],
                        "stage": f"جاري ضغط ({pdata['files_packed']}/{pdata['total_files']}): {pdata['current_file']}",
                        "bookType": "archive"
                    })

            task = CompressionTask(
                source_paths=source_paths,
                output_zip=output_path,
                compression_mode="standard" if "bal" in preset else "lzma",
                on_progress=general_prog
            )
            res = task.execute()
            return {
                "success": res["success"],
                "outputPath": res.get("output_path", output_path),
                "originalBytes": res.get("original_bytes", 0),
                "compressedBytes": res.get("compressed_bytes", 0),
                "originalSizeStr": res.get("original_size_str", "0 B"),
                "compressedSizeStr": res.get("compressed_size_str", "0 B"),
                "savedPercent": res.get("saved_percent", 0.0),
                "durationSeconds": res.get("duration_seconds", 0.0),
                "pagesProcessed": res.get("files_count", 0),
                "bookType": "archive",
                "error": res.get("error")
            }
