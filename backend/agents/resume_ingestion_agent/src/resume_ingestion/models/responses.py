from pydantic import BaseModel, Field
from typing import Optional
from resume_ingestion.models.candidate_profile import CandidateProfile
from resume_ingestion.models.quality_report import QualityReport

class ParseResponse(BaseModel):
    """Wraps the CandidateProfile with status information."""
    success: bool = True
    request_id: Optional[str] = None
    profile: Optional[CandidateProfile] = None
    quality_report: Optional[QualityReport] = None
    errors: list[str] = Field(default_factory=list)

class ErrorResponse(BaseModel):
    success: bool = False
    error: str
    detail: Optional[str] = None
    request_id: Optional[str] = None

class HealthResponse(BaseModel):
    status: str = "healthy"
    service: str = "resume-screening-agent"
    version: str = "1.0.0"

class ReadinessResponse(BaseModel):
    status: str = "ready"
    parsers_available: list[str] = Field(default_factory=list)
    ocr_available: bool = False
    model_server_reachable: bool = False
