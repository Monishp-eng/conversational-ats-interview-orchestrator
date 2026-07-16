import re
import structlog
from resume_ingestion.models.candidate_profile import Achievement
from resume_ingestion.models.provenance import FieldProvenance

logger = structlog.get_logger()

class AchievementsExtractor:
    def extract(self, section_text: str) -> tuple[list[Achievement], dict[str, FieldProvenance]]:
        prov = {}
        achievements = []
        if not section_text:
            return achievements, prov
            
        entries = re.split(r'\n', section_text)
        
        for i, entry in enumerate(entries):
            clean = entry.strip()
            if not clean or len(clean) < 5:
                continue
                
            ach = Achievement(title=clean)
            achievements.append(ach)
            prov[f"achievements_{i}.title"] = FieldProvenance(section="awards", extraction_method="heuristic")
            
        return achievements, prov
