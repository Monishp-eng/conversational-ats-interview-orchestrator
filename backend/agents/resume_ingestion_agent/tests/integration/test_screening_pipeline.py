import pytest
import pymupdf
from pathlib import Path
from resume_ingestion.config.settings import Settings
from resume_ingestion.models.screening import ScreenRequest
from resume_ingestion.services.screening_service import ScreeningService


@pytest.fixture
def screening_service(tmp_path):
    settings = Settings()
    # Disable LLM call for deterministic testing
    settings.llm.enabled = False
    return ScreeningService(settings, resources_dir=Path("data"))


@pytest.fixture
def sample_resume_pdf(tmp_path):
    pdf_file = tmp_path / "john_doe_resume.pdf"
    doc = pymupdf.open()
    page = doc.new_page()
    content = (
        "John Doe\n"
        "Email: john.doe@example.com | Phone: +91 9876543210\n\n"
        "EXPERIENCE\n"
        "Senior Software Engineer - TechCorp (2020-01 to Present)\n"
        "- Developed microservices using Python, FastAPI, and PostgreSQL.\n"
        "- Managed Kubernetes clusters and Docker containers on AWS.\n\n"
        "Software Engineer - StartupInc (2018-01 to 2019-12)\n"
        "- Built REST APIs using Python and Flask.\n\n"
        "EDUCATION\n"
        "Bachelor of Technology in Computer Science (2014 - 2018)\n\n"
        "SKILLS\n"
        "Python, FastAPI, PostgreSQL, Kubernetes, Docker, AWS, Git\n"
    )
    page.insert_text((50, 50), content)
    doc.save(pdf_file)
    doc.close()
    return pdf_file


@pytest.fixture
def empty_resume_file(tmp_path):
    empty_file = tmp_path / "empty_resume.pdf"
    empty_file.write_bytes(b"")
    return empty_file


@pytest.mark.asyncio
class TestScreeningPipeline:
    async def test_full_pipeline_pdf_resume(self, screening_service, sample_resume_pdf):
        req = ScreenRequest(
            jd_text=(
                "We are looking for a Senior Software Engineer with strong Python, "
                "FastAPI, PostgreSQL, and Kubernetes experience. Must have 3+ years experience."
            )
        )
        response = await screening_service.screen(sample_resume_pdf, "john_doe_resume.pdf", req)
        
        assert response.success is True
        assert response.candidate_name == "John Doe"
        assert response.candidate_email == "john.doe@example.com"
        assert response.ats_score is not None
        assert response.ats_score.overall >= 0.0
        assert response.routing is not None
        assert response.processing_duration_ms > 0

    async def test_pipeline_empty_file_fails(self, screening_service, empty_resume_file):
        req = ScreenRequest(
            jd_text="Job Description requires Python and FastAPI expertise."
        )
        response = await screening_service.screen(empty_resume_file, "empty_resume.pdf", req)
        
        assert response.success is False
        assert len(response.errors) > 0

    async def test_pipeline_career_summary_populated(self, screening_service, sample_resume_pdf):
        req = ScreenRequest(
            jd_text="Software Engineer with Python experience."
        )
        response = await screening_service.screen(sample_resume_pdf, "john_doe_resume.pdf", req)
        
        assert response.success is True
        assert response.job_match_details is not None
        assert response.job_match_details.gap_analysis is not None
