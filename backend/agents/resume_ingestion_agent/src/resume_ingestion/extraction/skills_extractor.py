import re
import structlog
from resume_ingestion.models.candidate_profile import SkillSet
from resume_ingestion.models.provenance import FieldProvenance

logger = structlog.get_logger()

class SkillsExtractor:
    def extract(self, section_text: str, full_text: str) -> tuple[SkillSet, dict[str, FieldProvenance]]:
        prov = {}
        skills = SkillSet()
        
        if not section_text:
            return skills, prov
            
        # Split by common separators: comma, pipe, bullet points, newline
        raw_skills = re.split(r'[,|\n•\u2022\-\*]', section_text)
        
        extracted = []
        for s in raw_skills:
            clean_s = s.strip()
            if clean_s and len(clean_s) < 50: # Ignore long sentences
                extracted.append(clean_s)
                
        # Basic categorization logic
        tech_keywords = ['python', 'java', 'c++', 'javascript', 'react', 'aws', 'sql']
        
        for skill in extracted:
            s_lower = skill.lower()
            if any(k in s_lower for k in tech_keywords):
                skills.technical.append(skill)
                prov[f"skills.technical.[{skill}]"] = FieldProvenance(section="skills", extraction_method="heuristic")
            else:
                skills.other.append(skill)
                prov[f"skills.other.[{skill}]"] = FieldProvenance(section="skills", extraction_method="heuristic")
                
        return skills, prov
