import json
import re
import structlog
from pathlib import Path
from typing import Optional

from resume_ingestion.models.candidate_profile import SkillSet
from resume_ingestion.models.provenance import FieldProvenance

logger = structlog.get_logger()


class SkillsExtractor:
    def __init__(self, resources_dir: Optional[Path] = None):
        self._taxonomy: dict[str, str] = {}  # skill_lower -> category
        if resources_dir:
            taxonomy_path = resources_dir / "skill_taxonomy.json"
            if taxonomy_path.exists():
                with open(taxonomy_path, encoding="utf-8") as f:
                    data = json.load(f)
                for category, skills_list in data.items():
                    for skill in skills_list:
                        self._taxonomy[skill.lower()] = category
                logger.info(
                    "skill_taxonomy_loaded",
                    categories=list(data.keys()),
                    total_skills=len(self._taxonomy),
                )

    # Map taxonomy categories to SkillSet model fields
    _CATEGORY_TO_FIELD = {
        "technical": "technical",
        "frameworks": "frameworks",
        "tools": "tools",
        "databases": "databases",
        "cloud": "cloud",
        "languages": "languages",
        "soft": "soft",
        "devops": "tools",  # SkillSet has no devops field; map to tools
        "other": "other",
    }

    def _categorize(self, skill: str) -> str:
        """Classify a skill string into a taxonomy category."""
        s_lower = skill.lower().strip()
        # Exact match first
        if s_lower in self._taxonomy:
            return self._taxonomy[s_lower]
        # Substring match for multi-word skills
        for tax_skill, cat in self._taxonomy.items():
            if len(tax_skill) > 2 and (tax_skill in s_lower or s_lower in tax_skill):
                return cat
        return "other"

    def extract(self, section_text: str, full_text: str) -> tuple[SkillSet, dict[str, FieldProvenance]]:
        prov = {}
        skills = SkillSet()

        if not section_text:
            return skills, prov

        # Split by common separators: comma, pipe, bullet points, newline
        raw_skills = re.split(r'[,|\n\a\u2022\-\*]', section_text)

        extracted = []
        for s in raw_skills:
            clean_s = s.strip()
            if clean_s and len(clean_s) < 50:  # Ignore long sentences
                extracted.append(clean_s)

        # Taxonomy-based categorization
        for skill in extracted:
            category = self._categorize(skill)

            # Map taxonomy category to SkillSet field name
            field_name = self._CATEGORY_TO_FIELD.get(category, "other")
            target_list = getattr(skills, field_name, skills.other)
            target_list.append(skill)

            prov[f"skills.{field_name}.[{skill}]"] = FieldProvenance(
                section="skills", extraction_method="taxonomy" if category != "other" else "heuristic"
            )

        return skills, prov
