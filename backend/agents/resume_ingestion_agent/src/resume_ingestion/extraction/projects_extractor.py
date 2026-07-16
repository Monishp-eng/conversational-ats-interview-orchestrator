import re
import structlog
from resume_ingestion.models.candidate_profile import Project
from resume_ingestion.models.provenance import FieldProvenance

logger = structlog.get_logger()

class ProjectsExtractor:
    def extract(self, section_text: str) -> tuple[list[Project], dict[str, FieldProvenance]]:
        prov = {}
        projects = []
        if not section_text:
            return projects, prov
            
        entries = re.split(r'\n\s*\n', section_text)
        
        for i, entry in enumerate(entries):
            lines = [l.strip() for l in entry.split('\n') if l.strip()]
            if not lines:
                continue
                
            name = lines[0]
            desc = " ".join(lines[1:]) if len(lines) > 1 else None
            
            proj = Project(name=name, description=desc)
            projects.append(proj)
            
            prov[f"projects_{i}.name"] = FieldProvenance(section="projects", extraction_method="heuristic")
            
        return projects, prov
