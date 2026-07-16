import re
from resume_ingestion.parsers.base import ParseResult

class OcrDetector:
    def __init__(self, min_chars_per_page: int = 50):
        self.min_chars_per_page = min_chars_per_page

    def needs_ocr(self, parse_result: ParseResult) -> bool:
        """Heuristics to detect when OCR is needed."""
        if not parse_result.pages:
            return True
            
        total_chars = len(parse_result.text.strip())
        page_count = len(parse_result.pages)
        
        # Check if total text is too short for the number of pages
        if page_count > 0 and (total_chars / page_count) < self.min_chars_per_page:
            return True
            
        # Check ratio of non-printable characters or weird encoding
        if total_chars > 0:
            printable_chars = len(re.sub(r'[^\w\s\.,;:!?()\[\]{}"\'-]', '', parse_result.text))
            if (printable_chars / total_chars) < 0.5:
                return True
                
        # Check if pages are just image containers
        # This is a basic heuristic. More complex checks might require pypdf
        
        return False
