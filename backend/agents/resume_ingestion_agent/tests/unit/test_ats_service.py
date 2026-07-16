"""Unit tests for ATSService Ã¢â‚¬â€ uses deterministic scoring."""
import pytest
import pytest_asyncio
from unittest.mock import AsyncMock
from resume_ingestion.config.settings import ATSSettings
from resume_ingestion.services.ats_service import ATSService
from resume_ingestion.models.screening import RoutingStatus
from resume_ingestion.models.candidate_profile import CandidateProfile, SkillSet, CareerSummary
from resume_ingestion.normalization.canonicalizer import Canonicalizer

@pytest.fixture
def canonicalizer():
    # Mock canonicalizer with just a few skills
    class MockCanonicalizer:
        def __init__(self):
            self.skill_aliases = {
                "python": ["python3"],
                "fastapi": [],
                "postgresql": ["postgres"]
            }
        def _canonicalize_skill(self, s):
            return s.lower()
    return MockCanonicalizer()

@pytest.fixture
def ats_service(canonicalizer):
    mock_llm = AsyncMock()
    mock_llm.chat_completion = AsyncMock(return_value="Candidate is a strong match.")
    return ATSService(mock_llm, ATSSettings(acceptance_threshold=60.0), canonicalizer)

@pytest.mark.asyncio
async def test_ats_accepted_high_match(ats_service):
    from resume_ingestion.models.candidate_profile import DocumentMetadata
    profile = CandidateProfile(
        metadata=DocumentMetadata(original_filename="test.pdf", mime_type="application/pdf", file_size_bytes=100, file_hash="abc"),
        skills=SkillSet(technical=["python", "fastapi"]),
        career_summary=CareerSummary(total_experience_years=5.0)
    )
    jd = "Need a python developer with 3 years experience and fastapi."
    score, gaps, routing = await ats_service.score(profile, "Python FastAPI", jd)
    assert routing.status == RoutingStatus.ACCEPTED
    assert score.overall >= 60.0
    assert "python" in gaps.matching_skills

@pytest.mark.asyncio
async def test_ats_rejected_low_match(ats_service):
    from resume_ingestion.models.candidate_profile import DocumentMetadata
    profile = CandidateProfile(
        metadata=DocumentMetadata(original_filename="test.pdf", mime_type="application/pdf", file_size_bytes=100, file_hash="abc"),
        skills=SkillSet(technical=["java"]),
        career_summary=CareerSummary(total_experience_years=1.0)
    )
    jd = "Need a python developer with 5 years experience and postgresql."
    score, gaps, routing = await ats_service.score(profile, "Java", jd)
    assert routing.status == RoutingStatus.REJECTED
    assert score.overall < 60.0

@pytest.mark.asyncio
async def test_ats_model_server_failure_handled(ats_service):
    from resume_ingestion.services.model_client import ModelServerTimeoutError
    ats_service.model_client.chat_completion.side_effect = ModelServerTimeoutError("timeout")
    
    from resume_ingestion.models.candidate_profile import DocumentMetadata
    profile = CandidateProfile(
        metadata=DocumentMetadata(original_filename="test.pdf", mime_type="application/pdf", file_size_bytes=100, file_hash="abc"),
        skills=SkillSet(technical=["python", "fastapi"]),
        career_summary=CareerSummary(total_experience_years=5.0)
    )
    jd = "Need a python developer with 3 years experience and fastapi."
    score, gaps, routing = await ats_service.score(profile, "Python FastAPI", jd)
    
    # Should still succeed deterministically, just reasoning will indicate LLM failure
    assert routing.status == RoutingStatus.ACCEPTED
    assert "semantic engine unavailable" in score.reasoning