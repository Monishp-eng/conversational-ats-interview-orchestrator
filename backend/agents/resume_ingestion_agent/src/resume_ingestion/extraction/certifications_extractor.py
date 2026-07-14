import re
import structlog
from resume_ingestion.models.candidate_profile import Certification
from resume_ingestion.models.provenance import FieldProvenance

logger = structlog.get_logger()

class CertificationsExtractor:
    def extract(self, section_text: str) -> tuple[list[Certification], dict[str, FieldProvenance]]:
        prov = {}
        certs = []
        if not section_text:
            return certs, prov
            
        entries = re.split(r'\n', section_text)
        
        for i, entry in enumerate(entries):
            clean = entry.strip()
            if not clean or len(clean) < 3:
                continue
                
            cert = Certification(name=clean)
            certs.append(cert)
            prov[f"certifications_{i}.name"] = FieldProvenance(section="certifications", extraction_method="heuristic")
            
        return certs, prov
