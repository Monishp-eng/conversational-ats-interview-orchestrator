import re
import structlog
from resume_ingestion.models.candidate_profile import Education
from resume_ingestion.models.provenance import FieldProvenance

logger = structlog.get_logger()

class EducationExtractor:
    def extract(self, section_text: str) -> tuple[list[Education], dict[str, FieldProvenance]]:
        prov = {}
        education_list = []
        if not section_text:
            return education_list, prov

        # Heuristic splitting: blank lines often separate entries
        entries = re.split(r'\n\s*\n', section_text)
        
        degree_pattern = re.compile(r'(?i)(bachelor|master|phd|b\.tech|m\.s\.|b\.s\.|b\.a\.|m\.a\.|degree|diploma)')
        gpa_pattern = re.compile(r'(?i)(?:gpa|cgpa)[\s:]*([0-9]\.[0-9]+)')
        
        for i, entry in enumerate(entries):
            if not entry.strip():
                continue
                
            inst = None
            deg = None
            gpa = None
            
            lines = entry.split('\n')
            for line in lines:
                if degree_pattern.search(line) and not deg:
                    deg = line.strip()
                elif ('university' in line.lower() or 'college' in line.lower() or 'institute' in line.lower()) and not inst:
                    inst = line.strip()
                    
                gpa_match = gpa_pattern.search(line)
                if gpa_match and not gpa:
                    gpa = gpa_match.group(1)
            
            if inst or deg:
                ed = Education(
                    institution=inst,
                    degree=deg,
                    gpa=gpa,
                    description=entry.strip()
                )
                education_list.append(ed)
                base_key = f"education_{i}"
                if inst: prov[f"{base_key}.institution"] = FieldProvenance(section="education", extraction_method="pattern")
                if deg: prov[f"{base_key}.degree"] = FieldProvenance(section="education", extraction_method="pattern")
                if gpa: prov[f"{base_key}.gpa"] = FieldProvenance(section="education", extraction_method="regex")

        return education_list, prov
