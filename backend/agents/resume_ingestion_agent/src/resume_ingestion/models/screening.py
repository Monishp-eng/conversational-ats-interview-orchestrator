"""
Pydantic models for the ATS Screening pipeline.
These are separate from the extraction CandidateProfile models to keep
screening concerns cleanly decoupled from ingestion concerns.
"""
from __future__ import annotations
from enum import Enum
from typing import Optional, Any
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


class CategoryScore(BaseModel):
    score: float = Field(ge=0.0, le=100.0, default=0.0)
    weight: float = 0.1
    explanation: str = ""
    recommendations: list[str] = Field(default_factory=list)


class DetailedATSScoring(BaseModel):
    formatting: CategoryScore = Field(default_factory=CategoryScore)
    contact_info: CategoryScore = Field(default_factory=CategoryScore)
    skills: CategoryScore = Field(default_factory=CategoryScore)
    experience: CategoryScore = Field(default_factory=CategoryScore)
    projects: CategoryScore = Field(default_factory=CategoryScore)
    education: CategoryScore = Field(default_factory=CategoryScore)
    achievements: CategoryScore = Field(default_factory=CategoryScore)
    grammar: CategoryScore = Field(default_factory=CategoryScore)
    readability: CategoryScore = Field(default_factory=CategoryScore)
    keywords: CategoryScore = Field(default_factory=CategoryScore)


class JDMatchDetails(BaseModel):
    overall_match_score: float = Field(ge=0.0, le=100.0, default=0.0)
    technical_skills_match: list[str] = Field(default_factory=list)
    preferred_skills_match: list[str] = Field(default_factory=list)
    missing_skills: list[str] = Field(default_factory=list)
    experience_match: bool = False
    education_match: bool = False
    certification_match: list[str] = Field(default_factory=list)
    semantic_similarity: float = 0.0
    keyword_coverage: float = 0.0
    career_progression: str = "Standard"
    confidence_score: float = 1.0
    gap_analysis: GapAnalysis = Field(default_factory=GapAnalysis)
    recommendations: list[str] = Field(default_factory=list)


class ATSScore(BaseModel):
    """Detailed ATS score breakdown."""
    overall: float = Field(ge=0.0, le=100.0, description="Composite ATS score 0-100")
    skills_score: float = Field(ge=0.0, le=100.0, default=0.0)
    experience_score: float = Field(ge=0.0, le=100.0, default=0.0)
    education_score: float = Field(ge=0.0, le=100.0, default=0.0)
    keyword_match_score: float = Field(ge=0.0, le=100.0, default=0.0)
    reasoning: Optional[str] = None     # LLM-generated explanation
    detailed_scoring: Optional[DetailedATSScoring] = None
    job_match_details: Optional[JDMatchDetails] = None
    skill_gap: Optional[dict] = Field(default=None, description="Raw skill gap data for downstream use")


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
    jd_text: str = Field(min_length=10, description="Job Description text")
    enable_ocr: bool = True


# --- Production-Grade Additions ---

class DocumentQualityMetrics(BaseModel):
    resolution: str = "unknown"
    dpi: int = 300
    rotation: float = 0.0
    skew_angle: float = 0.0
    warnings: list[str] = Field(default_factory=list)


class DocumentQuality(BaseModel):
    score: float = Field(ge=0.0, le=100.0, default=100.0)
    metrics: DocumentQualityMetrics = Field(default_factory=DocumentQualityMetrics)
    explanation: str = "Optimal quality"


class QualityCategoryScores(BaseModel):
    formatting_consistency: float = 0.0
    section_organization: float = 0.0
    contact_info_completeness: float = 0.0
    education_completeness: float = 0.0
    experience_completeness: float = 0.0
    skills_coverage: float = 0.0
    project_quality: float = 0.0
    achievement_visibility: float = 0.0
    resume_structure: float = 0.0
    overall_presentation: float = 0.0


class ResumeQualityAnalysis(BaseModel):
    overall_score: float = Field(ge=0.0, le=100.0)
    category_scores: QualityCategoryScores
    weighted_breakdown: dict[str, float] = Field(default_factory=dict)


class GrammarAnalysis(BaseModel):
    grammar_score: float = Field(ge=0.0, le=100.0)
    issue_count: int = 0
    confidence: float = Field(ge=0.0, le=1.0)


class ReadabilityMetrics(BaseModel):
    flesch_reading_ease: float = 0.0
    avg_sentence_length_words: float = 0.0
    paragraph_count: int = 0
    avg_paragraph_length_sentences: float = 0.0
    bullet_consistency_ratio: float = 0.0
    text_density_char_per_page: float = 0.0


class ReadabilityAnalysis(BaseModel):
    readability_score: float = Field(ge=0.0, le=100.0)
    metrics: ReadabilityMetrics
    confidence: float = Field(ge=0.0, le=1.0)


class SkillGapAnalysis(BaseModel):
    matching_skills: list[str] = Field(default_factory=list)
    partial_matches: dict[str, list[str]] = Field(default_factory=dict)
    missing_mandatory_skills: list[str] = Field(default_factory=list)
    missing_preferred_skills: list[str] = Field(default_factory=list)


class ATSScoringResult(BaseModel):
    ats_score: float = Field(ge=0.0, le=100.0)
    keyword_match: float = Field(ge=0.0, le=100.0)
    semantic_match: float = Field(ge=0.0, le=100.0)
    matching_skills: list[str] = Field(default_factory=list)
    missing_skills: list[str] = Field(default_factory=list)
    critical_skill_gaps: list[str] = Field(default_factory=list)
    ats_confidence: float = Field(ge=0.0, le=1.0)


class RoutingOutcome(BaseModel):
    status: str
    explanation: str
    thresholds: dict[str, float] = Field(default_factory=dict)


class ErrorDetail(BaseModel):
    code: str
    severity: str
    description: str
    recommended_action: str
    retryable: bool
    support_reference: str


class ScreenResponse(BaseModel):
    """Complete output of the screening endpoint."""
    success: bool = True
    request_id: Optional[str] = None

    # Parsed resume fields
    candidate_name: Optional[str] = None
    candidate_email: Optional[str] = None
    resume_text_preview: Optional[str] = Field(
        default=None,
        description="First 500 chars of extracted resume text for audit"
    )

    # Scoring (legacy compatibility fields)
    ats_score: Optional[ATSScore] = None
    gap_analysis: Optional[GapAnalysis] = None
    routing: Optional[RoutingDecision] = None

    # Diagnostics & Platform Grading
    parser_used: Optional[str] = None
    parser_version: str = "1.0.0"
    ocr_used: bool = False
    ocr_confidence: float = 1.0
    parser_confidence: float = 1.0
    document_quality_score: float = 100.0
    resume_completeness_score: float = 100.0
    overall_resume_score: float = 100.0
    warnings: list[str] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)
    processing_duration_ms: float = 0.0

    # Enterprise-grade details
    document_quality: Optional[DocumentQuality] = None
    ats_score_details: Optional[DetailedATSScoring] = None
    job_match_details: Optional[JDMatchDetails] = None
    error_details: Optional[ErrorDetail] = None

    # New production structured formats
    ats_scoring: Optional[ATSScoringResult] = None
    resume_quality: Optional[ResumeQualityAnalysis] = None
    grammar: Optional[GrammarAnalysis] = None
    readability: Optional[ReadabilityAnalysis] = None
    skill_gap: Optional[SkillGapAnalysis] = None
    routing_decision: Optional[RoutingOutcome] = None
