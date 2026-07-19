"""Unit tests for GrammarAnalyzer resume-awareness (Phase 3.1 verification)."""
import pytest
from pathlib import Path
from resume_ingestion.config.settings import Settings
from resume_ingestion.validation.grammar_analyzer import GrammarAnalyzer


class TestGrammarAnalyzerResumeAware:
    def setup_method(self):
        self.analyzer = GrammarAnalyzer(Settings(), resources_dir=Path("data"))

    def test_bullet_point_resume_gets_high_score(self):
        text = (
            "Senior Software Engineer.\n"
            "- Built scalable microservices using Python and FastAPI.\n"
            "- Led a team of 5 engineers to deliver on time.\n"
            "- Reduced deployment time by 40% through CI/CD automation.\n"
            "* Implemented monitoring with Prometheus and Grafana.\n"
        )
        result = self.analyzer.analyze(text)
        assert result.grammar_score >= 80

    def test_loads_misspellings_from_resource(self):
        assert len(self.analyzer.common_typos) > 100

    def test_detects_typo_from_resource(self):
        text = "The develope was experiance in programing."
        result = self.analyzer.analyze(text)
        assert result.issue_count > 0

    def test_fallback_without_resources(self):
        analyzer = GrammarAnalyzer(Settings(), resources_dir=None)
        assert len(analyzer.common_typos) == 11
