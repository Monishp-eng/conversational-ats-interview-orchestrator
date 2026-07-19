"""
PyMuPDF Parser.
Fast, high-fidelity PDF parsing with layout awareness.
This is the primary parser in the pipeline.
"""
from __future__ import annotations

import pymupdf
import structlog
from pathlib import Path
from typing import Optional

from resume_ingestion.parsers.base import BaseParser, ParseResult, PageContent, LayoutRegion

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

    def _extract_tables(self, page) -> list[str]:
        """Extract tables from a page and convert to pipe-delimited text."""
        table_texts = []
        try:
            tables = page.find_tables()
            for table in tables:
                rows = table.extract()
                for row in rows:
                    cleaned = [str(cell) if cell is not None else "" for cell in row]
                    table_texts.append(" | ".join(cleaned))
        except Exception as e:
            logger.debug("table_extraction_skipped", error=str(e))
        return table_texts

    def parse(self, file_path: Path, mime_type: str) -> ParseResult:
        warnings = []
        pages = []
        overall_text = []
        layout_regions = []

        try:
            # [Phase 4.2] Use context manager to prevent file handle leaks
            with pymupdf.open(file_path) as doc:
                total_pages = len(doc)

                for page_num in range(total_pages):
                    page = doc.load_page(page_num)
                    page_texts = []

                    # [Phase 4.1] Use get_text("blocks") for layout-aware extraction
                    blocks = page.get_text("blocks")
                    # Sort blocks by (y0, x0) for correct reading order
                    blocks.sort(key=lambda b: (b[1], b[0]))

                    for block in blocks:
                        # block format: (x0, y0, x1, y1, text, block_no, block_type)
                        # block_type 0 = text, 1 = image
                        if block[6] == 0:  # text block
                            block_text = block[4].strip()
                            if block_text:
                                page_texts.append(block_text)
                                layout_regions.append(LayoutRegion(
                                    region_type="paragraph",
                                    text=block_text,
                                    page=page_num + 1,
                                    bbox={"x0": block[0], "y0": block[1], "x1": block[2], "y1": block[3]},
                                    confidence=1.0
                                ))

                    # [Phase 4.1] Extract tables
                    table_texts = self._extract_tables(page)
                    if table_texts:
                        table_block = "\n".join(table_texts)
                        page_texts.append(table_block)
                        layout_regions.append(LayoutRegion(
                            region_type="table",
                            text=table_block,
                            page=page_num + 1,
                            confidence=1.0
                        ))

                    combined_page_text = "\n".join(page_texts).strip()
                    if combined_page_text:
                        pages.append(PageContent(page_number=page_num + 1, text=combined_page_text, ocr_applied=False))
                        overall_text.append(combined_page_text)
                    else:
                        pages.append(PageContent(page_number=page_num + 1, text="", ocr_applied=False))
                        warnings.append(f"Page {page_num + 1} yielded no text (possible scan).")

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
                layout_regions=layout_regions,
                warnings=warnings
            )

        except Exception as e:
            logger.error("pymupdf_parse_failed", error=str(e), file_path=str(file_path))
            warnings.append(f"PyMuPDF failed: {str(e)}")
            return ParseResult(text="", parser_name=self.name, confidence=0.0, warnings=warnings)
