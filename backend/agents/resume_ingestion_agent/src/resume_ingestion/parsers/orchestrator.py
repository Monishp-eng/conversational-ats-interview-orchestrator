import structlog
from pathlib import Path

from resume_ingestion.config.settings import Settings
from resume_ingestion.parsers.base import ParseResult
from resume_ingestion.parsers.docling_parser import DoclingParser
from resume_ingestion.parsers.pymupdf_parser import PyMuPdfParser
from resume_ingestion.parsers.docx_parser import DocxParser
from resume_ingestion.parsers.txt_parser import TxtParser
from resume_ingestion.ocr.ocr_detector import OcrDetector
from resume_ingestion.ocr.tesseract_ocr import TesseractOcr
from resume_ingestion.ocr.docling_ocr import DoclingOcr

logger = structlog.get_logger()

class ParserOrchestrator:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.ocr_detector = OcrDetector(min_chars_per_page=settings.parser.min_text_length)
        
        # Initialize parsers
        self.parsers = {
            "docling": DoclingParser(),
            "pymupdf": PyMuPdfParser(min_text_threshold=settings.parser.min_text_length),
            "docx": DocxParser(),
            "txt": TxtParser()
        }
        
        # Initialize OCR backends
        self.ocr_backends = {
            "tesseract": TesseractOcr(
                cmd=settings.ocr.tesseract_cmd,
                lang=settings.ocr.tesseract_lang,
                psm=settings.ocr.tesseract_psm,
                dpi=settings.ocr.images_dpi,
                timeout=settings.ocr.ocr_timeout_seconds
            ),
            "docling_ocr": DoclingOcr()
        }

    def parse(self, file_path: Path, mime_type: str) -> ParseResult:
        warnings = []
        
        try:
            if mime_type == "application/pdf":
                return self._parse_pdf(file_path, warnings)
            elif mime_type == "application/vnd.openxmlformats-officedocument.wordprocessingml.document":
                return self._parse_docx(file_path, warnings)
            elif mime_type == "text/plain":
                return self.parsers["txt"].parse(file_path, mime_type)
            elif mime_type in ["image/jpeg", "image/png"]:
                return self._run_ocr_fallback(file_path, warnings)
            else:
                warnings.append(f"Unsupported MIME type: {mime_type}")
                return ParseResult(text="", parser_name="unknown", confidence=0.0, warnings=warnings)
        except Exception as e:
            logger.error("orchestrator_failed", error=str(e), file_path=str(file_path))
            warnings.append(f"Orchestrator failed: {str(e)}")
            return ParseResult(text="", parser_name="error", confidence=0.0, warnings=warnings)

    def _parse_pdf(self, file_path: Path, warnings: list[str]) -> ParseResult:
        for parser_name in self.settings.parser.parser_order:
            if parser_name == "pymupdf":
                if self.settings.parser.pymupdf_enabled and self.parsers["pymupdf"].is_available():
                    logger.info("attempting_parse", parser="pymupdf", file=str(file_path))
                    result = self.parsers["pymupdf"].parse(file_path, "application/pdf")
                    if result.confidence >= self.settings.parser.min_text_confidence and not self.ocr_detector.needs_ocr(result):
                        return result
                    warnings.append("pymupdf confidence low or OCR required, falling back")
            elif parser_name == "docling":
                if self.settings.parser.docling_enabled and self.parsers["docling"].is_available():
                    logger.info("attempting_parse", parser="docling", file=str(file_path))
                    result = self.parsers["docling"].parse(file_path, "application/pdf")
                    if result.confidence >= self.settings.parser.min_text_confidence:
                        return result
                    warnings.append("Docling confidence too low, falling back")
            elif parser_name == "ocr":
                ocr_result = self._run_ocr_fallback(file_path, warnings)
                if ocr_result.text.strip():
                    return ocr_result
                warnings.append("OCR fallback failed or empty text")
        
        warnings.append("All parsers in fallback sequence failed")
        return ParseResult(text="", parser_name="unknown", confidence=0.0, warnings=warnings)

    def _parse_docx(self, file_path: Path, warnings: list[str]) -> ParseResult:
        if self.parsers["docx"].is_available():
            return self.parsers["docx"].parse(file_path, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")
        
        # Fallback to docling
        if self.settings.parser.docling_enabled and self.parsers["docling"].is_available():
            warnings.append("python-docx not available, falling back to docling")
            return self.parsers["docling"].parse(file_path, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")
            
        warnings.append("No suitable DOCX parser available")
        return ParseResult(text="", parser_name="unknown", confidence=0.0, warnings=warnings)

    def _run_ocr_fallback(self, file_path: Path, warnings: list[str]) -> ParseResult:
        if not self.settings.ocr.enabled:
            warnings.append("OCR required but disabled in settings")
            return ParseResult(text="", parser_name="unknown", confidence=0.0, warnings=warnings)
            
        logger.info("attempting_ocr_fallback", file=str(file_path))
        
        # Try Tesseract
        tesseract = self.ocr_backends["tesseract"]
        if tesseract.is_available():
            ocr_result = tesseract.extract(file_path)
            if ocr_result.text.strip():
                from resume_ingestion.parsers.base import PageContent
                pages = [PageContent(page_number=i+1, text=p, ocr_applied=True) for i, p in enumerate(ocr_result.pages)]
                return ParseResult(
                    text=ocr_result.text,
                    pages=pages,
                    parser_name="ocr_fallback",
                    confidence=ocr_result.confidence,
                    ocr_used=True,
                    ocr_engine=tesseract.name,
                    page_count=len(pages),
                    warnings=warnings + ocr_result.warnings
                )
                
        # Try Docling OCR
        docling_ocr = self.ocr_backends["docling_ocr"]
        if docling_ocr.is_available():
            warnings.append("Tesseract unavailable/failed, using docling_ocr")
            ocr_result = docling_ocr.extract(file_path)
            if ocr_result.text.strip():
                from resume_ingestion.parsers.base import PageContent
                pages = [PageContent(page_number=i+1, text=p, ocr_applied=True) for i, p in enumerate(ocr_result.pages)]
                return ParseResult(
                    text=ocr_result.text,
                    pages=pages,
                    parser_name="ocr_fallback",
                    confidence=ocr_result.confidence,
                    ocr_used=True,
                    ocr_engine=docling_ocr.name,
                    page_count=len(pages),
                    warnings=warnings + ocr_result.warnings
                )
                
        warnings.append("All OCR backends failed or unavailable")
        return ParseResult(text="", parser_name="unknown", confidence=0.0, warnings=warnings)
