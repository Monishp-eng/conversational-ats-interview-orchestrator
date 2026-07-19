"""Unit tests for EducationExtractor date and field_of_study extraction (Phase 2.2 verification)."""
import pytest
from resume_ingestion.extraction.education_extractor import EducationExtractor


class TestEducationExtractor:
    def setup_method(self):
        self.extractor = EducationExtractor()

    def test_extracts_year_range(self):
        text = "Bachelor of Technology in Computer Science\nState University | 2015 - 2019"
        edus, prov = self.extractor.extract(text)
        assert len(edus) >= 1
        assert edus[0].start_date == "2015"
        assert edus[0].end_date == "2019"

    def test_handles_missing_dates(self):
        text = "Master of Science\nSome University"
        edus, _ = self.extractor.extract(text)
        assert len(edus) >= 1
        assert edus[0].start_date is None
        assert edus[0].end_date is None

    def test_extracts_field_of_study(self):
        text = "Bachelor of Technology in Computer Science\nState University | 2015 - 2019"
        edus, _ = self.extractor.extract(text)
        assert len(edus) >= 1
        assert edus[0].field_of_study is not None
        assert "Computer Science" in edus[0].field_of_study

    def test_empty_section(self):
        edus, prov = self.extractor.extract("")
        assert edus == []
        assert prov == {}

    def test_extracts_gpa(self):
        text = "B.Tech in Information Technology\nSome College\nCGPA: 8.5"
        edus, _ = self.extractor.extract(text)
        assert len(edus) >= 1
        assert edus[0].gpa == "8.5"

    def test_provenance_includes_dates(self):
        text = "Bachelor of Science\nSome University | 2018 - 2022"
        _, prov = self.extractor.extract(text)
        assert "education_0.start_date" in prov
        assert "education_0.end_date" in prov
