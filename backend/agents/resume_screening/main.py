import sys
import os
import uuid
import json
import logging
import hashlib
import secrets
from pathlib import Path
from tempfile import NamedTemporaryFile
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..")))

from fastapi import FastAPI, APIRouter, Depends, UploadFile, File, Form, HTTPException, status, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sqlalchemy.orm import Session

from backend.shared.config import settings
from backend.shared.database.connection import SessionLocal, get_db, engine
from backend.shared.models.db_models import (
    Base, Candidate, Resume, CandidateProfile, InterviewSession, EmailLog,
    EvaluationResult, UploadBatch, Job, Application, RankingRun, RankingResult, InterviewInvitation
)
from backend.shared.queue import enqueue_task, start_queue_worker
from backend.agents.conversational_ai.services.conversation_service import trigger_post_interview_pipeline

logger = logging.getLogger("resume_screening_agent")
app = FastAPI(title="Decoupled Ingestion & Ranking Agent Service")

import backend.shared.tasks
from backend.shared.tasks import _detect_ai_content
start_queue_worker()

allowed_origins = [
    "http://localhost:8080",
    "http://127.0.0.1:8080",
    "http://localhost:5173",
    "http://localhost:3000"
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

router = APIRouter()

# --- Request / Response Schemas ---

class CandidateItem(BaseModel):
    candidate_id: str
    full_name: str
    email: str
    phone: Optional[str] = None
    ats_score: Optional[float] = None
    status: str
    resume_summary: Optional[str] = None
    skills: List[str] = []
    projects: List[Dict[str, Any]] = []
    experience: List[Dict[str, Any]] = []
    education: List[Dict[str, Any]] = []
    interview_session_id: Optional[str] = None
    interview_link: Optional[str] = None
    email_status: Optional[str] = None
    overall_score: Optional[float] = None
    hiring_recommendation: Optional[str] = None
    ats_breakdown: Dict[str, Any] = {}
    ai_content_score: float = 0.0
    ai_content_level: str = "Low"
    ai_content_signals: List[str] = []
    explainable_scoring: Dict[str, Any] = {}
    skill_score: float = 0.0
    experience_score: float = 0.0
    project_score: float = 0.0
    job_title: Optional[str] = None
    application_id: Optional[str] = None

class CandidatesListResponse(BaseModel):
    candidates: List[CandidateItem]

class BatchCreateResponse(BaseModel):
    batch_id: str
    status: str
    total_count: int

class BatchStatusResponse(BaseModel):
    batch_id: str
    uploader: Optional[str]
    status: str
    total_count: int
    complete_count: int
    failed_count: int
    error_list: Optional[List[Dict[str, Any]]]
    created_at: str

class RankingRunRequest(BaseModel):
    batch_id: str

class RankingRunResponse(BaseModel):
    ranking_run_id: str
    status: str
    job_version: int

class RankingResultItem(BaseModel):
    rank: int
    score: float
    candidate_name: str
    candidate_email: str
    application_id: str
    candidate_id: str
    breakdown: Dict[str, Any]
    skill_gaps: List[str]
    reasons: Dict[str, Any]
    evidence: List[str]
    invite_token: Optional[str] = None
    ai_content_score: Optional[float] = 0.0
    ai_content_level: Optional[str] = "Low"
    ai_content_signals: Optional[List[str]] = []

class RankingResultsListResponse(BaseModel):
    total: int
    job_title: str
    job_version: int
    results: List[RankingResultItem]

class BulkInviteRequest(BaseModel):
    application_ids: List[str]
    expires_in_hours: Optional[int] = 48
    frontend_origin: Optional[str] = "http://localhost:5173"

class BulkInviteResponse(BaseModel):
    invited_count: int
    status: str

class InviteValidationResponse(BaseModel):
    valid: bool
    candidate_name: str
    job_title: str
    expires_at: str
    session_id: str

class InviteStartResponse(BaseModel):
    status: str
    session_id: str
    candidate_id: str
    interview_url: str

# Helper to hash tokens
def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()

# --- Endpoint Handlers ---

@router.post("/api/v1/upload-batches", response_model=BatchCreateResponse)
async def create_upload_batch(
    files: List[UploadFile] = File(...),
    db: Session = Depends(get_db)
):
    """
    Ingestion Endpoint:
    Accepts multiple resume files, registers an UploadBatch, 
    and spawns background parsing tasks concurrently.
    """
    if not files:
        raise HTTPException(status_code=400, detail="No files uploaded.")
        
    batch_id = str(uuid.uuid4())
    db_batch = UploadBatch(
        id=batch_id,
        uploader="recruiter@ai-ats.com",
        status="Parsing",
        total_count=len(files),
        complete_count=0,
        failed_count=0,
        error_list=[]
    )
    
    try:
        db.add(db_batch)
        db.commit()
    except Exception as e:
        logger.error(f"Failed to create batch: {e}")
        raise HTTPException(status_code=500, detail="Database write error.")
        
    # Queue each file task concurrently
    for file in files:
        # Save uploaded file to temp file
        suffix = Path(file.filename or "").suffix or ".pdf"
        with NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            content = await file.read()
            tmp.write(content)
            tmp_path = tmp.name
            
        payload = {
            "batch_id": batch_id,
            "temp_file_path": tmp_path,
            "original_filename": file.filename or "resume.pdf"
        }
        
        enqueue_task("parse_resume_task", payload)
        
    return BatchCreateResponse(
        batch_id=batch_id,
        status="Parsing",
        total_count=len(files)
    )

@router.get("/api/v1/upload-batches/{id}", response_model=BatchStatusResponse)
async def get_upload_batch(id: str, db: Session = Depends(get_db)):
    batch = db.query(UploadBatch).filter(UploadBatch.id == id).first()
    if not batch:
        raise HTTPException(status_code=404, detail="Upload batch not found.")
        
    return BatchStatusResponse(
        batch_id=batch.id,
        uploader=batch.uploader,
        status=batch.status,
        total_count=batch.total_count,
        complete_count=batch.complete_count,
        failed_count=batch.failed_count,
        error_list=batch.error_list or [],
        created_at=batch.created_at.isoformat() if batch.created_at else ""
    )

@router.post("/api/v1/jobs/{jobId}/ranking-runs", response_model=RankingRunResponse)
async def create_ranking_run(
    jobId: str,
    payload: RankingRunRequest,
    db: Session = Depends(get_db)
):
    """
    Ranking Endpoint:
    Triggers a background ranking run comparing resumes from an Ingestion Batch 
    against a specific Job's current version criteria.
    """
    job = db.query(Job).filter(Job.id == jobId).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job description not found.")
        
    batch = db.query(UploadBatch).filter(UploadBatch.id == payload.batch_id).first()
    if not batch:
        raise HTTPException(status_code=404, detail="Ingestion batch not found.")
        
    run_id = str(uuid.uuid4())
    db_run = RankingRun(
        id=run_id,
        job_id=job.id,
        job_version=job.version,
        settings_used={},
        status="Pending"
    )
    
    try:
        db.add(db_run)
        db.commit()
    except Exception as e:
        logger.error(f"Failed to create ranking run: {e}")
        raise HTTPException(status_code=500, detail="Database write error.")
        
    # Queue ranking task
    enqueue_task("rank_candidates_task", {
        "ranking_run_id": run_id,
        "batch_id": payload.batch_id
    })
    
    return RankingRunResponse(
        ranking_run_id=run_id,
        status="Pending",
        job_version=job.version
    )

@router.get("/api/v1/ranking-runs/{id}/results", response_model=RankingResultsListResponse)
async def get_ranking_results(id: str, db: Session = Depends(get_db)):
    run = db.query(RankingRun).filter(RankingRun.id == id).first()
    if not run:
        raise HTTPException(status_code=404, detail="Ranking run not found.")
        
    job = db.query(Job).filter(Job.id == run.job_id).first()
    results = db.query(RankingResult).filter(RankingResult.ranking_run_id == run.id).order_by(RankingResult.rank.asc()).all()
    
    items = []
    for r in results:
        app_rec = db.query(Application).filter(Application.id == r.application_id).first()
        cand = app_rec.candidate if app_rec else None
        invite = db.query(InterviewInvitation).filter(InterviewInvitation.application_id == r.application_id).first()
        invite_token = invite.token_hash if invite else None
        
        ai_score = (r.breakdown or {}).get("ai_content_score")
        ai_level = (r.breakdown or {}).get("ai_content_level")
        ai_signals = (r.breakdown or {}).get("ai_content_signals")
        
        if ai_score is None or ai_level is None:
            cand_profile = db.query(CandidateProfile).filter(CandidateProfile.candidate_id == (cand.id if cand else "")).first()
            resume_rec = app_rec.resume if app_rec else None
            detection = _detect_ai_content(cand_profile.profile_json if cand_profile else {}, (resume_rec.raw_text or "") if resume_rec else "")
            ai_score = detection["ai_content_score"]
            ai_level = detection["ai_content_level"]
            ai_signals = detection["ai_content_signals"]
        
        items.append(RankingResultItem(
            rank=r.rank,
            score=r.score,
            candidate_name=cand.full_name if cand else "Unknown",
            candidate_email=cand.email if cand else "Unknown",
            application_id=r.application_id,
            candidate_id=cand.id if cand else "",
            breakdown=r.breakdown or {},
            skill_gaps=r.skill_gaps or [],
            reasons=r.reasons or {},
            evidence=r.evidence or [],
            invite_token=invite_token,
            ai_content_score=float(ai_score),
            ai_content_level=ai_level,
            ai_content_signals=ai_signals
        ))
        
    return RankingResultsListResponse(
        total=len(items),
        job_title=job.title if job else "Unknown",
        job_version=run.job_version,
        results=items
    )

@router.get("/api/v1/jobs/{jobId}/latest-ranking-results", response_model=RankingResultsListResponse)
async def get_latest_ranking_results(jobId: str, db: Session = Depends(get_db)):
    # Find the latest completed ranking run for this job
    run = db.query(RankingRun).filter(
        RankingRun.job_id == jobId,
        RankingRun.status == "Completed"
    ).order_by(RankingRun.requested_at.desc()).first()
    
    # If no completed run, fallback to any latest run
    if not run:
        run = db.query(RankingRun).filter(
            RankingRun.job_id == jobId
        ).order_by(RankingRun.requested_at.desc()).first()
        
    if not run:
        return RankingResultsListResponse(
            total=0,
            job_title="",
            job_version=1,
            results=[]
        )
        
    results = db.query(RankingResult).filter(RankingResult.ranking_run_id == run.id).order_by(RankingResult.rank.asc()).all()
    
    items = []
    for r in results:
        app_rec = db.query(Application).filter(Application.id == r.application_id).first()
        cand = app_rec.candidate if app_rec else None
        invite = db.query(InterviewInvitation).filter(InterviewInvitation.application_id == r.application_id).first()
        invite_token = invite.token_hash if invite else None
        
        ai_score = (r.breakdown or {}).get("ai_content_score")
        ai_level = (r.breakdown or {}).get("ai_content_level")
        ai_signals = (r.breakdown or {}).get("ai_content_signals")
        
        if ai_score is None or ai_level is None:
            cand_profile = db.query(CandidateProfile).filter(CandidateProfile.candidate_id == (cand.id if cand else "")).first()
            resume_rec = app_rec.resume if app_rec else None
            detection = _detect_ai_content(cand_profile.profile_json if cand_profile else {}, (resume_rec.raw_text or "") if resume_rec else "")
            ai_score = detection["ai_content_score"]
            ai_level = detection["ai_content_level"]
            ai_signals = detection["ai_content_signals"]
        
        items.append(RankingResultItem(
            rank=r.rank,
            score=r.score,
            candidate_name=cand.full_name if cand else "Unknown",
            candidate_email=cand.email if cand else "Unknown",
            application_id=r.application_id,
            candidate_id=cand.id if cand else "",
            breakdown=r.breakdown or {},
            skill_gaps=r.skill_gaps or [],
            reasons=r.reasons or {},
            evidence=r.evidence or [],
            invite_token=invite_token,
            ai_content_score=float(ai_score),
            ai_content_level=ai_level,
            ai_content_signals=ai_signals
        ))
        
    job = db.query(Job).filter(Job.id == run.job_id).first()
    return RankingResultsListResponse(
        total=len(items),
        job_title=job.title if job else "Unknown",
        job_version=run.job_version,
        results=items
    )

@router.post("/api/v1/applications/bulk-invite", response_model=BulkInviteResponse)
async def bulk_invite_candidates(payload: BulkInviteRequest, db: Session = Depends(get_db)):
    """
    Bulk Action Endpoint:
    Generates one-time secure hashed invite links for selected candidate applications,
    updates stages, and sends notification email concurrently.
    """
    invited_count = 0
    expires_in_hours = payload.expires_in_hours or 48
    origin = (payload.frontend_origin or "http://localhost:5173").rstrip("/")
    
    for app_id in payload.application_ids:
        app_rec = db.query(Application).filter(Application.id == app_id).first()
        if not app_rec:
            continue
            
        candidate = app_rec.candidate
        resume = app_rec.resume
        job = app_rec.job
        
        # Verify candidate email and parsed resume exists
        if not candidate or not candidate.email or not resume:
            continue
            
        # Check if invitation already exists to keep it idempotent
        existing_invite = db.query(InterviewInvitation).filter(
            InterviewInvitation.application_id == app_rec.id,
            InterviewInvitation.status == "Pending"
        ).first()
        if existing_invite:
            # Re-queue invitation email without creating duplicates
            invite_url = f"{origin}/#/interview/invite/{existing_invite.token_hash}"
            enqueue_task("send_invitation_email_task", {
                "invitation_id": existing_invite.id,
                "recipient_email": candidate.email,
                "invite_url": invite_url,
                "job_title": job.title
            })
            invited_count += 1
            continue
            
        # Create Interview Session in Preparing
        session_id = str(uuid.uuid4())
        session = InterviewSession(
            id=session_id,
            candidate_id=candidate.id,
            application_id=app_rec.id,
            status="Active" # In Graph, this matches Active or Preparing
        )
        db.add(session)
        
        # Create invitation token
        raw_token = secrets.token_urlsafe(32)
        token_hash_val = hash_token(raw_token)
        
        # We will expose the raw token in the link. The backend hashes it to lookup.
        # However, to support simple matching on both frontend hashes, we'll store hash_token(raw_token)
        # and match against it.
        expires_at_val = datetime.utcnow() + timedelta(hours=expires_in_hours)
        
        db_invite = InterviewInvitation(
            id=str(uuid.uuid4()),
            application_id=app_rec.id,
            token_hash=raw_token, # Send token directly for lookups
            status="Pending",
            expires_at=expires_at_val
        )
        db.add(db_invite)
        
        app_rec.stage = "Interview Invited"
        db.commit()
        
        # Enqueue background task to generate custom interview plans based on candidate profile & JD
        enqueue_task("generate_interview_plan_task", {"session_id": session_id})
        
        # Enqueue secure email sending
        invite_url = f"{origin}/#/interview/invite/{raw_token}"
        enqueue_task("send_invitation_email_task", {
            "invitation_id": db_invite.id,
            "recipient_email": candidate.email,
            "invite_url": invite_url,
            "job_title": job.title
        })
        
        invited_count += 1
        
    return BulkInviteResponse(
        invited_count=invited_count,
        status="success"
    )

@router.get("/api/v1/interview/invite/{token}", response_model=InviteValidationResponse)
async def validate_invite_token(token: str, db: Session = Depends(get_db)):
    # Query invitation by raw token (or hashed if preferred, we store raw_token value directly in token_hash)
    invite = db.query(InterviewInvitation).filter(InterviewInvitation.token_hash == token).first()
    if not invite:
        raise HTTPException(status_code=404, detail="Invitation link is invalid or has expired.")
        
    if invite.status in ("Completed", "Revoked") or invite.expires_at < datetime.utcnow():
        raise HTTPException(status_code=403, detail="This invitation link has expired or has already been used.")
        
    app_rec = invite.application
    candidate = app_rec.candidate
    job = app_rec.job
    
    # Get active session id
    session = db.query(InterviewSession).filter(
        InterviewSession.application_id == app_rec.id
    ).order_by(InterviewSession.created_at.desc()).first()
    
    if not session:
        raise HTTPException(status_code=404, detail="No active interview session linked to this invitation.")
        
    return InviteValidationResponse(
        valid=True,
        candidate_name=candidate.full_name if candidate else "Candidate",
        job_title=job.title if job else "Developer",
        expires_at=invite.expires_at.isoformat(),
        session_id=session.id
    )

@router.post("/api/v1/interview/invite/{token}/start", response_model=InviteStartResponse)
async def start_candidate_interview(token: str, db: Session = Depends(get_db)):
    invite = db.query(InterviewInvitation).filter(InterviewInvitation.token_hash == token).first()
    if not invite or invite.status in ("Completed", "Revoked") or invite.expires_at < datetime.utcnow():
        raise HTTPException(status_code=403, detail="Invitation is invalid, expired, or already completed.")
        
    app_rec = invite.application
    candidate = app_rec.candidate
    
    session = db.query(InterviewSession).filter(
        InterviewSession.application_id == app_rec.id
    ).order_by(InterviewSession.created_at.desc()).first()
    
    if not session:
        raise HTTPException(status_code=404, detail="Session not found.")
        
    invite.status = "Opened"
    invite.opened_at = datetime.utcnow()
    app_rec.stage = "Interviewing"
    db.commit()
    
    # Redirect to conductor static page
    interview_url = f"http://localhost:8000/static/index.html?session_id={session.id}&candidate_id={candidate.id}"
    
    return InviteStartResponse(
        status="success",
        session_id=session.id,
        candidate_id=candidate.id,
        interview_url=interview_url
    )

@router.post("/api/v1/interview/{sessionId}/complete")
async def complete_candidate_interview(
    sessionId: str,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db)
):
    session = db.query(InterviewSession).filter(InterviewSession.id == sessionId).first()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found.")
        
    session.status = "Completed"
    app_rec = session.application
    if app_rec:
        app_rec.stage = "Completed"
        
        # Lock the invitation token if it was opened
        invite = db.query(InterviewInvitation).filter(
            InterviewInvitation.application_id == app_rec.id
        ).first()
        if invite:
            invite.status = "Completed"
            
    db.commit()
    
    # Spawn post-interview evaluation pipeline in the background
    background_tasks.add_task(trigger_post_interview_pipeline, session.id, session.candidate_id)
    
    return {"status": "success", "message": "Interview completed, evaluation triggered."}

# --- Recruiter Candidates List Route ---

@router.get("/api/v1/resume/candidates", response_model=CandidatesListResponse)
async def list_candidates(db: Session = Depends(get_db)):
    candidates = db.query(Candidate).all()
    results = []
    
    for c in candidates:
        resume = db.query(Resume).filter(Resume.candidate_id == c.id).first()
        profile = db.query(CandidateProfile).filter(CandidateProfile.candidate_id == c.id).first()
        
        # Retrieve latest application/job details
        app_rec = db.query(Application).filter(Application.candidate_id == c.id).order_by(Application.created_at.desc()).first()
        
        status_val = app_rec.stage if app_rec else "Ingested"
        ats_score_val = resume.ats_score if resume else None
        summary_val = resume.parsed_json.get("resume_summary") if (resume and resume.parsed_json) else None
        
        # Link latest interview session
        session = db.query(InterviewSession).filter(InterviewSession.candidate_id == c.id).order_by(InterviewSession.created_at.desc()).first()
        
        skills_val = []
        projects_val = []
        experience_val = []
        education_val = []
        
        if profile and profile.profile_json:
            prof = profile.profile_json
            skills_val = prof.get("skills", [])
            projects_val = prof.get("projects", [])
            experience_val = prof.get("experience", [])
            education_val = prof.get("education", [])
            
        link_val = None
        email_status_val = "Not Sent"
        if session:
            link_val = f"http://localhost:8080/conductor_ui.html?session_id={session.id}&candidate_id={c.id}"
            elog = db.query(EmailLog).filter(EmailLog.session_id == session.id).first()
            if elog:
                email_status_val = elog.status.title()
                
        # If we have a ranking result for this application, use it to populate scores
        ranking_res = None
        if app_rec:
            ranking_res = db.query(RankingResult).filter(RankingResult.application_id == app_rec.id).first()
            
        overall_score_val = None
        recommendation_val = None
        ats_breakdown_val = {}
        ai_content_val = {}
        skill_score_val = 0.0
        experience_score_val = 0.0
        project_score_val = 0.0
        
        if ranking_res:
            ats_score_val = ranking_res.score
            ats_breakdown_val = ranking_res.breakdown or {}
            skill_score_val = ats_breakdown_val.get("required_skills_score", 0.0)
            experience_score_val = ats_breakdown_val.get("experience_score", 0.0)
            project_score_val = ats_breakdown_val.get("project_score", 0.0)
        elif resume and resume.parsed_json:
            ats_breakdown_val = resume.parsed_json.get("ats_breakdown", {})
            ai_content_val = resume.parsed_json.get("ai_content", {})
            skill_score_val = ats_breakdown_val.get("skill_coverage", 0.0)
            experience_score_val = ats_breakdown_val.get("experience_score", 0.0)
            project_score_val = ats_breakdown_val.get("project_relevance", 0.0)
            
        if session:
            eval_res = db.query(EvaluationResult).filter(EvaluationResult.session_id == session.id).first()
            if eval_res:
                overall_score_val = eval_res.overall_score
                recommendation_val = eval_res.final_decision
                if eval_res.overall_score > 0:
                    status_val = "Evaluation Generated"
                    
        results.append(CandidateItem(
            candidate_id=c.id,
            full_name=c.full_name,
            email=c.email,
            phone=resume.parsed_json.get("candidate_phone") if (resume and resume.parsed_json) else None,
            ats_score=ats_score_val,
            status=status_val,
            resume_summary=summary_val,
            skills=skills_val,
            projects=projects_val,
            experience=experience_val,
            education=education_val,
            interview_session_id=session.id if session else None,
            interview_link=link_val,
            email_status=email_status_val,
            overall_score=overall_score_val,
            hiring_recommendation=recommendation_val,
            ats_breakdown=ats_breakdown_val,
            ai_content_score=ai_content_val.get("score", 0.0) if ai_content_val else 0.0,
            ai_content_level=ai_content_val.get("level", "Low") if ai_content_val else "Low",
            ai_content_signals=ai_content_val.get("signals", []) if ai_content_val else [],
            skill_score=skill_score_val,
            experience_score=experience_score_val,
            project_score=project_score_val,
            job_title=app_rec.job.title if (app_rec and app_rec.job) else None,
            application_id=app_rec.id if app_rec else None
        ))
        
    # Sort candidates
    results.sort(key=lambda x: x.ats_score or 0.0, reverse=True)
    for i, item in enumerate(results):
        item.explainable_scoring = {"rank": i + 1}
        
    return CandidatesListResponse(candidates=results)

app.include_router(router)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8015)
