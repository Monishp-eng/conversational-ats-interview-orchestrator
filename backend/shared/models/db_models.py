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
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    candidate = relationship("Candidate", back_populates="resumes")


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
    status = Column(String(50), default="Active") # "Active", "Completed", "Flagged"
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    candidate = relationship("Candidate", back_populates="sessions")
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


