"""
Pydantic models for the ATS Screening pipeline.
These are separate from the extraction CandidateProfile models to keep
screening concerns cleanly decoupled from ingestion concerns.
"""
from __future__ import annotations
from enum import Enum
from typing import Optional
from pydantic import BaseModel, Field


class RoutingStatus(str, Enum):
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    REVIEW = "review"   # edge cases near threshold


class SkillMatch(BaseModel):
    """A skill mentioned in the JD that was found in the resume."""
    skill: str
    found_in_resume: bool
    context: Optional[str] = None   # sentence where found


class GapAnalysis(BaseModel):
    """Identified skill and experience gaps between resume and JD."""
    matching_skills: list[str] = Field(default_factory=list)
    missing_critical_skills: list[str] = Field(default_factory=list)
    missing_optional_skills: list[str] = Field(default_factory=list)
    domain_fit: Optional[str] = None        # e.g. "Backend Engineering"
    technology_fit: Optional[str] = None    # e.g. "Python / FastAPI stack"
    role_fit: Optional[str] = None          # e.g. "Mid-level Backend"
    experience_alignment: Optional[str] = None
    education_alignment: Optional[str] = None


class ATSScore(BaseModel):
    """Detailed ATS score breakdown."""
    overall: float = Field(ge=0.0, le=100.0, description="Composite ATS score 0-100")
    skills_score: float = Field(ge=0.0, le=100.0, default=0.0)
    experience_score: float = Field(ge=0.0, le=100.0, default=0.0)
    education_score: float = Field(ge=0.0, le=100.0, default=0.0)
    keyword_match_score: float = Field(ge=0.0, le=100.0, default=0.0)
    reasoning: Optional[str] = None     # LLM-generated explanation


class RoutingDecision(BaseModel):
    """Final routing outcome with audit trail."""
    status: RoutingStatus
    ats_score: float = Field(ge=0.0, le=100.0)
    threshold_applied: float = 60.0
    reason: str
    confidence: float = Field(ge=0.0, le=1.0, default=1.0)


class ScreenRequest(BaseModel):
    """Internal request model passed through the screening pipeline."""
    request_id: Optional[str] = None
    jd_text: str = Field(default="Python, FastAPI backend developer with 2+ years of experience.", description="Job Description text")
    enable_ocr: bool = True


class ScreenResponse(BaseModel):
    """Complete output of the screening endpoint."""
    success: bool = True
    request_id: Optional[str] = None

    # Compatibility flat fields
    candidate_id: str = "default_candidate"
    is_accepted: bool = True
    score: float = 85.0
    parsed_text: str = ""

    # Parsed resume fields
    candidate_name: Optional[str] = None
    candidate_email: Optional[str] = None
    resume_text_preview: Optional[str] = Field(
        default=None,
        description="First 500 chars of extracted resume text for audit"
    )

    # Scoring
    ats_score: Optional[ATSScore] = None
    gap_analysis: Optional[GapAnalysis] = None
    routing: Optional[RoutingDecision] = None

    # Diagnostics
    parser_used: Optional[str] = None
    ocr_used: bool = False
    processing_duration_ms: float = 0.0
    warnings: list[str] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)
