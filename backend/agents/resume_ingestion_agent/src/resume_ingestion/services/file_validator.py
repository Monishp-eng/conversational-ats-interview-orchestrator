"""
Production-grade file validator.
Adds: zero-byte check, corrupted PDF/DOCX detection, SHA-256 LRU duplicate cache.
Now supports JPEG and PNG validation using Pillow, extension validation, magic bytes verification, and PDF password detection.
"""
from __future__ import annotations

import hashlib
from collections import OrderedDict
from pathlib import Path
from typing import Optional
from PIL import Image
import pymupdf
import structlog
from resume_ingestion.config.settings import Settings

logger = structlog.get_logger()


class FileValidationError(ValueError):
    """Exception raised when file validation fails with structured context."""
    def __init__(
        self,
        code: str,
        description: str,
        recommended_action: str,
        severity: str = "CRITICAL",
        retryable: bool = False
    ) -> None:
        self.code = code
        self.description = description
        self.recommended_action = recommended_action
        self.severity = severity
        self.retryable = retryable
        super().__init__(description)


class _LRUCache:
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
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._seen_hashes = _LRUCache(settings.upload.duplicate_cache_size)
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
        # 1. Zero-byte check (empty file)
        try:
            size = file_path.stat().st_size
        except Exception as e:
            raise FileValidationError(
                code="CORRUPTED_FILE",
                description=f"Unable to access file properties: {str(e)}",
                recommended_action="Please check if the file exists and is accessible."
            )

        if size == 0:
            raise FileValidationError(
                code="EMPTY_RESUME",
                description="Uploaded file is empty (0 bytes).",
                recommended_action="Please upload a valid document containing text or images."
            )

        # 2. File size limit
        if size > self.settings.upload.max_file_size_bytes:
            max_mb = self.settings.upload.max_file_size_bytes / (1024 * 1024)
            actual_mb = size / (1024 * 1024)
            raise FileValidationError(
                code="MAX_SIZE_LIMIT_EXCEEDED",
                description=f"File size {actual_mb:.2f} MB exceeds the maximum allowed size of {max_mb:.0f} MB.",
                recommended_action="Please compress the document or upload a smaller file."
            )

        # 3. MIME type via libmagic (header-based verification)
        try:
            mime_type = self._get_magic().from_file(str(file_path))
        except Exception as e:
            raise FileValidationError(
                code="CORRUPTED_FILE",
                description=f"Failed to identify file MIME type: {str(e)}",
                recommended_action="Please save the document as a clean standard PDF or image and upload again."
            )

        if mime_type not in self.settings.upload.allowed_mime_types:
            allowed = ", ".join(self.settings.upload.allowed_mime_types)
            raise FileValidationError(
                code="UNSUPPORTED_FORMAT",
                description=f"Unsupported file type: '{mime_type}'. Allowed types: {allowed}",
                recommended_action="Please upload a valid PDF, JPEG, or PNG."
            )

        # 4. Verify Magic Bytes (File Signature)
        self._verify_file_signature(file_path, mime_type)

        # 5. Extension Mismatch
        self._verify_extension(file_path, mime_type)

        # 6. Structural corruption, encryption, and page limits checks
        self._check_corruption_and_encryption(file_path, mime_type)

        return mime_type

    def _verify_file_signature(self, file_path: Path, mime_type: str) -> None:
        try:
            with open(file_path, "rb") as f:
                header = f.read(8)
        except Exception as e:
            raise FileValidationError(
                code="CORRUPTED_FILE",
                description=f"Unable to read file signature: {str(e)}",
                recommended_action="Please ensure the file is not locked or corrupted."
            )

        ext = file_path.suffix.lower()
        signatures = {
            ".pdf": b"%PDF",
            ".jpg": b"\xff\xd8",
            ".jpeg": b"\xff\xd8",
            ".png": b"\x89PNG\r\n",
        }

        # Validate that if the extension is known, its header matches the expected bytes
        if ext in signatures:
            sig = signatures[ext]
            if not header.startswith(sig):
                raise FileValidationError(
                    code="SIGNATURE_MISMATCH",
                    description=f"File signature (magic bytes) does not match the extension: '{ext}'.",
                    recommended_action="Please ensure the file has a correct extension matching its content type."
                )

    def _verify_extension(self, file_path: Path, mime_type: str) -> None:
        ext = file_path.suffix.lower()
        mapping = {
            ".pdf": "application/pdf",
            ".jpg": "image/jpeg",
            ".jpeg": "image/jpeg",
            ".png": "image/png",
        }
        if ext in mapping and mapping[ext] != mime_type:
            raise FileValidationError(
                code="EXTENSION_MISMATCH",
                description=f"Extension and MIME type mismatch. Extension '{ext}' is not valid for MIME type '{mime_type}'.",
                recommended_action="Please rename the file extension to match the true document format."
            )

    def _check_corruption_and_encryption(self, file_path: Path, mime_type: str) -> None:
        if mime_type == "application/pdf":
            try:
                doc = pymupdf.open(file_path)
                if doc.is_encrypted:
                    raise FileValidationError(
                        code="UNREADABLE_PDF",
                        description="PDF file is password-protected or encrypted.",
                        recommended_action="Please remove password protection from the PDF and upload again."
                    )
                page_count = len(doc)
                if page_count == 0:
                    raise FileValidationError(
                        code="EMPTY_RESUME",
                        description="PDF file has 0 pages.",
                        recommended_action="Please ensure the PDF contains valid pages."
                    )
                # Max page count check
                if page_count > self.settings.upload.max_page_count:
                    raise FileValidationError(
                        code="MAX_PAGE_LIMIT_EXCEEDED",
                        description=f"PDF page count ({page_count}) exceeds the maximum allowed limit of {self.settings.upload.max_page_count} pages.",
                        recommended_action="Please upload a shorter resume under the page limit."
                    )
                doc.close()
            except FileValidationError:
                raise
            except pymupdf.PasswordError:
                raise FileValidationError(
                    code="UNREADABLE_PDF",
                    description="PDF file is password-protected or encrypted.",
                    recommended_action="Please remove password protection from the PDF and upload again."
                )
            except Exception as exc:
                if "password" in str(exc).lower():
                    raise FileValidationError(
                        code="UNREADABLE_PDF",
                        description="PDF file is password-protected or encrypted.",
                        recommended_action="Please remove password protection from the PDF and upload again."
                    )
                raise FileValidationError(
                    code="CORRUPTED_FILE",
                    description=f"PDF file appears corrupted or unreadable: {str(exc)}",
                    recommended_action="Please save the PDF file again and ensure it is valid."
                )



        elif mime_type in ["image/jpeg", "image/png"]:
            try:
                with Image.open(file_path) as img:
                    img.verify()
            except Exception as exc:
                raise FileValidationError(
                    code="CORRUPTED_FILE",
                    description=f"Image file header check failed or image is corrupted: {str(exc)}",
                    recommended_action="Please ensure the image file is valid and uncorrupted."
                )

            # Re-open for actual processing and dimension checks
            try:
                with Image.open(file_path) as img:
                    w, h = img.size
                    # Lower resolution limit
                    if w < self.settings.upload.min_image_dimension or h < self.settings.upload.min_image_dimension:
                        raise FileValidationError(
                            code="LOW_RESOLUTION",
                            description=f"Image resolution is too low ({w}x{h}). Minimum size required is {self.settings.upload.min_image_dimension}x{self.settings.upload.min_image_dimension} pixels.",
                            recommended_action="Please upload a higher-resolution scan of the resume."
                        )
                    # Upper resolution limit (Do-S safety)
                    if w > self.settings.upload.max_image_dimension or h > self.settings.upload.max_image_dimension:
                        raise FileValidationError(
                            code="INVALID_DIMENSIONS",
                            description=f"Image dimensions ({w}x{h}) are too large. Maximum size allowed is {self.settings.upload.max_image_dimension}x{self.settings.upload.max_image_dimension} pixels.",
                            recommended_action="Please scale down the image dimensions and upload again."
                        )
            except FileValidationError:
                raise
            except Exception as exc:
                raise FileValidationError(
                    code="CORRUPTED_FILE",
                    description=f"Image file appears corrupted or unreadable: {str(exc)}",
                    recommended_action="Please save the image again and upload."
                )

    def get_file_hash(self, file_path: Path) -> str:
        h = hashlib.sha256()
        with open(file_path, "rb") as f:
            while chunk := f.read(8192):
                h.update(chunk)
        return h.hexdigest()

    def is_duplicate(self, file_hash: str) -> bool:
        if file_hash in self._seen_hashes:
            logger.warning("duplicate_file_detected", file_hash=file_hash)
            return True
        self._seen_hashes.add(file_hash)
        return False
