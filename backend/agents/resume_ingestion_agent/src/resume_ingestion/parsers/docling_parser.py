import structlog
from pathlib import Path
from typing import Optional

from resume_ingestion.parsers.base import BaseParser, ParseResult, PageContent, LayoutRegion

logger = structlog.get_logger()

class DoclingParser(BaseParser):
    @property
    def name(self) -> str:
        return "docling"

    def is_available(self) -> bool:
        try:
            import docling
            return True
        except ImportError:
            return False

    def supports(self, mime_type: str) -> bool:
        return mime_type in [
            "application/pdf",
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        ]

    def parse(self, file_path: Path, mime_type: str) -> ParseResult:
        warnings = []
        try:
            from docling.document_converter import DocumentConverter, PdfFormatOption
            from docling.datamodel.base_models import InputFormat
            from docling.datamodel.pipeline_options import PdfPipelineOptions
            
            pipeline_options = PdfPipelineOptions()
            pipeline_options.do_ocr = True
            
            converter = DocumentConverter(
                allowed_formats=[InputFormat.PDF, InputFormat.DOCX],
                format_options={
                    InputFormat.PDF: PdfFormatOption(pipeline_options=pipeline_options)
                }
            )
            
            result = converter.convert(file_path)
            doc = result.document
            
            text = doc.export_to_markdown()
            layout_regions = []
            
            # Simple iteration for layout regions
            try:
                from docling_core.types.doc.document import SectionHeaderItem, TableItem
                for item, level in doc.iterate_items():
                    item_type = "paragraph"
                    if isinstance(item, SectionHeaderItem):
                        item_type = "header"
                    elif isinstance(item, TableItem):
                        item_type = "table"
                    
                    if hasattr(item, "text") and item.text:
                        layout_regions.append(LayoutRegion(
                            region_type=item_type,
                            text=item.text,
                            page=1, # Simplified
                        ))
            except Exception as e:
                warnings.append(f"Layout extraction failed: {str(e)}")

            # Simplified pages (docling aggregates)
            pages = [PageContent(page_number=1, text=text, char_count=len(text))]
            
            confidence = 1.0 if len(text) > 100 else 0.5
            
            return ParseResult(
                text=text,
                pages=pages,
                parser_name=self.name,
                confidence=confidence,
                page_count=len(pages),
                layout_regions=layout_regions,
                warnings=warnings
            )
        except Exception as e:
            logger.error("docling_parse_failed", error=str(e), file_path=str(file_path))
            warnings.append(f"Docling parse failed: {str(e)}")
            return ParseResult(text="", parser_name=self.name, confidence=0.0, warnings=warnings)
