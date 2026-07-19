"""Unit tests for ExperienceExtractor date extraction (Phase 1.1 verification)."""
import pytest
from resume_ingestion.extraction.experience_extractor import ExperienceExtractor


class TestExperienceExtractor:
    def setup_method(self):
        self.extractor = ExperienceExtractor()

    def test_extracts_month_year_to_present_range(self):
        text = "Senior Engineer\nAcme Corp | Jan 2022 - Present\n- Built APIs"
        exps, prov = self.extractor.extract(text)
        assert len(exps) >= 1
        assert exps[0].start_date is not None
        assert "2022" in exps[0].start_date
        assert exps[0].is_current is True

    def test_extracts_yyyy_mm_date_range(self):
        text = "Developer\nStartupXYZ\n2019-06 - 2021-12\n- Developed services"
        exps, prov = self.extractor.extract(text)
        assert len(exps) >= 1
        assert exps[0].start_date is not None
        assert "2019" in exps[0].start_date
        assert exps[0].end_date is not None
        assert "2021" in exps[0].end_date
        assert exps[0].is_current is False

    def test_sets_is_current_for_present(self):
        text = "Lead Engineer\nTech Solutions Ltd\nMar 2020 - Present\n- Led team"
        exps, _ = self.extractor.extract(text)
        assert len(exps) >= 1
        assert exps[0].is_current is True

    def test_handles_entries_with_no_dates(self):
        text = "Software Developer\nSome Company\n- Worked on backend systems"
        exps, prov = self.extractor.extract(text)
        assert len(exps) >= 1
        assert exps[0].start_date is None
        assert exps[0].end_date is None
        assert exps[0].is_current is False

    def test_empty_section(self):
        exps, prov = self.extractor.extract("")
        assert exps == []
        assert prov == {}

    def test_company_indicator_disambiguation(self):
        text = "Acme Technologies Ltd\nSoftware Engineer\nJun 2018 - Dec 2020\n- Built microservices"
        exps, _ = self.extractor.extract(text)
        assert len(exps) >= 1
        # Line with company indicators should be assigned as company
        assert exps[0].company is not None
        assert "Acme" in exps[0].company

    def test_provenance_includes_date_entries(self):
        text = "Engineer\nCorp Inc\nJan 2021 - Dec 2023\n- Did things"
        _, prov = self.extractor.extract(text)
        assert "experience_0.start_date" in prov
        assert "experience_0.end_date" in prov
        assert prov["experience_0.start_date"].extraction_method == "regex"
