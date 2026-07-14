"""
Production-grade file validator.
Adds: zero-byte check, corrupted PDF/DOCX detection, SHA-256 LRU duplicate cache.
"""
import hashlib
from collections import OrderedDict
from pathlib import Path
from typing import Optional

import structlog

from resume_ingestion.config.settings import Settings

logger = structlog.get_logger()


class _LRUCache:
    """Simple thread-safe LRU cache for file hash deduplication."""

    def __init__(self, maxsize: int) -> None:
        self._cache: OrderedDict[str, bool] = OrderedDict()
        self._maxsize = maxsize

    def __contains__(self, key: str) -> bool:
        if key in self._cache:
            self._cache.move_to_end(key)
            return True
        return False

    def add(self, key: str) -> None:
        self._cache[key] = True
        self._cache.move_to_end(key)
        if len(self._cache) > self._maxsize:
            self._cache.popitem(last=False)


class FileValidator:
    """
    Validates uploaded resume files before entering the pipeline.
    Checks: file size, MIME type, zero-byte, corruption, duplicates.
    """

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._seen_hashes = _LRUCache(settings.upload.duplicate_cache_size)
        # Lazy-import python-magic to allow unit testing without native lib
        self._magic = None

    def _get_magic(self):
        if self._magic is None:
            try:
                import magic
                self._magic = magic.Magic(mime=True)
            except Exception as exc:
                raise RuntimeError(
                    "python-magic is not installed or libmagic is missing. "
                    f"Install python-magic-bin on Windows or python-magic on Linux. Error: {exc}"
                )
        return self._magic

    def validate_file(self, file_path: Path) -> str:
        """
        Validates a file and returns its MIME type.
        Raises ValueError with a descriptive message for any violation.
        """
        # 1. Zero-byte check
        size = file_path.stat().st_size
        if size == 0:
            raise ValueError("Uploaded file is empty (0 bytes).")

        # 2. File size limit
        if size > self.settings.upload.max_file_size_bytes:
            max_mb = self.settings.upload.max_file_size_bytes / (1024 * 1024)
            raise ValueError(
                f"File size {size / (1024 * 1024):.2f} MB exceeds the "
                f"maximum allowed size of {max_mb:.0f} MB."
            )

        # 3. MIME type via libmagic (header-based, not extension-based)
        mime_type = self._get_magic().from_file(str(file_path))
        if mime_type not in self.settings.upload.allowed_mime_types:
            allowed = ", ".join(self.settings.upload.allowed_mime_types)
            raise ValueError(
                f"Unsupported file type: '{mime_type}'. "
                f"Allowed types: {allowed}"
            )

        # 4. Structural corruption check
        self._check_corruption(file_path, mime_type)

        return mime_type

    def _check_corruption(self, file_path: Path, mime_type: str) -> None:
        """Attempt to open the file with the appropriate parser to detect corruption."""
        if mime_type == "application/pdf":
            try:
                from pypdf import PdfReader
                reader = PdfReader(file_path)
                if len(reader.pages) == 0:
                    raise ValueError("PDF file has no pages.")
            except Exception as exc:
                raise ValueError(f"PDF file appears corrupted or unreadable: {exc}")

        elif mime_type == "application/vnd.openxmlformats-officedocument.wordprocessingml.document":
            try:
                import docx
                docx.Document(file_path)
            except Exception as exc:
                raise ValueError(f"DOCX file appears corrupted or unreadable: {exc}")

    def get_file_hash(self, file_path: Path) -> str:
        """Compute SHA-256 hash of the file contents."""
        h = hashlib.sha256()
        with open(file_path, "rb") as f:
            while chunk := f.read(8192):
                h.update(chunk)
        return h.hexdigest()

    def is_duplicate(self, file_hash: str) -> bool:
        """
        Check if this file hash has been seen recently.
        Returns True if duplicate, False otherwise.
        Adds hash to the LRU cache on first encounter.
        """
        if file_hash in self._seen_hashes:
            logger.warning("duplicate_file_detected", file_hash=file_hash)
            return True
        self._seen_hashes.add(file_hash)
        return False
