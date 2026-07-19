"""Unit tests for SkillsExtractor taxonomy-based categorization (Phase 2.1 verification)."""
import pytest
from pathlib import Path
from resume_ingestion.extraction.skills_extractor import SkillsExtractor


class TestSkillsExtractor:
    def setup_method(self):
        self.extractor = SkillsExtractor(Path("data"))

    def test_docker_categorized_as_tools(self):
        skills, _ = self.extractor.extract("Docker, Kubernetes", "")
        # devops taxonomy items map to tools field
        assert "Docker" in skills.tools
        assert "Kubernetes" in skills.tools

    def test_python_categorized_as_languages(self):
        skills, _ = self.extractor.extract("Python", "")
        assert "Python" in skills.languages

    def test_leadership_categorized_as_soft(self):
        skills, _ = self.extractor.extract("Leadership, Communication", "")
        assert "Leadership" in skills.soft
        assert "Communication" in skills.soft

    def test_unknown_skill_falls_to_other(self):
        skills, _ = self.extractor.extract("Underwater Basket Weaving", "")
        assert "Underwater Basket Weaving" in skills.other

    def test_frameworks_categorized_correctly(self):
        skills, _ = self.extractor.extract("FastAPI, React, Django", "")
        assert "FastAPI" in skills.frameworks
        assert "React" in skills.frameworks
        assert "Django" in skills.frameworks

    def test_databases_categorized_correctly(self):
        skills, _ = self.extractor.extract("PostgreSQL, MongoDB, Redis", "")
        assert "PostgreSQL" in skills.databases
        assert "MongoDB" in skills.databases
        assert "Redis" in skills.databases

    def test_cloud_categorized_correctly(self):
        skills, _ = self.extractor.extract("AWS, Azure, GCP", "")
        assert "AWS" in skills.cloud
        assert "Azure" in skills.cloud
        assert "GCP" in skills.cloud

    def test_empty_section_returns_empty(self):
        skills, prov = self.extractor.extract("", "")
        assert skills.technical == []
        assert skills.other == []
        assert prov == {}

    def test_no_taxonomy_fallback(self):
        # Extractor without resources_dir falls back to all "other"
        ext = SkillsExtractor(resources_dir=None)
        skills, _ = ext.extract("Python, Docker", "")
        assert "Python" in skills.other
        assert "Docker" in skills.other

    def test_provenance_extraction_method_taxonomy(self):
        _, prov = self.extractor.extract("Python, Docker", "")
        # Categorized skills should have extraction_method="taxonomy"
        found_taxonomy = any(p.extraction_method == "taxonomy" for p in prov.values())
        assert found_taxonomy is True
