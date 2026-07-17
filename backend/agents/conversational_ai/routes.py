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
            candidate_transcript=payload.candidate_transcript,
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

@router.post("/upload-recording")
async def upload_recording(
    session_id: str = Form(...),
    video: UploadFile = File(...),
    db: Session = Depends(get_db)
):
    """
    Saves candidate full interview video recording to disk.
    """
    try:
        import os
        recordings_dir = os.path.join(os.path.dirname(__file__), "recordings")
        os.makedirs(recordings_dir, exist_ok=True)
        filename = video.filename or f"interview_{session_id}.webm"
        file_path = os.path.join(recordings_dir, f"{session_id}_{filename}")
        contents = await video.read()
        with open(file_path, "wb") as f:
            f.write(contents)
        return {"status": "success", "file_path": file_path, "message": "Recording uploaded successfully."}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to upload recording: {str(exc)}") from exc

