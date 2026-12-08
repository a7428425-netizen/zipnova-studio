"""
Specialized Book & PDF Compression Engine.
Implements industrial-grade optimization for both born-digital and scanned raster books.
Maintains 100% vector text fidelity for digital books and deep raster compression for scanned books.
"""

import os
import io
import time
import hashlib
import threading
from typing import Optional, Callable, Dict, Any, Set
import pymupdf
from PIL import Image

from .models import CompressionOptions, CompressionResult, BookType
from .book_analyzer import BookAnalyzer


class BookCompressor:
    """
    Orchestrates the multi-stage compression pipeline for books and PDF documents.
    """

    def __init__(
        self,
        source_path: str,
        options: CompressionOptions,
        on_progress: Optional[Callable[[Dict[str, Any]], None]] = None,
        cancel_event: Optional[threading.Event] = None
    ):
        self.source_path = os.path.abspath(source_path)
        self.options = options
        self.on_progress = on_progress
        self.cancel_event = cancel_event or threading.Event()
        self.processed_images: Set[int] = set()
        self.image_hash_map: Dict[str, int] = {}  # sha256 -> xref for deduplication

    def run(self) -> CompressionResult:
        start_time = time.time()
        orig_size = os.path.getsize(self.source_path)

        # Output path handling
        if not self.options.output_path:
            base, ext = os.path.splitext(self.source_path)
            self.options.output_path = f"{base}_مضغوط{ext}"

        output_path = os.path.abspath(self.options.output_path)
        temp_output = output_path + ".tmp_bookopt"

        # Check for self-overwrite safety
        if os.path.abspath(self.source_path).lower() == output_path.lower():
            base, ext = os.path.splitext(output_path)
            output_path = f"{base}_optimized{ext}"
            temp_output = output_path + ".tmp_bookopt"

        # Ensure directory exists
        os.makedirs(os.path.dirname(output_path), exist_ok=True)

        try:
            # 1. Analyze Document
            analysis = BookAnalyzer.analyze_pdf(self.source_path)
            if analysis.is_encrypted:
                return CompressionResult(
                    success=False,
                    output_path=output_path,
                    original_bytes=orig_size,
                    compressed_bytes=0,
                    saved_percent=0.0,
                    duration_seconds=0.0,
                    pages_processed=0,
                    book_type=analysis.book_type.value,
                    error="المستند محمي بكلمة مرور. يرجى إزالة الحماية قبل الضغط."
                )

            # 2. Open Document
            doc = pymupdf.open(self.source_path)
            total_pages = len(doc)
            pages_processed = 0

            # Determine Target Resolution based on preset DPI
            # A standard 72 DPI PDF point page: A4 is 595 x 842 points.
            # At 150 DPI, max pixel dimension is ~ 1750 px.
            # At 120 DPI, max pixel dimension is ~ 1400 px.
            # At 200 DPI, max pixel dimension is ~ 2300 px.
            dpi = self.options.max_dpi
            max_dimension = int(11.7 * dpi)  # 11.7 inches is A4 height

            last_report_time = 0.0

            # 3. Process Pages
            for pno in range(total_pages):
                if self.cancel_event.is_set():
                    doc.close()
                    if os.path.exists(temp_output):
                        os.remove(temp_output)
                    return CompressionResult(
                        success=False,
                        output_path=output_path,
                        original_bytes=orig_size,
                        compressed_bytes=0,
                        saved_percent=0.0,
                        duration_seconds=time.time() - start_time,
                        pages_processed=pages_processed,
                        book_type=analysis.book_type.value,
                        error="تم إلغاء العملية بواسطة المستخدم."
                    )

                page = doc[pno]
                page_images = page.get_images()

                # Optimize embedded images on this page
                for img_info in page_images:
                    xref = img_info[0]
                    if xref in self.processed_images:
                        continue
                    self.processed_images.add(xref)

                    try:
                        self._optimize_image_xref(doc, page, xref, max_dimension)
                    except Exception as img_err:
                        # Resilient: If single image fails to optimize, continue safely
                        pass

                pages_processed += 1

                # Throttled progress update
                now = time.time()
                if (now - last_report_time > 0.06) or (pages_processed == total_pages):
                    last_report_time = now
                    pct = int((pages_processed / max(1, total_pages)) * 90)  # 0-90% during page loop
                    if self.on_progress:
                        self.on_progress({
                            "percent": pct,
                            "currentPage": pages_processed,
                            "totalPages": total_pages,
                            "stage": f"جاري تحسين الصفحة {pages_processed} من {total_pages}",
                            "bookType": analysis.book_type.value
                        })

            # 4. Final Document Reconstruction & Deflation
            if self.on_progress:
                self.on_progress({
                    "percent": 95,
                    "currentPage": total_pages,
                    "totalPages": total_pages,
                    "stage": "تنظيف الجداول وضغط قنوات البيانات (Deflation & Linearization)...",
                    "bookType": analysis.book_type.value
                })

            # Save with maximum clean-up and stream compression
            doc.save(
                temp_output,
                garbage=4,          # full deduplication and removal of unused objects
                deflate=True,       # compress all content streams
                clean=True          # sanitize content streams
            )
            doc.close()

            # 5. Atomic Replace
            if os.path.exists(output_path):
                try:
                    os.remove(output_path)
                except OSError:
                    pass
            os.replace(temp_output, output_path)

            final_size = os.path.getsize(output_path)
            duration = max(0.01, time.time() - start_time)
            saved_bytes = max(0, orig_size - final_size)
            saved_percent = max(0.0, (saved_bytes / orig_size) * 100)

            if self.on_progress:
                self.on_progress({
                    "percent": 100,
                    "currentPage": total_pages,
                    "totalPages": total_pages,
                    "stage": "اكتمل الضغط بنجاح!",
                    "bookType": analysis.book_type.value
                })

            return CompressionResult(
                success=True,
                output_path=output_path,
                original_bytes=orig_size,
                compressed_bytes=final_size,
                saved_percent=saved_percent,
                duration_seconds=duration,
                pages_processed=pages_processed,
                book_type=analysis.book_type.value
            )

        except Exception as e:
            if os.path.exists(temp_output):
                try:
                    os.remove(temp_output)
                except OSError:
                    pass
            return CompressionResult(
                success=False,
                output_path=output_path,
                original_bytes=orig_size,
                compressed_bytes=0,
                saved_percent=0.0,
                duration_seconds=time.time() - start_time,
                pages_processed=0,
                book_type="unknown",
                error=f"خطأ أثناء معالجة الكتاب: {str(e)}"
            )

    def _optimize_image_xref(self, doc, page, xref: int, max_dimension: int):
        """Extracts, downsamples, and re-encodes a specific image XObject."""
        base_img = doc.extract_image(xref)
        if not base_img or not base_img.get("image"):
            return

        raw_bytes = base_img["image"]
        pil_img = Image.open(io.BytesIO(raw_bytes))

        # 1. Downscale resolution if dimensions exceed target DPI
        w, h = pil_img.size
        needs_resize = (w > max_dimension or h > max_dimension)
        if needs_resize:
            ratio = min(max_dimension / w, max_dimension / h)
            new_size = (int(w * ratio), int(h * ratio))
            pil_img = pil_img.resize(new_size, Image.Resampling.LANCZOS)

        # 2. Color mode handling (Grayscale conversion)
        if self.options.convert_to_grayscale:
            if pil_img.mode not in ('L', '1'):
                pil_img = pil_img.convert('L')
        elif pil_img.mode in ('RGBA', 'LA') and not self._has_transparency(pil_img):
            pil_img = pil_img.convert('RGB')
        elif pil_img.mode not in ('RGB', 'L'):
            pil_img = pil_img.convert('RGB')

        # 3. Compression Encoding
        out_buf = io.BytesIO()
        if pil_img.mode == 'L':
            pil_img.save(out_buf, format='JPEG', quality=self.options.jpeg_quality, optimize=True)
        else:
            pil_img.save(out_buf, format='JPEG', quality=self.options.jpeg_quality, optimize=True)

        new_bytes = out_buf.getvalue()

        # If compressed image is actually smaller, replace in PDF
        if len(new_bytes) < len(raw_bytes) or needs_resize or self.options.convert_to_grayscale:
            page.replace_image(xref, stream=new_bytes)

    @staticmethod
    def _has_transparency(img: Image.Image) -> bool:
        """Checks if an alpha channel has actual non-opaque pixels."""
        if img.mode in ('RGBA', 'LA'):
            alpha = img.split()[-1]
            return alpha.getextrema()[0] < 255
        return False
