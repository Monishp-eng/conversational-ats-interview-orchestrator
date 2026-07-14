import re
import structlog
from resume_ingestion.models.candidate_profile import Publication
from resume_ingestion.models.provenance import FieldProvenance

logger = structlog.get_logger()

class PublicationsExtractor:
    def extract(self, section_text: str) -> tuple[list[Publication], dict[str, FieldProvenance]]:
        prov = {}
        pubs = []
        if not section_text:
            return pubs, prov
            
        entries = re.split(r'\n\s*\n', section_text)
        
        for i, entry in enumerate(entries):
            clean = entry.strip()
            if not clean:
                continue
                
            pub = Publication(title=clean.split('\n')[0], authors=clean)
            pubs.append(pub)
            prov[f"publications_{i}.title"] = FieldProvenance(section="publications", extraction_method="heuristic")
            
        return pubs, prov
