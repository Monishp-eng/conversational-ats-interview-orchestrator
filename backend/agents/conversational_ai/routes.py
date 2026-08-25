from uuid import uuid4
from fastapi import APIRouter, File, Form, HTTPException, UploadFile, Depends, Body, Header, BackgroundTasks
from sqlalchemy.orm import Session
from typing import Optional

from backend.shared.database.connection import get_db
from backend.agents.conversational_ai.schemas.request import StartInterviewRequest, TurnRequest
from backend.agents.conversational_ai.schemas.response import ConverseResponse, MemoryStateResponse
from backend.agents.conversational_ai.services.conversation_service import (
    process_conversation,
    start_interview_session,
    process_text_turn,
    get_session_memory
)

router = APIRouter(prefix="/api/v1/interview", tags=["converse"])

@router.post("/start", response_model=ConverseResponse)
async def start_interview(
    payload: StartInterviewRequest,
    db: Session = Depends(get_db)
) -> ConverseResponse:
    """
    Starts an adaptive voice interview session.
    Loads candidate profile, resume, and hidden planner objectives, returning a natural conversational greeting.
    NEVER exposes stage titles, objectives, or scores to the candidate UI.
    """
    session_id = payload.session_id or str(uuid4())
    candidate_id = payload.candidate_id or ""
    job_description_id = payload.job_description_id or "JD-SWE-AIML-EMEA-2026"

    try:
        return await start_interview_session(
            session_id=session_id,
            candidate_id=candidate_id,
            job_description_id=job_description_id,
            db=db
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to start interview: {str(exc)}") from exc

@router.post("/converse", response_model=ConverseResponse)
async def converse(
    session_id: str = Form(..., description="UUID string for the interview session"),
    audio: UploadFile = File(..., description="Candidate audio file upload"),
    x_typed_transcript: Optional[str] = Header(None, alias="X-Typed-Transcript"),
    background_tasks: BackgroundTasks = BackgroundTasks(),
    db: Session = Depends(get_db)
) -> ConverseResponse:
    if audio.filename == "bootstrap.wav":
        try:
            from backend.shared.models.db_models import InterviewSession
            from backend.agents.conversational_ai.services.conversation_service import start_interview_session
            session = db.query(InterviewSession).filter(InterviewSession.id == session_id).first()
            candidate_id = session.candidate_id if session else "cand-monish-default"
            return await start_interview_session(
                session_id=session_id,
                candidate_id=candidate_id,
                job_description_id="JD-SWE-AIML-EMEA-2026",
                db=db
            )
        except Exception as exc:
            raise HTTPException(status_code=500, detail=f"Failed to bootstrap session: {str(exc)}") from exc

    content_type = audio.content_type
    if content_type == "application/octet-stream" and audio.filename and audio.filename.endswith(".wav"):
        content_type = "audio/wav"
        audio.content_type = "audio/wav"

    if content_type not in (
        "audio/wav", "audio/x-wav", "audio/mpeg", "audio/mp3", "audio/x-m4a", "audio/x-mp3"
    ):
        raise HTTPException(status_code=400, detail=f"Unsupported audio content type: {audio.content_type}")

    try:
        return await process_conversation(
            session_id=session_id, 
            audio=audio, 
            db=db, 
            typed_transcript=x_typed_transcript,
            background_tasks=background_tasks
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Conductor turn failed: {str(exc)}") from exc

@router.post("/turn", response_model=ConverseResponse)
async def converse_turn(
    payload: TurnRequest,
    background_tasks: BackgroundTasks = BackgroundTasks(),
    db: Session = Depends(get_db)
) -> ConverseResponse:
    """
    Processes candidate text or WebSpeech API transcript turn without requiring file upload.
    Evaluates answer against resume + feedback, adapts difficulty, and returns ONE next question.
    """
    try:
        return await process_text_turn(
            session_id=payload.session_id,
            candidate_transcript=payload.get_transcript(),
            db=db,
            background_tasks=background_tasks
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Conductor turn failed: {str(exc)}") from exc

@router.get("/memory/{session_id}", response_model=MemoryStateResponse)
async def get_memory(
    session_id: str,
    db: Session = Depends(get_db)
) -> MemoryStateResponse:
    """
    Internal diagnostics endpoint: returns structured memory, strong/weak areas, and live evaluation signals.
    IMPORTANT: This endpoint is for internal/evaluation tracking ONLY and MUST NEVER be rendered on the candidate screen.
    """
    try:
        return get_session_memory(session_id=session_id, db=db)
    except Exception as exc:
        raise HTTPException(status_code=404, detail=f"Memory not found: {str(exc)}") from exc

from backend.shared.models.db_models import EvaluationResult, InterviewSession, Message, TelemetryEvent, Candidate

@router.post("/upload-recording")
async def upload_recording(
    session_id: str = Form(...),
    video: UploadFile = File(...),
    db: Session = Depends(get_db)
):
    """
    Saves candidate full interview video recording to disk and links it to the session.
    """
    try:
        import os
        recordings_dir = os.path.join(os.path.dirname(__file__), "recordings")
        os.makedirs(recordings_dir, exist_ok=True)
        filename = f"{session_id}_interview_recording.webm"
        file_path = os.path.join(recordings_dir, filename)
        contents = await video.read()
        with open(file_path, "wb") as f:
            f.write(contents)

        video_url = f"/recordings/{filename}"

        # Link video URL to EvaluationResult
        eval_res = db.query(EvaluationResult).filter(EvaluationResult.session_id == session_id).first()
        if eval_res:
            eval_res.report_url = video_url
            if eval_res.report_json and isinstance(eval_res.report_json, dict):
                eval_res.report_json["video_url"] = video_url
            db.commit()

        # Update session status
        session = db.query(InterviewSession).filter(InterviewSession.id == session_id).first()
        if session:
            session.status = "Completed"
            db.commit()

        return {
            "status": "success",
            "file_path": file_path,
            "video_url": video_url,
            "message": "Recording uploaded and stored in Recruiter Monitoring."
        }
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to upload recording: {str(exc)}") from exc


@router.get("/sessions")
async def get_all_sessions(db: Session = Depends(get_db)):
    """
    Returns list of all interview sessions with candidate details, status, and recordings.
    """
    try:
        import os
        recordings_dir = os.path.join(os.path.dirname(__file__), "recordings")
        sessions = db.query(InterviewSession).order_by(InterviewSession.created_at.desc()).all()
        results = []
        for s in sessions:
            cand = db.query(Candidate).filter(Candidate.id == s.candidate_id).first()
            eval_res = db.query(EvaluationResult).filter(EvaluationResult.session_id == s.id).first()
            violations = db.query(TelemetryEvent).filter(TelemetryEvent.session_id == s.id).count()
            msg_count = db.query(Message).filter(Message.session_id == s.id).count()
            
            # Check if video recording exists on disk
            rec_filename = f"{s.id}_interview_recording.webm"
            rec_exists = os.path.exists(os.path.join(recordings_dir, rec_filename))
            video_url = f"/recordings/{rec_filename}" if rec_exists else (eval_res.report_url if eval_res and eval_res.report_url else None)

            results.append({
                "session_id": s.id,
                "candidate_id": s.candidate_id,
                "candidate_name": cand.full_name if cand else "Candidate",
                "email": cand.email if cand else f"{s.candidate_id}@example.com",
                "status": s.status or "Active",
                "created_at": str(s.created_at) if s.created_at else "",
                "video_url": video_url,
                "has_recording": rec_exists or bool(video_url),
                "violations_count": violations,
                "messages_count": msg_count,
                "overall_score": eval_res.overall_score if eval_res else None,
                "decision": eval_res.final_decision if eval_res else None,
            })
        return results
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to fetch sessions: {str(exc)}") from exc


@router.get("/session/{session_id}/details")
async def get_session_monitoring_details(session_id: str, db: Session = Depends(get_db)):
    """
    Returns full transcript messages, telemetry events, and video recording info for a session.
    """
    try:
        import os
        recordings_dir = os.path.join(os.path.dirname(__file__), "recordings")
        session = db.query(InterviewSession).filter(InterviewSession.id == session_id).first()
        if not session:
            raise HTTPException(status_code=404, detail="Session not found")

        cand = db.query(Candidate).filter(Candidate.id == session.candidate_id).first()
        messages = db.query(Message).filter(Message.session_id == session_id).order_by(Message.created_at.asc()).all()
        telemetry = db.query(TelemetryEvent).filter(TelemetryEvent.session_id == session_id).order_by(TelemetryEvent.timestamp.desc()).all()
        eval_res = db.query(EvaluationResult).filter(EvaluationResult.session_id == session_id).first()

        rec_filename = f"{session_id}_interview_recording.webm"
        rec_exists = os.path.exists(os.path.join(recordings_dir, rec_filename))
        video_url = f"/recordings/{rec_filename}" if rec_exists else (eval_res.report_url if eval_res and eval_res.report_url else None)

        return {
            "session_id": session.id,
            "candidate_id": session.candidate_id,
            "candidate_name": cand.full_name if cand else "Candidate",
            "email": cand.email if cand else "",
            "status": session.status,
            "video_url": video_url,
            "has_recording": rec_exists or bool(video_url),
            "transcript": [
                {
                    "id": m.id,
                    "sender": m.sender,
                    "content": m.content,
                    "created_at": str(m.created_at) if m.created_at else ""
                } for m in messages
            ],
            "telemetry_events": [
                {
                    "event_type": t.event_type,
                    "duration_seconds": t.duration_seconds,
                    "timestamp": str(t.timestamp) if t.timestamp else ""
                } for t in telemetry
            ],
            "evaluation": {
                "overall_score": eval_res.overall_score if eval_res else None,
                "decision": eval_res.final_decision if eval_res else None,
                "technical_score": eval_res.technical_score if eval_res else None,
                "communication_score": eval_res.communication_score if eval_res else None,
                "integrity_score": eval_res.integrity_score if eval_res else None,
                "resume_score": eval_res.resume_score if eval_res else None,
                "summary": eval_res.report_json.get("summary", "") if eval_res and eval_res.report_json and isinstance(eval_res.report_json, dict) else ""
            } if eval_res else None
        }
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to fetch session details: {str(exc)}") from exc


