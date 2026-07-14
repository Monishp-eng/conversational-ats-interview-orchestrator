import structlog
from pathlib import Path

from resume_ingestion.parsers.base import BaseParser, ParseResult, PageContent

logger = structlog.get_logger()

class TxtParser(BaseParser):
    @property
    def name(self) -> str:
        return "txt"

    def is_available(self) -> bool:
        return True

    def supports(self, mime_type: str) -> bool:
        return mime_type == "text/plain"

    def parse(self, file_path: Path, mime_type: str) -> ParseResult:
        warnings = []
        text = ""
        
        try:
            try:
                with open(file_path, "r", encoding="utf-8") as f:
                    text = f.read()
            except UnicodeDecodeError:
                with open(file_path, "r", encoding="latin-1") as f:
                    text = f.read()
                    
            pages = [PageContent(page_number=1, text=text, char_count=len(text))]
            
            return ParseResult(
                text=text,
                pages=pages,
                parser_name=self.name,
                confidence=1.0,
                page_count=1,
                warnings=warnings
            )
        except Exception as e:
            logger.error("txt_parse_failed", error=str(e), file_path=str(file_path))
            warnings.append(f"txt parse failed: {str(e)}")
            return ParseResult(text="", parser_name=self.name, confidence=0.0, warnings=warnings)
