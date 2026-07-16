"""Unit tests for section_detector."""
import pytest
from resume_ingestion.extraction.section_detector import SectionDetector

class TestSectionDetector:
    def setup_method(self):
        self.detector = SectionDetector()

    def test_detects_experience_section(self):
        text = "John Doe\n\nExperience\nAccme Corp - Software Engineer\n2020 - 2022"
        sections = self.detector.detect_sections(text)
        assert "experience" in sections

    def test_detects_education_section(self):
        text = "Jane Smith\n\nEducation\nMIT - BSc Computer Science\n2015-2019"
        sections = self.detector.detect_sections(text)
        assert "education" in sections

    def test_detects_skills_section(self):
        text = "Resume\n\nSkills\nPython, Java, SQL"
        sections = self.detector.detect_sections(text)
        assert "skills" in sections

    def test_empty_text(self):
        sections = self.detector.detect_sections("")
        assert isinstance(sections, dict)
