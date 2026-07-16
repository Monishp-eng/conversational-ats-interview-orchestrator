from __future__ import annotations
import uuid
from datetime import datetime
from pydantic import BaseModel, Field
from typing import Optional

from resume_ingestion.models.provenance import FieldProvenance
from resume_ingestion.models.confidence import ExtractionConfidence


class DocumentMetadata(BaseModel):
    original_filename: str
    mime_type: str
    file_size_bytes: int
    file_hash: str  # SHA-256
    page_count: int = 0
    processed_at: str = Field(default_factory=lambda: datetime.utcnow().isoformat())
    processing_duration_ms: float = 0.0


class PersonalInfo(BaseModel):
    full_name: Optional[str] = None
    summary: Optional[str] = None


class ContactInfo(BaseModel):
    email: Optional[str] = None
    phone: Optional[str] = None
    location: Optional[str] = None
    linkedin: Optional[str] = None
    github: Optional[str] = None
    portfolio: Optional[str] = None
    other_links: list[str] = Field(default_factory=list)


class Education(BaseModel):
    institution: Optional[str] = None
    degree: Optional[str] = None
    field_of_study: Optional[str] = None
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    gpa: Optional[str] = None
    honors: Optional[str] = None
    description: Optional[str] = None


class Experience(BaseModel):
    company: Optional[str] = None
    title: Optional[str] = None
    location: Optional[str] = None
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    is_current: bool = False
    duration_months: Optional[int] = None
    description: Optional[str] = None
    technologies: list[str] = Field(default_factory=list)


class Project(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    url: Optional[str] = None
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    technologies: list[str] = Field(default_factory=list)


class SkillSet(BaseModel):
    technical: list[str] = Field(default_factory=list)
    soft: list[str] = Field(default_factory=list)
    tools: list[str] = Field(default_factory=list)
    frameworks: list[str] = Field(default_factory=list)
    languages: list[str] = Field(default_factory=list)  # programming languages
    databases: list[str] = Field(default_factory=list)
    cloud: list[str] = Field(default_factory=list)
    other: list[str] = Field(default_factory=list)


class Certification(BaseModel):
    name: Optional[str] = None
    issuer: Optional[str] = None
    date_obtained: Optional[str] = None
    expiry_date: Optional[str] = None
    credential_id: Optional[str] = None
    url: Optional[str] = None


class Language(BaseModel):
    name: Optional[str] = None
    proficiency: Optional[str] = None  # native, fluent, intermediate, basic


class Achievement(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    date: Optional[str] = None


class Publication(BaseModel):
    title: Optional[str] = None
    authors: Optional[str] = None
    venue: Optional[str] = None
    date: Optional[str] = None
    url: Optional[str] = None
    doi: Optional[str] = None


class VolunteerExperience(BaseModel):
    organization: Optional[str] = None
    role: Optional[str] = None
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    description: Optional[str] = None


class CareerGap(BaseModel):
    start_date: str
    end_date: str
    duration_months: int


class OverlappingJob(BaseModel):
    job_a: str  # company - title
    job_b: str
    overlap_months: int


class CareerSummary(BaseModel):
    total_experience_months: int = 0
    total_experience_years: float = 0.0
    career_span_months: int = 0
    number_of_positions: int = 0
    career_gaps: list[CareerGap] = Field(default_factory=list)
    overlapping_jobs: list[OverlappingJob] = Field(default_factory=list)


class CandidateProfile(BaseModel):
    """Versioned CandidateProfile - the sole output of the Resume Ingestion Agent."""
    schema_version: str = "1.0.0"
    parser_version: str = "1.0.0"
    extraction_version: str = "1.0.0"
    profile_id: str = Field(default_factory=lambda: str(uuid.uuid4()))

    metadata: DocumentMetadata
    personal_info: PersonalInfo = Field(default_factory=PersonalInfo)
    contact_info: ContactInfo = Field(default_factory=ContactInfo)
    education: list[Education] = Field(default_factory=list)
    experience: list[Experience] = Field(default_factory=list)
    projects: list[Project] = Field(default_factory=list)
    skills: SkillSet = Field(default_factory=SkillSet)
    certifications: list[Certification] = Field(default_factory=list)
    languages: list[Language] = Field(default_factory=list)
    achievements: list[Achievement] = Field(default_factory=list)
    publications: list[Publication] = Field(default_factory=list)
    volunteer_experience: list[VolunteerExperience] = Field(default_factory=list)

    career_summary: CareerSummary = Field(default_factory=CareerSummary)
    confidence: ExtractionConfidence = Field(default_factory=ExtractionConfidence)
    provenance: dict[str, FieldProvenance] = Field(default_factory=dict)
