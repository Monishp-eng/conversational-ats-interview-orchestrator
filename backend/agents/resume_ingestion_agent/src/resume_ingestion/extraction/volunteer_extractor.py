import re
import structlog
from resume_ingestion.models.candidate_profile import VolunteerExperience
from resume_ingestion.models.provenance import FieldProvenance

logger = structlog.get_logger()

class VolunteerExtractor:
    def extract(self, section_text: str) -> tuple[list[VolunteerExperience], dict[str, FieldProvenance]]:
        prov = {}
        volunteers = []
        if not section_text:
            return volunteers, prov
            
        entries = re.split(r'\n\s*\n', section_text)
        
        for i, entry in enumerate(entries):
            clean = entry.strip()
            if not clean:
                continue
                
            lines = clean.split('\n')
            org = lines[0]
            
            vol = VolunteerExperience(organization=org, description=clean)
            volunteers.append(vol)
            prov[f"volunteer_{i}.organization"] = FieldProvenance(section="volunteer", extraction_method="heuristic")
            
        return volunteers, prov
