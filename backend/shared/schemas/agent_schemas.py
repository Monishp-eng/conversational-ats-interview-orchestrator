from pydantic import BaseModel, EmailStr, Field
from typing import List, Dict, Any, Optional
from datetime import datetime

# ==========================================
# 1. Authentication (Sherwin)
# ==========================================

class SignUpRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=6)
    full_name: str
    role: Optional[str] = None

class SignUpResponse(BaseModel):
    candidate_id: str
    email: EmailStr
    full_name: str
    status: str

class LoginRequest(BaseModel):
    email: EmailStr
    password: str

class CandidateInfo(BaseModel):
    id: str
    email: EmailStr
    full_name: str
    role: Optional[str] = "candidate"

class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    candidate: CandidateInfo


# ==========================================
# 2. Resume Screening (Sabareesh)
# ==========================================

class ScreenResponse(BaseModel):
    ats_score: float
    status: str  # "Accepted" or "Rejected"
    match_reasons: List[str]
    skill_gaps: List[str]
    raw_text: str


# ==========================================
# 3. Candidate Profile (Kiruthiga)
# ==========================================

class ProjectDetail(BaseModel):
    title: Optional[str] = "Project"
    description: Optional[str] = ""
    technologies: List[str] = []

class ExperienceDetail(BaseModel):
    company: Optional[str] = "Unknown"
    role: Optional[str] = "Developer"
    duration: Optional[str] = "Unknown"

class EducationDetail(BaseModel):
    degree: Optional[str] = "Degree"
    school: Optional[str] = "University"

class ProfileData(BaseModel):
    skills: List[str]
    projects: List[ProjectDetail]
    experience: List[ExperienceDetail]
    education: List[EducationDetail]
    certifications: List[str]

class GenerateProfileRequest(BaseModel):
    candidate_id: str
    raw_resume_text: str

class GenerateProfileResponse(BaseModel):
    candidate_id: str
    profile: ProfileData


# ==========================================
# 4. RAG Knowledge Base (Kiruthiga)
# ==========================================

class IngestRequest(BaseModel):
    document_title: str
    content: str
    category: str

class IngestResponse(BaseModel):
    status: str
    document_id: str
    chunks_count: int

class RetrieveRequest(BaseModel):
    query: str
    category: str
    top_k: int = 3

class RetrievalResult(BaseModel):
    text: str
    score: float

class RetrieveResponse(BaseModel):
    results: List[RetrievalResult]


# ==========================================
# 5. Interview Planner (Monish)
# ==========================================

class CreatePlanRequest(BaseModel):
    candidate_id: str
    job_description_id: str
    session_id: Optional[str] = None
    job_description: Optional[str] = None

class CreatePlanResponse(BaseModel):
    plan_id: str
    session_id: str
    candidate_summary: Optional[str] = ""
    technical_domains: Optional[List[str]] = []
    projects_to_explore: Optional[List[Dict[str, Any]]] = []
    competencies: Optional[List[Dict[str, Any]]] = []
    steps: List[Any]
    current_step_index: int = 0


# ==========================================
# 6. Conversational Interview (Monish)
# ==========================================

class ConverseResponse(BaseModel):
    session_id: str
    candidate_transcript: str
    interviewer_reply_text: str
    interviewer_reply_audio_url: Optional[str] = None
    is_current_step_complete: bool = False


# ==========================================
# 7. Technical Evaluation (Akshya)
# ==========================================

class TechnicalEvalRequest(BaseModel):
    session_id: str
    question: str
    candidate_answer: str
    grading_rubric: str

class CriteriaScores(BaseModel):
    correctness: float
    depth: float
    reasoning: float

class TechnicalEvalResponse(BaseModel):
    technical_score: float
    criteria: CriteriaScores
    feedback: str
    key_skills_verified: List[str]



# ==========================================
# 9. Communication, Integrity & Reporting (Ist)
# ==========================================

class TelemetryEventRequest(BaseModel):
    session_id: str
    event_type: str  # "tab_switch", "blur", "copy_paste", "idle"
    timestamp: datetime
    duration_seconds: int

class TelemetryEventResponse(BaseModel):
    status: str = "logged"
    integrity_violations_count: int

class TelemetryEvent(BaseModel):
    event_type: str
    duration_seconds: int

class SoftSkillsEvalRequest(BaseModel):
    session_id: str
    transcript: str
    telemetry_events: List[TelemetryEvent]

class SoftSkillsEvalResponse(BaseModel):
    communication_score: float
    communication_feedback: str
    integrity_score: float
    integrity_flags: List[str]
    is_flagged_for_review: bool

class GenerateReportRequest(BaseModel):
    session_id: str

class EvaluationScoresSummary(BaseModel):
    resume_score: float
    technical_score: float
    coding_score: float
    communication_score: float
    integrity_score: float

class GenerateReportResponse(BaseModel):
    session_id: str
    final_decision: str  # "Hire", "Strong Hire", "Hold", "Reject"
    overall_score: float
    scores: EvaluationScoresSummary
    summary: str
    report_url: str
    email_sent_to_candidate: bool
