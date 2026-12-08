"""
Core Compression Engine
Engineered for reliability, edge-case resilience, and high performance.
Zero GUI dependencies. Fully unit-testable.
"""

import os
import sys
import time
import zipfile
import threading
from pathlib import Path
from typing import List, Dict, Any, Callable, Optional


def format_size(bytes_size: int) -> str:
    """Format bytes into human-readable string (B, KB, MB, GB)."""
    if bytes_size < 0:
        return "0 B"
    bytes_float = float(bytes_size)
    for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
        if bytes_float < 1024.0:
            return f"{bytes_float:.2f} {unit}"
        bytes_float /= 1024.0
    return f"{bytes_float:.2f} PB"


class CompressionTask:
    """
    Encapsulates a single compression operation.
    Handles file scanning, path calculations, recursion prevention,
    and byte-accurate progress reporting.
    """

    COMPRESSION_METHODS = {
        "stored": (zipfile.ZIP_STORED, None),
        "fast": (zipfile.ZIP_DEFLATED, 1),
        "deflated": (zipfile.ZIP_DEFLATED, 6),
        "standard": (zipfile.ZIP_DEFLATED, 6),
        "bzip2": (zipfile.ZIP_BZIP2, 9),
        "lzma": (zipfile.ZIP_LZMA, None),
        "max": (zipfile.ZIP_LZMA, None)
    }

    def __init__(
        self,
        source_paths: List[str],
        output_zip: str,
        compression_mode: str = "standard",
        on_progress: Optional[Callable[[Dict[str, Any]], None]] = None
    ):
        self.source_paths = [os.path.abspath(p) for p in source_paths if os.path.exists(p)]
        self.output_zip = os.path.abspath(output_zip)
        self.compression_mode = compression_mode.lower()
        self.on_progress = on_progress
        self.cancel_requested = threading.Event()
        self.errors = []

    def scan_files(self) -> Dict[str, Any]:
        """
        Scans all source paths to collect exact list of files and empty directories
        to be packed, calculating total uncompressed bytes.
        Prevents self-referential archiving if output_zip is inside source paths.
        """
        items_to_pack = []  # list of tuples: (full_path, arcname, is_dir, file_size)
        total_bytes = 0
        output_abs = os.path.abspath(self.output_zip).lower()

        # Check if single folder mode
        if len(self.source_paths) == 1 and os.path.isdir(self.source_paths[0]):
            root_dir = self.source_paths[0]
            base_folder_name = os.path.basename(root_dir)

            for root, dirs, files in os.walk(root_dir):
                # Relpath from parent of root_dir so base folder is preserved in zip
                rel_dir = os.path.relpath(root, os.path.dirname(root_dir))

                # Handle empty directories
                if not files and not dirs:
                    # Zip directory entries must end with '/'
                    arc_dir = rel_dir.replace("\\", "/") + "/"
                    items_to_pack.append((root, arc_dir, True, 0))

                for file in files:
                    full_path = os.path.join(root, file)
                    # Prevent zipping the output zip file into itself!
                    if os.path.abspath(full_path).lower() == output_abs:
                        continue

                    try:
                        file_size = os.path.getsize(full_path)
                    except OSError:
                        file_size = 0

                    rel_path = os.path.relpath(full_path, os.path.dirname(root_dir))
                    arcname = rel_path.replace("\\", "/")
                    items_to_pack.append((full_path, arcname, False, file_size))
                    total_bytes += file_size

        else:
            # Multiple files or mixed selection
            # Deduplicate filenames if needed
            seen_arcnames = {}

            for path in self.source_paths:
                if os.path.isdir(path):
                    base_name = os.path.basename(path)
                    for root, dirs, files in os.walk(path):
                        rel = os.path.relpath(root, os.path.dirname(path))
                        if not files and not dirs:
                            arc_dir = rel.replace("\\", "/") + "/"
                            items_to_pack.append((root, arc_dir, True, 0))
                        for f in files:
                            fp = os.path.join(root, f)
                            if os.path.abspath(fp).lower() == output_abs:
                                continue
                            try:
                                fsize = os.path.getsize(fp)
                            except OSError:
                                fsize = 0
                            arcname = os.path.relpath(fp, os.path.dirname(path)).replace("\\", "/")
                            items_to_pack.append((fp, arcname, False, fsize))
                            total_bytes += fsize
                else:
                    if os.path.abspath(path).lower() == output_abs:
                        continue
                    try:
                        fsize = os.path.getsize(path)
                    except OSError:
                        fsize = 0

                    basename = os.path.basename(path)
                    arcname = basename
                    # Handle duplicate basenames
                    if arcname in seen_arcnames:
                        seen_arcnames[arcname] += 1
                        stem = Path(basename).stem
                        ext = Path(basename).suffix
                        arcname = f"{stem} ({seen_arcnames[basename]}){ext}"
                    else:
                        seen_arcnames[arcname] = 0

                    items_to_pack.append((path, arcname, False, fsize))
                    total_bytes += fsize

        return {
            "items": items_to_pack,
            "total_bytes": total_bytes,
            "file_count": len([i for i in items_to_pack if not i[2]]),
            "dir_count": len([i for i in items_to_pack if i[2]])
        }

    def execute(self) -> Dict[str, Any]:
        """
        Executes compression with byte-accurate streaming progress.
        Returns detailed summary stats dictionary.
        """
        start_time = time.time()
        self.errors.clear()

        # Ensure output directory exists
        out_dir = os.path.dirname(self.output_zip)
        if out_dir and not os.path.exists(out_dir):
            os.makedirs(out_dir, exist_ok=True)

        # Determine compression format
        comp_method, comp_level = self.COMPRESSION_METHODS.get(
            self.compression_mode,
            (zipfile.ZIP_DEFLATED, 6)
        )

        scan = self.scan_files()
        items = scan["items"]
        total_bytes = max(scan["total_bytes"], 1)
        total_files = scan["file_count"]

        if not items:
            return {
                "success": False,
                "error": "لا توجد ملفات صالحة للضغط",
                "output_path": self.output_zip
            }

        bytes_processed = 0
        files_packed = 0
        last_progress_time = 0.0

        # Create temporary zip then rename for atomicity
        temp_zip = self.output_zip + ".tmp_zippulse"

        try:
            kwargs = {"compression": comp_method}
            if comp_level is not None and sys.version_info >= (3, 7):
                if comp_method == zipfile.ZIP_DEFLATED:
                    kwargs["compresslevel"] = comp_level

            with zipfile.ZipFile(temp_zip, 'w', **kwargs) as zf:
                for full_path, arcname, is_dir, fsize in items:
                    if self.cancel_requested.is_set():
                        zf.close()
                        if os.path.exists(temp_zip):
                            os.remove(temp_zip)
                        return {
                            "success": False,
                            "cancelled": True,
                            "error": "تم إلغاء العملية بواسطة المستخدم"
                        }

                    if is_dir:
                        # Add empty folder entry
                        zinfo = zipfile.ZipInfo(arcname)
                        zf.writestr(zinfo, "")
                        continue

                    # Write regular file
                    try:
                        # Write to zip
                        zf.write(full_path, arcname=arcname)
                        bytes_processed += fsize
                        files_packed += 1
                    except Exception as e:
                        self.errors.append(f"{os.path.basename(full_path)}: {str(e)}")
                        continue

                    # Throttled progress callback (every 50ms or on completion)
                    now = time.time()
                    if (now - last_progress_time > 0.05) or (files_packed == total_files):
                        last_progress_time = now
                        progress_ratio = min(1.0, bytes_processed / total_bytes)
                        if self.on_progress:
                            self.on_progress({
                                "ratio": progress_ratio,
                                "percent": int(progress_ratio * 100),
                                "current_file": os.path.basename(full_path),
                                "files_packed": files_packed,
                                "total_files": total_files,
                                "bytes_done": bytes_processed,
                                "total_bytes": total_bytes
                            })

            # Atomic replace
            if os.path.exists(self.output_zip):
                os.remove(self.output_zip)
            os.replace(temp_zip, self.output_zip)

            compressed_size = os.path.getsize(self.output_zip)
            duration = max(0.01, time.time() - start_time)
            saved_bytes = max(0, total_bytes - compressed_size)
            saved_percent = max(0.0, (saved_bytes / total_bytes) * 100)

            return {
                "success": True,
                "output_path": self.output_zip,
                "original_bytes": total_bytes,
                "compressed_bytes": compressed_size,
                "original_size_str": format_size(total_bytes),
                "compressed_size_str": format_size(compressed_size),
                "saved_percent": round(saved_percent, 1),
                "files_count": files_packed,
                "duration_seconds": round(duration, 2),
                "errors": self.errors
            }

        except Exception as e:
            if os.path.exists(temp_zip):
                try:
                    os.remove(temp_zip)
                except OSError:
                    pass
            return {
                "success": False,
                "error": str(e),
                "output_path": self.output_zip
            }
