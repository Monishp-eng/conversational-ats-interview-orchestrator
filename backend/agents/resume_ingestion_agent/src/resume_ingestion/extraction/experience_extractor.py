import re
import structlog
from resume_ingestion.models.candidate_profile import Experience
from resume_ingestion.models.provenance import FieldProvenance

logger = structlog.get_logger()

class ExperienceExtractor:
    def extract(self, section_text: str) -> tuple[list[Experience], dict[str, FieldProvenance]]:
        prov = {}
        experience_list = []
        if not section_text:
            return experience_list, prov

        # Basic splitting by double newlines or date-like lines
        entries = re.split(r'\n\s*\n', section_text)
        
        # Simplified date pattern for detecting entry boundaries
        date_pattern = re.compile(r'(?:19|20)\d{2}')
        
        for i, entry in enumerate(entries):
            if not entry.strip():
                continue
                
            lines = [l.strip() for l in entry.split('\n') if l.strip()]
            if not lines:
                continue
                
            # Heuristic: first line is company or title
            title = lines[0]
            company = lines[1] if len(lines) > 1 else None
            
            # Very basic extraction for v1
            exp = Experience(
                title=title,
                company=company,
                description=entry.strip()
            )
            experience_list.append(exp)
            
            base_key = f"experience_{i}"
            prov[f"{base_key}.title"] = FieldProvenance(section="experience", extraction_method="heuristic")
            if company:
                prov[f"{base_key}.company"] = FieldProvenance(section="experience", extraction_method="heuristic")

        return experience_list, prov
