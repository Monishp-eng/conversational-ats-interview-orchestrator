"""Unit tests for experience_calculator."""
import pytest
from resume_ingestion.models.candidate_profile import Experience
from resume_ingestion.validation.experience_calculator import calculate_career_summary

class TestExperienceCalculator:
    def test_single_job(self):
        exps = [Experience(company="A", title="Dev", start_date="2020-01", end_date="2022-01")]
        summary = calculate_career_summary(exps)
        assert summary.total_experience_months == 24
        assert summary.number_of_positions == 1

    def test_two_sequential_jobs(self):
        exps = [
            Experience(company="A", start_date="2019-01", end_date="2021-01"),
            Experience(company="B", start_date="2021-01", end_date="2023-01"),
        ]
        summary = calculate_career_summary(exps)
        assert summary.total_experience_months == 48

    def test_career_gap_detected(self):
        exps = [
            Experience(company="A", start_date="2018-01", end_date="2019-01"),
            Experience(company="B", start_date="2020-06", end_date="2022-01"),
        ]
        summary = calculate_career_summary(exps)
        assert len(summary.career_gaps) >= 1

    def test_overlapping_jobs_detected(self):
        exps = [
            Experience(company="A", start_date="2020-01", end_date="2021-06"),
            Experience(company="B", start_date="2021-01", end_date="2022-01"),
        ]
        summary = calculate_career_summary(exps)
        assert len(summary.overlapping_jobs) >= 1

    def test_empty_experience(self):
        summary = calculate_career_summary([])
        assert summary.total_experience_months == 0
