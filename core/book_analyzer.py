"""
Book & Document Structural Analyzer.
Analyzes PDF internals to distinguish born-digital books from scanned raster books.
"""

import os
from pathlib import Path
from typing import Optional
import pymupdf
from .models import BookAnalysis, BookType


class BookAnalyzer:
    """Inspects documents to provide diagnostic insights and optimal preset recommendations."""

    @staticmethod
    def analyze_pdf(file_path: str) -> BookAnalysis:
        abs_path = os.path.abspath(file_path)
        file_name = os.path.basename(abs_path)
        file_size = os.path.getsize(abs_path)

        # Check extension
        ext = Path(abs_path).suffix.lower()
        if ext in ['.epub', '.cbz']:
            return BookAnalysis(
                file_path=abs_path,
                file_name=file_name,
                file_size_bytes=file_size,
                page_count=1,
                book_type=BookType.ARCHIVE,
                text_char_count=0,
                total_images_count=0,
                avg_image_dpi=0.0,
                has_bookmarks=False,
                is_encrypted=False,
                recommendation="أرشيف كتاب إلكتروني - سيتم ضغط الصور وحاويات البيانات داخله."
            )

        try:
            doc = pymupdf.open(abs_path)
        except Exception as e:
            return BookAnalysis(
                file_path=abs_path,
                file_name=file_name,
                file_size_bytes=file_size,
                page_count=0,
                book_type=BookType.GENERIC_DOCUMENT,
                text_char_count=0,
                total_images_count=0,
                avg_image_dpi=0.0,
                has_bookmarks=False,
                is_encrypted=False,
                recommendation=f"تعذر فتح المستند: {str(e)}"
            )

        if doc.is_encrypted:
            page_count = len(doc)
            doc.close()
            return BookAnalysis(
                file_path=abs_path,
                file_name=file_name,
                file_size_bytes=file_size,
                page_count=page_count,
                book_type=BookType.GENERIC_DOCUMENT,
                text_char_count=0,
                total_images_count=0,
                avg_image_dpi=0.0,
                has_bookmarks=False,
                is_encrypted=True,
                recommendation="المستند محمي بكلمة مرور. يجب إلغاء الحماية أولاً لضغطه."
            )

        page_count = len(doc)
        total_text_chars = 0
        total_images = 0
        pages_with_significant_text = 0
        pages_with_full_image = 0

        # Sample up to 20 pages across the book for instant high-speed analysis
        step = max(1, page_count // 20)
        sampled_pages = range(0, page_count, step)

        for pno in sampled_pages:
            page = doc[pno]
            text = page.get_text()
            char_len = len(text.strip())
            total_text_chars += char_len

            if char_len > 120:
                pages_with_significant_text += 1

            imgs = page.get_images()
            total_images += len(imgs)
            if len(imgs) >= 1:
                # Check if an image covers most of the page (typical scanned page)
                rect = page.rect
                page_area = rect.width * rect.height
                for img_info in imgs:
                    xref = img_info[0]
                    # Check dimensions
                    w = img_info[2]
                    h = img_info[3]
                    if w > 800 and h > 800:
                        pages_with_full_image += 1
                        break

        has_bookmarks = bool(doc.get_toc())
        doc.close()

        # Classification logic based on sampling statistics
        num_sampled = len(sampled_pages)
        text_ratio = pages_with_significant_text / max(1, num_sampled)
        scan_ratio = pages_with_full_image / max(1, num_sampled)

        if text_ratio > 0.65:
            book_type = BookType.DIGITAL_TEXT
            rec = "كتاب رقمي نصوصه متجهة قابلة للنسخ والبحث؛ سيتم الحفاظ على نقاء الخطوط 100% وضغط الصور المدمجة والجداول."
        elif scan_ratio > 0.60 or (text_ratio < 0.20 and total_images > 0):
            book_type = BookType.SCANNED_IMAGES
            rec = "كتاب ممسوح ضوئياً (صفحات مصورة)؛ سيتم تنقية الصور وإعادة تشفيرها مع إمكانية التحويل لتدرج رمادي لتقليل الحجم بشكل هائل."
        elif total_images > 0 and pages_with_significant_text > 0:
            book_type = BookType.HYBRID
            rec = "كتاب هجين (نصوص رقمية + صفحات مصورة)؛ سيتم معالجة كل صفحة بذكاء حسب نوعها."
        else:
            book_type = BookType.DIGITAL_TEXT
            rec = "كتاب رقمي عادي."

        return BookAnalysis(
            file_path=abs_path,
            file_name=file_name,
            file_size_bytes=file_size,
            page_count=page_count,
            book_type=book_type,
            text_char_count=total_text_chars * (page_count // max(1, num_sampled)),
            total_images_count=total_images * (page_count // max(1, num_sampled)),
            avg_image_dpi=150.0,
            has_bookmarks=has_bookmarks,
            is_encrypted=False,
            recommendation=rec
        )
