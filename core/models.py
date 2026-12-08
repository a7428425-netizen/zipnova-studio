"""
Domain Data Models & Specifications for Book Compression.
Engineered following Clean Architecture and Domain-Driven Design (DDD).
"""

from enum import Enum
from dataclasses import dataclass, field
from typing import List, Optional, Dict, Any


class BookType(Enum):
    DIGITAL_TEXT = "digital_text"       # Born-digital PDF with vector text & fonts
    SCANNED_IMAGES = "scanned_images"   # Pure raster scanned book (pages are photos)
    HYBRID = "hybrid"                   # Mix of vector text and full-page scans
    GENERIC_DOCUMENT = "generic"        # General multi-file / generic document
    ARCHIVE = "archive"                 # EPUB, CBZ, or Zip archive


class CompressionPreset(Enum):
    BALANCED = "balanced"       # ~150 DPI, Q=72, perfect for phone/tablet reading
    MAX_SAVING = "max_saving"   # ~120 DPI, Q=55, aggressive reduction for sharing
    HIGH_QUALITY = "high_qual"  # ~200 DPI, Q=85, preserves crisp details
    CUSTOM = "custom"           # Custom user-defined parameters


@dataclass
class BookAnalysis:
    """Detailed structural inspection results of a document."""
    file_path: str
    file_name: str
    file_size_bytes: int
    page_count: int
    book_type: BookType
    text_char_count: int
    total_images_count: int
    avg_image_dpi: float
    has_bookmarks: bool
    is_encrypted: bool
    recommendation: str

    @property
    def file_size_str(self) -> str:
        b = float(self.file_size_bytes)
        for unit in ['B', 'KB', 'MB', 'GB']:
            if b < 1024.0:
                return f"{b:.2f} {unit}"
            b /= 1024.0
        return f"{b:.2f} TB"

    def to_dict(self) -> Dict[str, Any]:
        type_labels = {
            BookType.DIGITAL_TEXT: "كتاب رقمي (نصوص متجهة قابلة للنسخ)",
            BookType.SCANNED_IMAGES: "كتاب ممسوح ضوئياً (صفحات مصورة)",
            BookType.HYBRID: "كتاب هجين (نصوص + صور)",
            BookType.GENERIC_DOCUMENT: "مستند عام",
            BookType.ARCHIVE: "أرشيف كتاب (EPUB/CBZ)"
        }
        return {
            "filePath": self.file_path,
            "fileName": self.file_name,
            "fileSizeBytes": self.file_size_bytes,
            "fileSizeStr": self.file_size_str,
            "pageCount": self.page_count,
            "bookType": self.book_type.value,
            "bookTypeLabel": type_labels.get(self.book_type, "مستند"),
            "textCharCount": self.text_char_count,
            "totalImagesCount": self.total_images_count,
            "hasBookmarks": self.has_bookmarks,
            "isEncrypted": self.is_encrypted,
            "recommendation": self.recommendation
        }


@dataclass
class CompressionOptions:
    """Execution parameters for book compression."""
    preset: CompressionPreset = CompressionPreset.BALANCED
    max_dpi: int = 150
    jpeg_quality: int = 70
    convert_to_grayscale: bool = False
    clean_streams: bool = True
    deduplicate_images: bool = True
    preserve_bookmarks: bool = True
    output_path: str = ""

    @classmethod
    def from_preset(cls, preset_name: str, grayscale: bool = False, output_path: str = "") -> "CompressionOptions":
        p = preset_name.lower()
        if "max" in p or "أقصى" in p:
            return cls(
                preset=CompressionPreset.MAX_SAVING,
                max_dpi=120,
                jpeg_quality=55,
                convert_to_grayscale=grayscale,
                clean_streams=True,
                deduplicate_images=True,
                output_path=output_path
            )
        elif "high" in p or "عالية" in p:
            return cls(
                preset=CompressionPreset.HIGH_QUALITY,
                max_dpi=200,
                jpeg_quality=85,
                convert_to_grayscale=grayscale,
                clean_streams=True,
                deduplicate_images=True,
                output_path=output_path
            )
        else:
            return cls(
                preset=CompressionPreset.BALANCED,
                max_dpi=150,
                jpeg_quality=70,
                convert_to_grayscale=grayscale,
                clean_streams=True,
                deduplicate_images=True,
                output_path=output_path
            )


@dataclass
class CompressionResult:
    """Summary of the completed compression operation."""
    success: bool
    output_path: str
    original_bytes: int
    compressed_bytes: int
    saved_percent: float
    duration_seconds: float
    pages_processed: int
    book_type: str
    error: Optional[str] = None
    warnings: List[str] = field(default_factory=list)

    @property
    def original_size_str(self) -> str:
        return self._format(self.original_bytes)

    @property
    def compressed_size_str(self) -> str:
        return self._format(self.compressed_bytes)

    @staticmethod
    def _format(b_val: int) -> str:
        b = float(b_val)
        for unit in ['B', 'KB', 'MB', 'GB']:
            if b < 1024.0:
                return f"{b:.2f} {unit}"
            b /= 1024.0
        return f"{b:.2f} TB"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "success": self.success,
            "outputPath": self.output_path,
            "originalBytes": self.original_bytes,
            "compressedBytes": self.compressed_bytes,
            "originalSizeStr": self.original_size_str,
            "compressedSizeStr": self.compressed_size_str,
            "savedPercent": round(self.saved_percent, 1),
            "durationSeconds": round(self.duration_seconds, 2),
            "pagesProcessed": self.pages_processed,
            "bookType": self.book_type,
            "error": self.error,
            "warnings": self.warnings
        }
