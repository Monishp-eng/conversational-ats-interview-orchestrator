"""Unit tests for contact_extractor."""
import pytest
from resume_ingestion.extraction.contact_extractor import ContactExtractor

class TestContactExtractor:
    def setup_method(self):
        self.extractor = ContactExtractor()

    def test_extracts_email(self, sample_resume_text):
        _, contact, _ = self.extractor.extract(sample_resume_text, {})
        assert contact.email == "john.doe@example.com"

    def test_extracts_linkedin(self, sample_resume_text):
        _, contact, _ = self.extractor.extract(sample_resume_text, {})
        assert contact.linkedin and "linkedin.com" in contact.linkedin

    def test_extracts_github(self, sample_resume_text):
        _, contact, _ = self.extractor.extract(sample_resume_text, {})
        assert contact.github and "github.com" in contact.github

    def test_no_email_text(self):
        _, contact, _ = self.extractor.extract("No email here", {})
        assert contact.email is None
