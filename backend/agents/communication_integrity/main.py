import sys
import os
from datetime import datetime
import json
import logging
import requests
from typing import List, Dict, Any

from fastapi import FastAPI, Depends, HTTPException, status, WebSocket, WebSocketDisconnect
from sqlalchemy.orm import Session

# Add project root to sys.path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..")))

from backend.shared.config import settings
from backend.shared.database.connection import get_db
from backend.shared.models.db_models import TelemetryEvent, EvaluationResult, InterviewSession
from backend.shared.schemas.agent_schemas import (
    TelemetryEventRequest,
    TelemetryEventResponse,
    TelemetryEvent as PydanticTelemetryEvent,
    SoftSkillsEvalRequest,
    SoftSkillsEvalResponse
)

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("communication_integrity_agent")

app = FastAPI(
    title="Communication & Integrity Agent",
    description="Logs candidate telemetry events and grades professional soft skills using remote LLM",
    version="1.0.0"
)

SYSTEM_PROMPT = """You are an expert HR communication and soft-skills evaluator. Your job is to grade the candidate's communication based on the transcript of their interview.

You must evaluate the response on these criteria:
1. Fluency: Does the candidate speak smoothly without excessive stuttering or filler words?
2. Grammar & Vocabulary: Is the grammar accurate, and is their vocabulary rich and appropriate?
3. Professional Tone: Is their tone polite, confident, and professional?
4. Clarity: Are their arguments clear, concise, and structured?

You MUST respond with a raw JSON object. Do not include any markdown formatting, backticks, or extra text. The JSON object must strictly match this schema:
{
  "communication_score": float,
  "communication_feedback": "Detailed qualitative feedback highlighting their speaking style, vocabulary, grammar, and areas for improvement."
}"""

@app.get("/health")
def health_check():
    return {"status": "healthy", "model_server": settings.MODEL_SERVER_URL}

@app.post(
    "/api/v1/integrity/telemetry",
    response_model=TelemetryEventResponse,
    status_code=status.HTTP_200_OK
)
def log_telemetry_event(payload: TelemetryEventRequest, db: Session = Depends(get_db)):
    """
    Accepts browser telemetry events (tab switches, blurs, copy-pastes) and stores them in PostgreSQL.
    """
    logger.info(f"Logging telemetry event '{payload.event_type}' for session {payload.session_id}")
    
    # 1. Create DB row
    event = TelemetryEvent(
        session_id=payload.session_id,
        event_type=payload.event_type,
        timestamp=payload.timestamp,
        duration_seconds=payload.duration_seconds
    )
    db.add(event)
    
    try:
        db.commit()
    except Exception as e:
        db.rollback()
        logger.error(f"Failed to log telemetry event: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to save telemetry event to database"
        )
        
    # 2. Count total violations (tab_switch, blur, copy_paste) for the session so far
    violations_count = db.query(TelemetryEvent).filter(
        TelemetryEvent.session_id == payload.session_id,
        TelemetryEvent.event_type.in_(["tab_switch", "blur", "copy_paste"])
    ).count()
    
    return TelemetryEventResponse(
        status="logged",
        integrity_violations_count=violations_count
    )

@app.websocket("/api/v1/integrity/telemetry/ws/{session_id}")
async def telemetry_websocket(websocket: WebSocket, session_id: str, db: Session = Depends(get_db)):
    """
    WebSocket connection to receive real-time telemetry streaming from the candidate's browser.
    """
    await websocket.accept()
    logger.info(f"WebSocket connected for session: {session_id}")
    
    try:
        while True:
            # Receive text data
            data = await websocket.receive_text()
            logger.info(f"WebSocket received: {data}")
            
            try:
                event_data = json.loads(data)
                
                # Retrieve fields or fallback
                event_type = event_data.get("event_type")
                duration_seconds = event_data.get("duration_seconds", 0)
                timestamp_str = event_data.get("timestamp")
                
                if timestamp_str:
                    try:
                        timestamp = datetime.fromisoformat(timestamp_str.replace("Z", "+00:00"))
                    except Exception:
                        timestamp = datetime.utcnow()
                else:
                    timestamp = datetime.utcnow()
                
                if not event_type:
                    logger.warning("Websocket message missing 'event_type'")
                    continue
                
                # Log to PostgreSQL
                event = TelemetryEvent(
                    session_id=session_id,
                    event_type=event_type,
                    timestamp=timestamp,
                    duration_seconds=duration_seconds
                )
                db.add(event)
                db.commit()
                
                violations_count = db.query(TelemetryEvent).filter(
                    TelemetryEvent.session_id == session_id,
                    TelemetryEvent.event_type.in_(["tab_switch", "blur", "copy_paste"])
                ).count()
                
                # Send confirmation back
                await websocket.send_json({
                    "status": "logged",
                    "event_type": event_type,
                    "violations_count": violations_count
                })
                
            except json.JSONDecodeError:
                logger.error("Websocket received invalid JSON payload")
                await websocket.send_json({"status": "error", "message": "Invalid JSON payload"})
            except Exception as e:
                logger.error(f"Error processing websocket event: {e}")
                await websocket.send_json({"status": "error", "message": str(e)})
                
    except WebSocketDisconnect:
        logger.info(f"WebSocket disconnected for session: {session_id}")

@app.get("/api/v1/integrity/session/{session_id}")
@app.get("/api/v1/integrity/{session_id}")
@app.get("/api/v1/telemetry/{session_id}")
def get_telemetry_events(session_id: str, db: Session = Depends(get_db)):
    """
    Fetch all telemetry proctoring events for a specific interview session.
    """
    logger.info(f"Fetching telemetry events for session {session_id}")
    try:
        events = db.query(TelemetryEvent).filter(TelemetryEvent.session_id == session_id).order_by(TelemetryEvent.timestamp.desc()).all()
        return [
            {
                "id": e.id,
                "event_type": e.event_type,
                "timestamp": e.timestamp.isoformat() if e.timestamp else None,
                "duration_seconds": e.duration_seconds
            }
            for e in events
        ]
    except Exception as exc:
        logger.error(f"Failed to query telemetry events: {exc}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve telemetry events from database"
        )

@app.post(
    "/api/v1/eval/soft-skills",
    response_model=SoftSkillsEvalResponse,
    status_code=status.HTTP_200_OK
)
def evaluate_soft_skills(payload: SoftSkillsEvalRequest, db: Session = Depends(get_db)):
    """
    Grades soft-skills communication using LLM and computes the integrity score based on violations.
    Updates the session's EvaluationResult row.
    """
    session_id = payload.session_id
    logger.info(f"Starting soft skills evaluation for session: {session_id}")
    
    # 1. Fetch telemetry events from DB
    events = db.query(TelemetryEvent).filter(TelemetryEvent.session_id == session_id).all()
    
    tab_switch_count = 0
    blur_count = 0
    copy_paste_count = 0
    tab_switch_duration = 0
    
    for ev in events:
        if ev.event_type == "tab_switch":
            tab_switch_count += 1
            tab_switch_duration += ev.duration_seconds
        elif ev.event_type == "blur":
            blur_count += 1
        elif ev.event_type == "copy_paste":
            copy_paste_count += 1
            
    # 2. Calculate Integrity Score (100 baseline, deductions: tab_switch=-10, blur=-5, copy_paste=-15)
    baseline = 100.0
    deductions = (tab_switch_count * 10) + (blur_count * 5) + (copy_paste_count * 15)
    integrity_score = max(baseline - deductions, 0.0)
    
    # Generate flags
    integrity_flags = []
    if tab_switch_count > 0:
        integrity_flags.append(f"{tab_switch_count} tab switch(es) detected (total duration: {tab_switch_duration}s)")
    if blur_count > 0:
        integrity_flags.append(f"{blur_count} window blur(s) detected")
    if copy_paste_count > 0:
        integrity_flags.append(f"{copy_paste_count} copy-paste event(s) detected")
        
    is_flagged_for_review = integrity_score < 70.0
    
    # 3. Call remote LLM for communication analysis
    comm_score = 80.0
    comm_feedback = "Candidate communication was acceptable."
    
    ollama_api_url = f"{settings.MODEL_SERVER_URL.rstrip('/')}/api/chat"
    ollama_payload = {
        "model": settings.MODEL_NAME,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": f"Interview Transcript:\n{payload.transcript}"}
        ],
        "stream": False,
        "format": "json"
    }
    
    try:
        logger.info(f"Querying Ollama for communication evaluation: {ollama_api_url}")
        response = requests.post(ollama_api_url, json=ollama_payload, timeout=15)
        if response.status_code == 200:
            result_json = response.json()
            assistant_message = result_json.get("message", {}).get("content", "")
            if assistant_message:
                parsed_eval = json.loads(assistant_message.strip())
                comm_score = float(parsed_eval.get("communication_score", 80.0))
                comm_feedback = parsed_eval.get("communication_feedback", comm_feedback)
                logger.info(f"LLM score: {comm_score}")
        else:
            logger.warning(f"Ollama server returned status {response.status_code}. Using fallback grading.")
            comm_score, comm_feedback = get_fallback_grading(payload.transcript)
    except Exception as e:
        logger.warning(f"LLM evaluation connection failed: {e}. Using fallback grading.")
        comm_score, comm_feedback = get_fallback_grading(payload.transcript)
        
    # 4. Save or update EvaluationResult in PostgreSQL
    eval_res = db.query(EvaluationResult).filter(EvaluationResult.session_id == session_id).first()
    
    if eval_res:
        eval_res.communication_score = comm_score
        eval_res.integrity_score = integrity_score
        # Recalculate overall score based on available non-zero segment scores
        valid_scores = [s for s in [eval_res.resume_score, eval_res.technical_score, comm_score, integrity_score] if s is not None and s > 0]
        eval_res.overall_score = round(sum(valid_scores) / len(valid_scores), 2) if valid_scores else 70.0
    else:
        eval_res = EvaluationResult(
            session_id=session_id,
            resume_score=0.0,
            technical_score=0.0,
            communication_score=comm_score,
            integrity_score=integrity_score,
            overall_score=round((comm_score + integrity_score) / 2.0, 2),
            final_decision="Hold" if is_flagged_for_review else "Hire"
        )
        db.add(eval_res)
        
    try:
        db.commit()
        db.refresh(eval_res)
    except Exception as e:
        db.rollback()
        logger.error(f"Failed to save evaluation results: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to commit evaluation result to database"
        )
        
    return SoftSkillsEvalResponse(
        communication_score=comm_score,
        communication_feedback=comm_feedback,
        integrity_score=integrity_score,
        integrity_flags=integrity_flags,
        is_flagged_for_review=is_flagged_for_review
    )

def get_fallback_grading(transcript: str) -> (float, str):
    """
    Fallback soft skills grading if LLM is offline.
    """
    words = transcript.split()
    word_count = len(words)
    
    if word_count < 10:
        return 50.0, "Candidate transcript is too short to evaluate fluency and communication vocabulary."
    
    # Simple check for filler words
    filler_words = ["like", "um", "uh", "so", "actually"]
    filler_count = sum(1 for w in words if w.lower().strip(",.") in filler_words)
    
    score = 85.0 - (filler_count * 2)
    score = max(min(score, 100.0), 30.0)
    
    feedback = (
        f"Candidate speaks with reasonable fluency ({word_count} words analyzed). "
        f"Detected {filler_count} common filler words. The structure and professional tone are adequate."
    )
    return score, feedback

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8075)
