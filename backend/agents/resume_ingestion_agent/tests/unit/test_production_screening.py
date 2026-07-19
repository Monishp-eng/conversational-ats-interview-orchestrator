import pytest
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock
from PIL import Image

from resume_ingestion.config.settings import Settings
from resume_ingestion.services.file_validator import FileValidator, FileValidationError
from resume_ingestion.validation.quality_analyzer import QualityAnalyzer
from resume_ingestion.validation.grammar_analyzer import GrammarAnalyzer
from resume_ingestion.validation.readability_analyzer import ReadabilityAnalyzer
from resume_ingestion.services.ats_service import ATSService
from resume_ingestion.models.candidate_profile import CandidateProfile, SkillSet, CareerSummary, DocumentMetadata
from resume_ingestion.models.screening import RoutingStatus
from resume_ingestion.services.model_client import ModelServerTimeoutError

# --- File Validator Tests ---

def test_file_validator_empty_file(tmp_path):
    settings = Settings()
    validator = FileValidator(settings)
    empty_file = tmp_path / "empty.pdf"
    empty_file.touch()
    
    with pytest.raises(FileValidationError, match="Uploaded file is empty"):
        validator.validate_file(empty_file)

def test_file_validator_oversized_file(tmp_path):
    settings = Settings()
    # Mock settings to have low size limit (10 bytes)
    settings.upload.max_file_size_bytes = 10
    validator = FileValidator(settings)
    large_file = tmp_path / "large.pdf"
    with open(large_file, "wb") as f:
        f.write(b"a" * 100)
        
    with pytest.raises(FileValidationError, match="exceeds the maximum allowed size"):
        validator.validate_file(large_file)

def test_file_validator_invalid_mime(tmp_path):
    settings = Settings()
    validator = FileValidator(settings)
    invalid_file = tmp_path / "invalid.exe"
    with open(invalid_file, "wb") as f:
        # MZ header for EXE
        f.write(b"MZ\x90\x00\x03\x00\x00\x00")
        
    with pytest.raises(FileValidationError, match="Unsupported file type"):
        validator.validate_file(invalid_file)

def test_file_validator_signature_mismatch(tmp_path):
    settings = Settings()
    validator = FileValidator(settings)
    spoofed = tmp_path / "spoofed.png"
    with open(spoofed, "wb") as f:
        f.write(b"%PDF-1.4")
        
    with pytest.raises(FileValidationError, match="File signature .* does not match"):
        validator.validate_file(spoofed)

def test_file_validator_low_res_image(tmp_path):
    settings = Settings()
    validator = FileValidator(settings)
    low_res = tmp_path / "low_res.png"
    img = Image.new("RGB", (100, 100), color="white")
    img.save(low_res)
    
    with pytest.raises(FileValidationError, match="Image resolution is too low"):
        validator.validate_file(low_res)

def test_file_validator_excessive_res_image(tmp_path):
    settings = Settings()
    validator = FileValidator(settings)
    high_res = tmp_path / "high_res.png"
    # To avoid writing a massive file to disk, we mock the Image size property or validation limit
    settings.upload.max_image_dimension = 1000
    img = Image.new("RGB", (1100, 1100), color="white")
    img.save(high_res)
    
    with pytest.raises(FileValidationError, match="dimensions .* are too large"):
        validator.validate_file(high_res)


# --- Deterministic Analyzers Tests ---

def test_quality_analyzer():
    settings = Settings()
    analyzer = QualityAnalyzer(settings)
    profile = CandidateProfile(
        metadata=DocumentMetadata(original_filename="t.pdf", mime_type="application/pdf", file_size_bytes=100, file_hash="h"),
        personal_info={"full_name": "Alice Smith"},
        contact_info={"email": "alice@gmail.com", "phone": "1234567890"},
        skills=SkillSet(technical=["python", "go"]),
        career_summary=CareerSummary(total_experience_years=3.0)
    )
    res = analyzer.analyze(profile, "Alice Smith. 3 years experience. Python, Go.")
    
    assert hasattr(res, "overall_score")
    assert res.overall_score >= 0.0 and res.overall_score <= 100.0
    assert hasattr(res.category_scores, "formatting_consistency")

def test_grammar_analyzer():
    settings = Settings()
    analyzer = GrammarAnalyzer(settings)
    
    # Text with errors
    text = "the candidate has double word word . spacing issues ,, and recieve a separate email."
    res = analyzer.analyze(text)
    
    assert res.grammar_score < 100.0
    assert res.issue_count > 0
    assert res.confidence > 0.0

def test_readability_analyzer():
    settings = Settings()
    analyzer = ReadabilityAnalyzer(settings)
    
    text = (
        "This is a standard sentence. This is another readable sentence. "
        "We are writing normal paragraphs to ensure that readability scores are calculated properly."
    )
    res = analyzer.analyze(text)
    
    assert hasattr(res, "readability_score")
    assert hasattr(res.metrics, "flesch_reading_ease")


# --- ATS Service Tests ---

@pytest.mark.asyncio
async def test_ats_service_llm_json_response():
    # Mock LLM returning valid JSON
    mock_llm = AsyncMock()
    json_response = """
    {
      "ats_score": 85.0,
      "keyword_match": 90.0,
      "semantic_match": 80.0,
      "matching_skills": ["python", "fastapi"],
      "missing_skills": ["kubernetes"],
      "critical_skill_gaps": ["kubernetes"],
      "partial_matches": {"kubernetes": ["docker"]},
      "missing_mandatory_skills": ["kubernetes"],
      "missing_preferred_skills": [],
      "ats_confidence": 0.95
    }
    """
    mock_llm.chat_completion.return_value = json_response
    
    settings = Settings()
    canonicalizer = MagicMock()
    ats_service = ATSService(mock_llm, settings.ats, canonicalizer)
    
    profile = CandidateProfile(
        metadata=DocumentMetadata(original_filename="t.pdf", mime_type="application/pdf", file_size_bytes=100, file_hash="h"),
        personal_info={"full_name": "Bob"},
        skills=SkillSet(technical=["python"]),
        career_summary=CareerSummary(total_experience_years=2.0)
    )
    
    score, gaps, routing = await ats_service.score(profile, "Bob developer", "Require Python and FastAPI")
    
    assert score.overall == 85.0
    assert routing.status == RoutingStatus.ACCEPTED
    assert "kubernetes" in gaps.missing_critical_skills

@pytest.mark.asyncio
async def test_ats_service_llm_fallback_on_unparseable_json():
    mock_llm = AsyncMock()
    # Returns non-JSON text
    mock_llm.chat_completion.return_value = "Candidate matches Python perfectly."
    
    settings = Settings()
    canonicalizer = MagicMock()
    canonicalizer.skill_aliases = {"python": []}
    canonicalizer._canonicalize_skill = lambda s: s
    ats_service = ATSService(mock_llm, settings.ats, canonicalizer)
    
    profile = CandidateProfile(
        metadata=DocumentMetadata(original_filename="t.pdf", mime_type="application/pdf", file_size_bytes=100, file_hash="h"),
        personal_info={"full_name": "Bob"},
        skills=SkillSet(technical=["python"]),
        career_summary=CareerSummary(total_experience_years=5.0)
    )
    
    # Should fallback deterministically and still pass
    score, gaps, routing = await ats_service.score(profile, "Python developer", "Require Python")
    assert routing.status == RoutingStatus.ACCEPTED
    assert "python" in gaps.matching_skills
