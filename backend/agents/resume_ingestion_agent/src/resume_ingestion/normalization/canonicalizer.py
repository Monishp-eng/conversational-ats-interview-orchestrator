import json
import structlog
from pathlib import Path
from typing import Optional
from resume_ingestion.models.candidate_profile import CandidateProfile

logger = structlog.get_logger()

class Canonicalizer:
    def __init__(self, resources_dir: Optional[Path] = None):
        self.skill_aliases = {}
        self.degree_aliases = {}
        
        if resources_dir and resources_dir.exists():
            self._load_dict(resources_dir / "tech_skills_aliases.json", self.skill_aliases)
            self._load_dict(resources_dir / "degree_aliases.json", self.degree_aliases)

    def _load_dict(self, path: Path, target_dict: dict):
        if not path.exists():
            return
        try:
            with open(path, 'r', encoding='utf-8-sig') as f:
                data = json.load(f)
                for canonical, aliases in data.items():
                    target_dict[canonical.lower()] = canonical
                    for alias in aliases:
                        target_dict[alias.lower()] = canonical
        except Exception as e:
            logger.warning("failed_to_load_aliases", file=str(path), error=str(e))

    def _canonicalize_skill(self, skill: str) -> str:
        s_lower = skill.lower()
        if s_lower in self.skill_aliases:
            return s_lower
        for canonical, aliases in self.skill_aliases.items():
            if s_lower in aliases:
                return canonical
        return skill

    def _canonicalize_degree(self, degree: str) -> str:
        if not degree: return degree
        d_lower = degree.lower()
        return self.degree_aliases.get(d_lower, degree)

    def normalize(self, profile: CandidateProfile) -> CandidateProfile:
        # Canonicalize skills
        if profile.skills:
            profile.skills.technical = list(set([self._canonicalize_skill(s) for s in profile.skills.technical]))
            profile.skills.soft = list(set([self._canonicalize_skill(s) for s in profile.skills.soft]))
            profile.skills.tools = list(set([self._canonicalize_skill(s) for s in profile.skills.tools]))
            profile.skills.frameworks = list(set([self._canonicalize_skill(s) for s in profile.skills.frameworks]))
            
        # Canonicalize degrees
        for edu in profile.education:
            edu.degree = self._canonicalize_degree(edu.degree)
            
        return profile
