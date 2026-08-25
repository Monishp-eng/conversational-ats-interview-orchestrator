from sqlalchemy import Column, String, Float, DateTime, ForeignKey, Text, Integer, Boolean, JSON
from sqlalchemy.orm import declarative_base, relationship
from sqlalchemy.sql import func
import uuid

Base = declarative_base()

def generate_uuid():
    return str(uuid.uuid4())

class Candidate(Base):
    __tablename__ = 'candidates'

    id = Column(String(36), primary_key=True, default=generate_uuid)
    email = Column(String(255), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)
    full_name = Column(String(255), nullable=False)
    role = Column(String(100), default="candidate")
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    resumes = relationship("Resume", back_populates="candidate", cascade="all, delete-orphan")
    sessions = relationship("InterviewSession", back_populates="candidate", cascade="all, delete-orphan")


class Resume(Base):
    __tablename__ = 'resumes'

    id = Column(String(36), primary_key=True, default=generate_uuid)
    candidate_id = Column(String(36), ForeignKey('candidates.id', ondelete='CASCADE'), nullable=False, index=True)
    file_path = Column(String(512), nullable=True)
    status = Column(String(50), default="Pending") # "Pending", "Accepted", "Rejected"
    ats_score = Column(Float, nullable=True)
    parsed_json = Column(JSON, nullable=True) # match_reasons, skill_gaps
    raw_text = Column(Text, nullable=True)
    upload_batch_id = Column(String(36), ForeignKey('upload_batches.id', ondelete='SET NULL'), nullable=True, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    candidate = relationship("Candidate", back_populates="resumes")
    upload_batch = relationship("UploadBatch", back_populates="resumes")


class CandidateProfile(Base):
    __tablename__ = 'candidate_profiles'

    id = Column(String(36), primary_key=True, default=generate_uuid)
    candidate_id = Column(String(36), ForeignKey('candidates.id', ondelete='CASCADE'), nullable=False, unique=True, index=True)
    profile_json = Column(JSON, nullable=False) # skills, projects, experience, education, certifications
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class InterviewSession(Base):
    __tablename__ = 'interview_sessions'

    id = Column(String(36), primary_key=True, default=generate_uuid)
    candidate_id = Column(String(36), ForeignKey('candidates.id', ondelete='CASCADE'), nullable=False, index=True)
    application_id = Column(String(36), ForeignKey('applications.id', ondelete='SET NULL'), nullable=True, index=True)
    status = Column(String(50), default="Active") # "Active", "Completed", "Flagged"
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    candidate = relationship("Candidate", back_populates="sessions")
    application = relationship("Application", back_populates="sessions")
    plans = relationship("InterviewPlan", back_populates="session", cascade="all, delete-orphan")
    messages = relationship("Message", back_populates="session", cascade="all, delete-orphan")
    evaluations = relationship("EvaluationResult", back_populates="session", cascade="all, delete-orphan")
    telemetry_events = relationship("TelemetryEvent", back_populates="session", cascade="all, delete-orphan")


class InterviewPlan(Base):
    __tablename__ = 'interview_plans'

    id = Column(String(36), primary_key=True, default=generate_uuid)
    session_id = Column(String(36), ForeignKey('interview_sessions.id', ondelete='CASCADE'), nullable=False, unique=True, index=True)
    steps_order_json = Column(JSON, nullable=False) # List of step names
    current_step_index = Column(Integer, default=0)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    session = relationship("InterviewSession", back_populates="plans")


class Message(Base):
    __tablename__ = 'messages'

    id = Column(String(36), primary_key=True, default=generate_uuid)
    session_id = Column(String(36), ForeignKey('interview_sessions.id', ondelete='CASCADE'), nullable=False, index=True)
    sender = Column(String(50), nullable=False) # "candidate" or "interviewer"
    content = Column(Text, nullable=False)
    audio_url = Column(String(512), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    session = relationship("InterviewSession", back_populates="messages")


class EvaluationResult(Base):
    __tablename__ = 'evaluation_results'

    id = Column(String(36), primary_key=True, default=generate_uuid)
    session_id = Column(String(36), ForeignKey('interview_sessions.id', ondelete='CASCADE'), nullable=False, unique=True, index=True)
    
    # Segment Scores
    resume_score = Column(Float, default=0.0)
    technical_score = Column(Float, default=0.0)
    communication_score = Column(Float, default=0.0)
    integrity_score = Column(Float, default=100.0)
    overall_score = Column(Float, default=0.0)
    
    # Reports & Decisions
    final_decision = Column(String(50), nullable=True) # "Hire", "Strong Hire", "Hold", "Reject"
    report_json = Column(JSON, nullable=True) # detailed feedback logs
    report_url = Column(String(512), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    session = relationship("InterviewSession", back_populates="evaluations")


class TelemetryEvent(Base):
    __tablename__ = 'telemetry_events'

    id = Column(String(36), primary_key=True, default=generate_uuid)
    session_id = Column(String(36), ForeignKey('interview_sessions.id', ondelete='CASCADE'), nullable=False, index=True)
    event_type = Column(String(50), nullable=False) # "tab_switch", "blur", "copy_paste", "idle"
    timestamp = Column(DateTime(timezone=True), nullable=False)
    duration_seconds = Column(Integer, default=0)

    # Relationships
    session = relationship("InterviewSession", back_populates="telemetry_events")


class EmailLog(Base):
    __tablename__ = 'email_logs'

    id = Column(String(36), primary_key=True, default=generate_uuid)
    session_id = Column(String(36), ForeignKey('interview_sessions.id', ondelete='SET NULL'), nullable=True, index=True)
    recipient_email = Column(String(255), nullable=False)
    subject = Column(String(255), nullable=False)
    template_name = Column(String(100), nullable=False)
    template_data = Column(JSON, nullable=True)
    status = Column(String(50), default="pending") # "pending", "sent", "failed"
    error_message = Column(Text, nullable=True)
    sent_at = Column(DateTime(timezone=True), server_default=func.now())


class Job(Base):
    __tablename__ = 'jobs'

    id = Column(String(36), primary_key=True, default=generate_uuid)
    title = Column(String(255), nullable=False)
    department = Column(String(255), nullable=True)
    location = Column(String(255), nullable=True)
    description = Column(Text, nullable=False) # JD text
    status = Column(String(50), default="Active") # Active, Closed, Draft
    creator = Column(String(255), nullable=True)
    version = Column(Integer, default=1)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    criteria = relationship("JobCriteria", back_populates="job", cascade="all, delete-orphan")
    applications = relationship("Application", back_populates="job", cascade="all, delete-orphan")
    ranking_runs = relationship("RankingRun", back_populates="job", cascade="all, delete-orphan")


class JobCriteria(Base):
    __tablename__ = 'job_criteria'

    id = Column(String(36), primary_key=True, default=generate_uuid)
    job_id = Column(String(36), ForeignKey('jobs.id', ondelete='CASCADE'), nullable=False, index=True)
    version = Column(Integer, default=1) # maps to job version
    required_skills = Column(JSON, nullable=True) # list of strings
    preferred_skills = Column(JSON, nullable=True) # list of strings
    min_experience = Column(Float, default=0.0) # years
    requirements = Column(JSON, nullable=True) # dict of education/certs
    score_weights = Column(JSON, nullable=True) # dict of weights

    # Relationships
    job = relationship("Job", back_populates="criteria")


class UploadBatch(Base):
    __tablename__ = 'upload_batches'

    id = Column(String(36), primary_key=True, default=generate_uuid)
    uploader = Column(String(255), nullable=True)
    status = Column(String(50), default="Parsing") # Parsing, Completed, Failed
    total_count = Column(Integer, default=0)
    complete_count = Column(Integer, default=0)
    failed_count = Column(Integer, default=0)
    error_list = Column(JSON, nullable=True) # list of dicts with filename and error
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    # Relationships
    resumes = relationship("Resume", back_populates="upload_batch")


class Application(Base):
    __tablename__ = 'applications'

    id = Column(String(36), primary_key=True, default=generate_uuid)
    candidate_id = Column(String(36), ForeignKey('candidates.id', ondelete='CASCADE'), nullable=False, index=True)
    resume_id = Column(String(36), ForeignKey('resumes.id', ondelete='CASCADE'), nullable=False, index=True)
    job_id = Column(String(36), ForeignKey('jobs.id', ondelete='CASCADE'), nullable=False, index=True)
    stage = Column(String(50), default="Applied") # Applied, Ranked, Interview Invited, Interviewing, Completed, Rejected
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    candidate = relationship("Candidate")
    resume = relationship("Resume")
    job = relationship("Job", back_populates="applications")
    ranking_results = relationship("RankingResult", back_populates="application", cascade="all, delete-orphan")
    invitations = relationship("InterviewInvitation", back_populates="application", cascade="all, delete-orphan")
    sessions = relationship("InterviewSession", back_populates="application")


class RankingRun(Base):
    __tablename__ = 'ranking_runs'

    id = Column(String(36), primary_key=True, default=generate_uuid)
    job_id = Column(String(36), ForeignKey('jobs.id', ondelete='CASCADE'), nullable=False, index=True)
    job_version = Column(Integer, default=1)
    settings_used = Column(JSON, nullable=True) # weights, criteria
    status = Column(String(50), default="Pending") # Pending, Running, Completed, Failed
    requested_at = Column(DateTime(timezone=True), server_default=func.now())
    completed_at = Column(DateTime(timezone=True), nullable=True)

    # Relationships
    job = relationship("Job", back_populates="ranking_runs")
    results = relationship("RankingResult", back_populates="ranking_run", cascade="all, delete-orphan")


class RankingResult(Base):
    __tablename__ = 'ranking_results'

    id = Column(String(36), primary_key=True, default=generate_uuid)
    ranking_run_id = Column(String(36), ForeignKey('ranking_runs.id', ondelete='CASCADE'), nullable=False, index=True)
    application_id = Column(String(36), ForeignKey('applications.id', ondelete='CASCADE'), nullable=False, index=True)
    rank = Column(Integer, nullable=False)
    score = Column(Float, nullable=False)
    breakdown = Column(JSON, nullable=False) # weights, criteria score
    skill_gaps = Column(JSON, nullable=True) # list of missing skills
    reasons = Column(JSON, nullable=True) # strengths, weaknesses list
    evidence = Column(JSON, nullable=True) # snippets from resume
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    ranking_run = relationship("RankingRun", back_populates="results")
    application = relationship("Application", back_populates="ranking_results")


class InterviewInvitation(Base):
    __tablename__ = 'interview_invitations'

    id = Column(String(36), primary_key=True, default=generate_uuid)
    application_id = Column(String(36), ForeignKey('applications.id', ondelete='CASCADE'), nullable=False, index=True)
    token_hash = Column(String(255), unique=True, nullable=False, index=True)
    status = Column(String(50), default="Pending") # Pending, Opened, Completed, Expired, Revoked
    expires_at = Column(DateTime(timezone=True), nullable=False)
    sent_at = Column(DateTime(timezone=True), server_default=func.now())
    opened_at = Column(DateTime(timezone=True), nullable=True)
    revoked_at = Column(DateTime(timezone=True), nullable=True)

    # Relationships
    application = relationship("Application", back_populates="invitations")


class AuditLog(Base):
    __tablename__ = 'audit_logs'

    id = Column(String(36), primary_key=True, default=generate_uuid)
    user_email = Column(String(255), nullable=True) # recruiter
    action = Column(String(255), nullable=False) # "rank", "shortlist", "invite", "reject", "override"
    details = Column(JSON, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


