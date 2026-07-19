import pytest
from unittest.mock import MagicMock, patch
from pathlib import Path

from resume_ingestion.ocr.ocr_detector import OcrDetector
from resume_ingestion.ocr.tesseract_ocr import TesseractOcr
from resume_ingestion.parsers.base import ParseResult, PageContent


class TestOcrDetector:
    def test_needs_ocr_for_empty_text(self):
        detector = OcrDetector(min_chars_per_page=50)
        res = ParseResult(
            text="",
            pages=[PageContent(page_number=1, text="")],
            parser_name="pymupdf",
            confidence=0.0
        )
        assert detector.needs_ocr(res) is True

    def test_does_not_need_ocr_for_sufficient_text(self):
        detector = OcrDetector(min_chars_per_page=50)
        text = "This is a clean text resume with plenty of characters to avoid triggering OCR unnecessarily."
        res = ParseResult(
            text=text,
            pages=[PageContent(page_number=1, text=text)],
            parser_name="pymupdf",
            confidence=1.0
        )
        assert detector.needs_ocr(res) is False

    def test_needs_ocr_for_low_printable_ratio(self):
        detector = OcrDetector(min_chars_per_page=10)
        garbled_text = "\x00\x01\x02\x03\x04\x05\x06\x07\x08\x09\x0a\x0b"
        res = ParseResult(
            text=garbled_text,
            pages=[PageContent(page_number=1, text=garbled_text)],
            parser_name="pymupdf",
            confidence=0.5
        )
        assert detector.needs_ocr(res) is True


class TestTesseractOcr:
    def test_is_available_returns_bool(self):
        ocr = TesseractOcr()
        avail = ocr.is_available()
        assert isinstance(avail, bool)

    def test_mocked_image_to_string_timeout_handled(self, tmp_path):
        ocr = TesseractOcr(timeout=1)
        img_file = tmp_path / "test.png"
        
        # Create a dummy PNG image file
        from PIL import Image
        img = Image.new('RGB', (100, 100), color='white')
        img.save(img_file)

        mock_pytesseract = MagicMock()
        mock_pytesseract.image_to_string.side_effect = RuntimeError("Tesseract process timed out after 1 seconds")

        with patch.dict("sys.modules", {"pytesseract": mock_pytesseract}):
            res = ocr.extract(img_file)
            assert res.confidence == 0.0
            assert len(res.warnings) > 0
            assert "Tesseract OCR failed" in res.warnings[0]
