import json
import re
import structlog
from pathlib import Path
from typing import Optional

logger = structlog.get_logger()

# Fallback in case JSON is missing
DEFAULT_HEADERS = {
    'experience': [r'(?i)^[\s]*(work\s+experience|professional\s+experience|employment\s+history|career\s+history|work\s+history|experience)[\s]*:?[\s]*$'],
    'education': [r'(?i)^[\s]*(education|educational\s+background|academic\s+background|degrees)[\s]*:?[\s]*$'],
    'skills': [r'(?i)^[\s]*(skills|technical\s+skills|core\s+competencies|technologies|tech\s+stack)[\s]*:?[\s]*$'],
    'projects': [r'(?i)^[\s]*(projects|personal\s+projects|academic\s+projects|portfolio)[\s]*:?[\s]*$'],
    'summary': [r'(?i)^[\s]*(professional\s+summary|summary|profile|about\s+me|objective)[\s]*:?[\s]*$'],
    'certifications': [r'(?i)^[\s]*(certifications|licenses|credentials|certificates)[\s]*:?[\s]*$'],
    'awards': [r'(?i)^[\s]*(awards|honors|achievements|recognition)[\s]*:?[\s]*$'],
    'publications': [r'(?i)^[\s]*(publications|research\s+papers|papers)[\s]*:?[\s]*$'],
    'volunteer': [r'(?i)^[\s]*(volunteer\s+experience|volunteering|community\s+service)[\s]*:?[\s]*$'],
    'languages': [r'(?i)^[\s]*(languages|language\s+proficiency)[\s]*:?[\s]*$'],
    'interests': [r'(?i)^[\s]*(interests|hobbies|activities)[\s]*:?[\s]*$'],
}

class SectionDetector:
    def __init__(self, headers_path: Optional[Path] = None):
        self.headers = {}
        if headers_path and headers_path.exists():
            try:
                with open(headers_path, 'r', encoding='utf-8-sig') as f:
                    raw_headers = json.load(f)
                    for k, patterns in raw_headers.items():
                        self.headers[k] = [re.compile(p) for p in patterns]
            except Exception as e:
                logger.warning("section_headers_load_failed", error=str(e))
                self._load_fallback()
        else:
            self._load_fallback()

    def _load_fallback(self):
        for k, patterns in DEFAULT_HEADERS.items():
            self.headers[k] = [re.compile(p) for p in patterns]

    def _is_header_line(self, line: str) -> Optional[str]:
        cleaned = line.strip()
        if not cleaned or len(cleaned) > 60:
            return None
            
        for section, patterns in self.headers.items():
            for pattern in patterns:
                if pattern.match(cleaned):
                    return section
        return None

    def detect_sections(self, text: str) -> dict[str, str]:
        sections = {}
        lines = text.split('\n')
        
        current_section = "unclassified"
        current_content = []
        
        for i, line in enumerate(lines):
            detected_section = self._is_header_line(line)
            
            # Simple lookahead to avoid treating isolated words as headers if followed by empty space
            # rather than content. This is a basic heuristic.
            is_valid_header = detected_section is not None
            
            if is_valid_header:
                # Save previous section
                if current_content:
                    existing = sections.get(current_section, "")
                    sections[current_section] = existing + "\n" + "\n".join(current_content)
                
                current_section = detected_section
                current_content = []
            else:
                current_content.append(line)
                
        # Save last section
        if current_content:
            existing = sections.get(current_section, "")
            sections[current_section] = existing + "\n" + "\n".join(current_content)
            
        # Clean up empty sections
        return {k: v.strip() for k, v in sections.items() if v.strip()}
