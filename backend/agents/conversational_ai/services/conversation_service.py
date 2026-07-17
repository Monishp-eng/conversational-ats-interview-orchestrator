import logging
from uuid import uuid4
from fastapi import UploadFile, BackgroundTasks
from sqlalchemy.orm import Session
from typing import Optional
import httpx
from backend.agents.conversational_ai.schemas.response import ConverseResponse, MemoryStateResponse
from backend.agents.conversational_ai.services.speech_service import SpeechService
from backend.agents.conversational_ai.services.conductor_service import InterviewConductorService
from backend.agents.conversational_ai.services.memory_service import MemoryService

logger = logging.getLogger(__name__)

async def trigger_post_interview_pipeline(session_id: str, candidate_id: str):
    """
    Asynchronously executes technical evaluation, soft skills evaluation,
    report/decision generation, and notifications in the background
    once conversational AI concludes the interview.
    """
    logger.info(f"Triggering post-interview pipeline for session={session_id}")
    
    # 1. Fetch chat history to get candidate answers
    from backend.shared.database.connection import SessionLocal
    from backend.shared.models.db_models import Message
    
    db_session = SessionLocal()
    last_answer = "No answer provided."
    full_transcript = ""
    try:
        messages = db_session.query(Message).filter(Message.session_id == session_id).order_by(Message.created_at.asc()).all()
        candidate_answers = [m.content for m in messages if m.sender == "candidate"]
        last_answer = candidate_answers[-1] if candidate_answers else "No answer provided."
        full_transcript = " ".join(candidate_answers)
    except Exception as e:
        logger.error(f"Failed to fetch conversation history for pipeline: {e}")
    finally:
        db_session.close()
        
    async with httpx.AsyncClient(timeout=30.0) as client:
        # Step A: Run Technical Evaluation
        try:
            logger.info("Triggering technical evaluation...")
            tech_resp = await client.post(
                "http://localhost:8000/api/v1/eval/technical",
                json={
                    "session_id": session_id,
                    "question": "Can you describe how dependency injection works in FastAPI?",
                    "candidate_answer": last_answer,
                    "grading_rubric": "Verify understanding of dependency injection, path operations, and dependency overriding."
                }
            )
            logger.info(f"Technical evaluation response: {tech_resp.status_code}")
        except Exception as e:
            logger.error(f"Technical evaluation failed: {e}")

        # Step B: Run Communication & Integrity Evaluation
        try:
            logger.info("Triggering communication & integrity evaluation...")
            integrity_resp = await client.post(
                "http://localhost:8000/api/v1/eval/soft-skills",
                json={
                    "session_id": session_id,
                    "transcript": full_transcript,
                    "telemetry_events": []
                }
            )
            logger.info(f"Communication & integrity response: {integrity_resp.status_code}")
        except Exception as e:
            logger.error(f"Communication & integrity evaluation failed: {e}")

        # Step C: Generate Decision & Report
        decision = "Hold"
        overall_score = 0.0
        summary = "No summary generated."
        report_url = ""
        try:
            logger.info("Triggering decision & report generation...")
            report_resp = await client.post(
                "http://localhost:8000/api/v1/report/generate",
                json={
                    "session_id": session_id,
                    "candidate_id": candidate_id,
                    "evaluations": {}
                }
            )
            logger.info(f"Decision response: {report_resp.status_code}")
            if report_resp.status_code == 200:
                report_data = report_resp.json()
                decision = report_data.get("decision", "Hold")
                overall_score = report_data.get("overall_score", 0.0)
                summary = report_data.get("summary", "")
                report_url = report_data.get("report_url", "")
        except Exception as e:
            logger.error(f"Decision & report generation failed: {e}")

        # Step D: Trigger Email Notifications (Recruiter & Candidate)
        try:
            logger.info("Triggering recruiter email notification...")
            recruiter_email_resp = await client.post(
                "http://localhost:8000/api/v1/notify/email",
                json={
                    "recipient_email": "recruiter@example.com",
                    "subject": f"Interview Report - Candidate {candidate_id}",
                    "template_name": "recruiter_scorecard",
                    "template_data": {
                        "candidate_name": candidate_id,
                        "role_name": "Software Developer",
                        "overall_score": overall_score,
                        "scores": {
                            "overall_score": overall_score,
                            "decision": decision
                        },
                        "summary": summary,
                        "report_url": report_url
                    },
                    "session_id": session_id
                }
            )
            logger.info(f"Recruiter email response: {recruiter_email_resp.status_code}")
            
            logger.info("Triggering candidate email notification...")
            template = "candidate_invitation" if decision in ("Hire", "Strong Hire") else "rejection"
            candidate_email_resp = await client.post(
                "http://localhost:8000/api/v1/notify/email",
                json={
                    "recipient_email": f"{candidate_id}@example.com",
                    "subject": f"Interview Result - {decision}",
                    "template_name": template,
                    "template_data": {
                        "candidate_name": candidate_id,
                        "role_name": "Software Developer",
                        "decision": decision,
                        "overall_score": overall_score
                    },
                    "session_id": session_id
                }
            )
            logger.info(f"Candidate email response: {candidate_email_resp.status_code}")
        except Exception as e:
            logger.error(f"Email notifications failed: {e}")


async def start_interview_session(
    session_id: str,
    candidate_id: str,
    job_description_id: str,
    db: Session
) -> ConverseResponse:
    """Initializes voice interview session and returns natural opening greeting."""
    conductor = InterviewConductorService(db)
    greeting_text, audio_url, memory_state = await conductor.start_interview(
        session_id=session_id,
        candidate_id=candidate_id,
        job_description_id=job_description_id
    )
    return ConverseResponse(
        session_id=session_id,
        candidate_transcript="",
        interviewer_reply_text=greeting_text,
        interviewer_reply_audio_url=audio_url,
        is_current_step_complete=False,
        is_completed=False,
        difficulty_level=memory_state.get("difficulty_level", "Normal"),
        memory_state=memory_state
    )

async def process_conversation(session_id: str, audio: UploadFile, db: Session, typed_transcript: Optional[str] = None, background_tasks: Optional[BackgroundTasks] = None) -> ConverseResponse:
    """Handles audio voice upload turn."""
    # 1. Transcribe audio (or use typed transcript if provided)
    if typed_transcript:
        transcript = typed_transcript
    else:
        transcript = await SpeechService.transcribe_audio(audio)
    
    # 2. Process turn via Conductor
    conductor = InterviewConductorService(db)
    reply_text, audio_url, is_completed, difficulty, memory_state = await conductor.process_turn(
        session_id=session_id,
        candidate_transcript=transcript
    )

    if is_completed and background_tasks:
        from backend.shared.models.db_models import InterviewSession
        session = db.query(InterviewSession).filter(InterviewSession.id == session_id).first()
        candidate_id = session.candidate_id if session else "cand-monish-default"
        background_tasks.add_task(trigger_post_interview_pipeline, session_id, candidate_id)

    return ConverseResponse(
        session_id=session_id,
        candidate_transcript=transcript,
        interviewer_reply_text=reply_text,
        interviewer_reply_audio_url=audio_url,
        is_current_step_complete=False,
        is_completed=is_completed,
        difficulty_level=difficulty,
        memory_state=memory_state
    )

async def process_text_turn(session_id: str, candidate_transcript: str, db: Session, background_tasks: Optional[BackgroundTasks] = None) -> ConverseResponse:
    """Handles text/WebSpeech turn without file upload."""
    conductor = InterviewConductorService(db)
    reply_text, audio_url, is_completed, difficulty, memory_state = await conductor.process_turn(
        session_id=session_id,
        candidate_transcript=candidate_transcript
    )

    if is_completed and background_tasks:
        from backend.shared.models.db_models import InterviewSession
        session = db.query(InterviewSession).filter(InterviewSession.id == session_id).first()
        candidate_id = session.candidate_id if session else "cand-monish-default"
        background_tasks.add_task(trigger_post_interview_pipeline, session_id, candidate_id)

    return ConverseResponse(
        session_id=session_id,
        candidate_transcript=candidate_transcript,
        interviewer_reply_text=reply_text,
        interviewer_reply_audio_url=audio_url,
        is_current_step_complete=False,
        is_completed=is_completed,
        difficulty_level=difficulty,
        memory_state=memory_state
    )

def get_session_memory(session_id: str, db: Session) -> MemoryStateResponse:
    """Fetches internal structured memory state for diagnostics."""
    mem = MemoryService(db)
    state = mem.get_memory_state(session_id)
    return MemoryStateResponse(
        session_id=state.get("session_id", session_id),
        current_stage=state.get("current_stage", "Introduction"),
        current_focus_topic=state.get("current_focus_topic", state.get("current_stage", "Introduction")),
        topics_covered=state.get("topics_covered", []),
        pending_topics=state.get("pending_topics", []),
        detected_skills=state.get("detected_skills", []),
        unexpected_topics=state.get("unexpected_topics", []),
        strong_areas=state.get("strong_areas", []),
        weak_areas=state.get("weak_areas", []),
        evaluation_signals=state.get("evaluation_signals", {}),
        difficulty_level=state.get("difficulty_level", "Normal"),
        conversation_history=state.get("conversation_history", [])
    )
