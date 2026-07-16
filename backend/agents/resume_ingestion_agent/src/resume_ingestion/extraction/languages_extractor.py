import re
import structlog
from resume_ingestion.models.candidate_profile import Language
from resume_ingestion.models.provenance import FieldProvenance

logger = structlog.get_logger()

class LanguagesExtractor:
    def extract(self, section_text: str) -> tuple[list[Language], dict[str, FieldProvenance]]:
        prov = {}
        langs = []
        if not section_text:
            return langs, prov
            
        entries = re.split(r'[,|\n•\u2022]', section_text)
        
        for i, entry in enumerate(entries):
            clean = entry.strip()
            if not clean:
                continue
                
            # Basic parsing: "English (Native)" or "Spanish: Fluent"
            parts = re.split(r'[:\(\-]', clean)
            name = parts[0].strip()
            prof = parts[1].replace(')','').strip() if len(parts) > 1 else None
            
            lang = Language(name=name, proficiency=prof)
            langs.append(lang)
            prov[f"languages_{i}.name"] = FieldProvenance(section="languages", extraction_method="heuristic")
            
        return langs, prov
