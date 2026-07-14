"""
PyMuPDF Parser.
Fast, high-fidelity PDF parsing with layout awareness.
This is the primary parser in the pipeline.
"""
from __future__ import annotations

import fitz  # PyMuPDF
import structlog
from pathlib import Path
from typing import Optional

from resume_ingestion.parsers.base import BaseParser, ParseResult, PageContent

logger = structlog.get_logger()

class PyMuPdfParser(BaseParser):
    def __init__(self, min_text_threshold: int = 50):
        super().__init__()
        self.min_text_threshold = min_text_threshold

    @property
    def name(self) -> str:
        return "pymupdf"

    def is_available(self) -> bool:
        return True

    def supports(self, mime_type: str) -> bool:
        return mime_type == "application/pdf"

    def parse(self, file_path: Path, mime_type: str) -> ParseResult:
        warnings = []
        pages = []
        overall_text = []
        
        try:
            doc = fitz.open(file_path)
            total_pages = len(doc)
            
            for page_num in range(total_pages):
                page = doc.load_page(page_num)
                # extract text keeping physical layout (blocks) intact
                text = page.get_text("text")
                if text:
                    text = text.strip()
                    pages.append(PageContent(page_number=page_num + 1, text=text, ocr_applied=False))
                    overall_text.append(text)
                else:
                    pages.append(PageContent(page_number=page_num + 1, text="", ocr_applied=False))
                    warnings.append(f"Page {page_num + 1} yielded no text (possible scan).")
            
            doc.close()
            
            combined_text = "\n\n".join(overall_text).strip()
            
            # Confidence heuristic: if text is very short but pages > 1, likely a scan
            confidence = 1.0
            if len(combined_text) < self.min_text_threshold:
                confidence = 0.0
                warnings.append("Extracted text is below threshold; document may be a scanned image.")
                
            return ParseResult(
                text=combined_text,
                pages=pages,
                parser_name=self.name,
                confidence=confidence,
                page_count=total_pages,
                warnings=warnings
            )
            
        except Exception as e:
            logger.error("pymupdf_parse_failed", error=str(e), file_path=str(file_path))
            warnings.append(f"PyMuPDF failed: {str(e)}")
            return ParseResult(text="", parser_name=self.name, confidence=0.0, warnings=warnings)