import structlog
from pathlib import Path
from typing import Optional

from resume_ingestion.parsers.base import BaseParser, ParseResult, PageContent, LayoutRegion

logger = structlog.get_logger()

class DocxParser(BaseParser):
    @property
    def name(self) -> str:
        return "docx"

    def is_available(self) -> bool:
        try:
            import docx
            return True
        except ImportError:
            return False

    def supports(self, mime_type: str) -> bool:
        return mime_type == "application/vnd.openxmlformats-officedocument.wordprocessingml.document"

    def parse(self, file_path: Path, mime_type: str) -> ParseResult:
        warnings = []
        layout_regions = []
        text_blocks = []
        
        try:
            from docx import Document
            doc = Document(file_path)
            
            for para in doc.paragraphs:
                text = para.text.strip()
                if not text:
                    continue
                    
                style_name = para.style.name.lower() if para.style else ""
                region_type = "header" if "heading" in style_name else "paragraph"
                
                layout_regions.append(LayoutRegion(
                    region_type=region_type,
                    text=text,
                    page=1, # docx doesn't easily expose pages
                ))
                text_blocks.append(text)
                
            for table in doc.tables:
                table_text = []
                for row in table.rows:
                    row_data = [cell.text.strip() for cell in row.cells if cell.text.strip()]
                    if row_data:
                        table_text.append(" | ".join(row_data))
                
                if table_text:
                    joined_table = "\n".join(table_text)
                    layout_regions.append(LayoutRegion(
                        region_type="table",
                        text=joined_table,
                        page=1,
                    ))
                    text_blocks.append(joined_table)
            
            full_text = "\n\n".join(text_blocks)
            pages = [PageContent(page_number=1, text=full_text, char_count=len(full_text))]
            
            return ParseResult(
                text=full_text,
                pages=pages,
                parser_name=self.name,
                confidence=0.95,
                page_count=1,
                layout_regions=layout_regions,
                warnings=warnings
            )
        except Exception as e:
            logger.error("docx_parse_failed", error=str(e), file_path=str(file_path))
            warnings.append(f"python-docx parse failed: {str(e)}")
            return ParseResult(text="", parser_name=self.name, confidence=0.0, warnings=warnings)
