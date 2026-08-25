import logging
from uuid import uuid4
from datetime import datetime, timedelta
from fastapi import UploadFile, BackgroundTasks
from sqlalchemy.orm import Session
from typing import Optional
import httpx
import jwt
from backend.shared.config import settings
from backend.agents.conversational_ai.schemas.response import ConverseResponse, MemoryStateResponse
from backend.agents.conversational_ai.services.speech_service import SpeechService
from backend.agents.conversational_ai.services.conductor_service import InterviewConductorService
from backend.agents.conversational_ai.services.memory_service import MemoryService

logger = logging.getLogger(__name__)

async def trigger_post_interview_pipeline(session_id: str, candidate_id: str):
    """
    Asynchronously executes the full post-interview evaluation pipeline:
    1. Aggregates turn-by-turn evaluation signals from session memory
    2. Runs technical evaluation on the full transcript
    3. Runs communication & integrity evaluation
    4. Generates decision & report with real aggregated scores
    5. Sends email notifications

    This runs as a background task after the conversational AI concludes the interview.
    """
    logger.info(f"Triggering post-interview pipeline for session={session_id}")

    # -------------------------------------------------------------------------
    # Step 0: Fetch conversation history and evaluation signals from DB/memory
    # -------------------------------------------------------------------------
    from backend.shared.database.connection import SessionLocal
    from backend.shared.models.db_models import Message, EvaluationResult, Resume, InterviewSession

    db_session = SessionLocal()
    full_transcript = ""
    candidate_answers = []
    interviewer_questions = []
    candidate_name = candidate_id
    candidate_email = None
    resume_score = 0.0

    try:
        # Fetch all messages for the session
        messages = db_session.query(Message).filter(
            Message.session_id == session_id
        ).order_by(Message.created_at.asc()).all()

        candidate_answers = [m.content for m in messages if m.sender == "candidate"]
        interviewer_questions = [m.content for m in messages if m.sender == "interviewer"]
        full_transcript = " ".join(candidate_answers)

        # Fetch candidate info for emails
        from backend.shared.models.db_models import Candidate
        candidate_row = db_session.query(Candidate).filter(Candidate.id == candidate_id).first()
        if candidate_row:
            candidate_name = candidate_row.full_name or candidate_id
            candidate_email = candidate_row.email or candidate_email

        # Fetch ATS/resume score
        resume_row = db_session.query(Resume).filter(
            Resume.candidate_id == candidate_id
        ).order_by(Resume.created_at.desc()).first()
        if resume_row and resume_row.ats_score is not None:
            resume_score = float(resume_row.ats_score)
            logger.info(f"Loaded ATS resume score from DB: {resume_score}")

        # Fetch evaluation signals from memory service
        from backend.agents.conversational_ai.services.memory_service import MemoryService
        mem = MemoryService(db_session)
        memory_state = mem.get_memory_state(session_id)
        evaluation_signals = memory_state.get("evaluation_signals", {})
        strong_areas = memory_state.get("strong_areas", [])
        weak_areas = memory_state.get("weak_areas", [])

        logger.info(f"Evaluation signals from memory: {evaluation_signals}")
        logger.info(f"Strong areas: {strong_areas}, Weak areas: {weak_areas}")

    except Exception as e:
        logger.error(f"Failed to fetch conversation history/memory for pipeline: {e}")
        evaluation_signals = {}
        strong_areas = []
        weak_areas = []
    finally:
        db_session.close()

    # -------------------------------------------------------------------------
    # Step 1: Compute aggregated technical score from evaluation signals
    # -------------------------------------------------------------------------
    technical_score = 0.0
    if evaluation_signals:
        # Average all per-skill scores from evaluation loop
        valid_scores = [v for v in evaluation_signals.values() if isinstance(v, (int, float)) and v > 0]
        if valid_scores:
            technical_score = round(sum(valid_scores) / len(valid_scores), 2)
            logger.info(f"Aggregated technical score from {len(valid_scores)} skill signals: {technical_score}")

    # If no evaluation signals, estimate from answer quality
    if technical_score == 0.0 and candidate_answers:
        avg_answer_len = sum(len(a.split()) for a in candidate_answers) / len(candidate_answers)
        if avg_answer_len > 30:
            technical_score = 75.0  # Detailed answers suggest decent technical ability
        elif avg_answer_len > 15:
            technical_score = 65.0  # Moderate answers
        else:
            technical_score = 50.0  # Brief answers
        logger.info(f"Estimated technical score from answer length ({avg_answer_len:.0f} avg words): {technical_score}")

    # Boost/penalty based on strong/weak areas
    if strong_areas:
        boost = min(len(strong_areas) * 2.5, 10.0)
        technical_score = min(100.0, technical_score + boost)
    if weak_areas:
        penalty = min(len(weak_areas) * 2.0, 10.0)
        technical_score = max(0.0, technical_score - penalty)

    # -------------------------------------------------------------------------
    # Step 2: Compute communication score from transcript quality
    # -------------------------------------------------------------------------
    communication_score = 70.0  # baseline
    if candidate_answers:
        total_words = sum(len(a.split()) for a in candidate_answers)
        avg_words = total_words / len(candidate_answers)

        # Longer, more detailed answers indicate better communication
        if avg_words > 40:
            communication_score = 85.0
        elif avg_words > 25:
            communication_score = 78.0
        elif avg_words > 12:
            communication_score = 70.0
        elif avg_words > 5:
            communication_score = 60.0
        else:
            communication_score = 45.0

        # Check for technical vocabulary usage (indicates clear articulation)
        tech_terms = {"architecture", "implementation", "database", "api", "framework", "algorithm",
                      "optimization", "scalability", "deployment", "integration", "pipeline",
                      "vector", "retrieval", "embedding", "model", "training", "inference"}
        term_count = sum(1 for ans in candidate_answers for word in ans.lower().split() if word in tech_terms)
        if term_count >= 5:
            communication_score = min(100.0, communication_score + 5.0)

    logger.info(f"Computed communication score: {communication_score}")

    # -------------------------------------------------------------------------
    # Step 3: Set integrity score (default high, penalize only on flags)
    # -------------------------------------------------------------------------
    integrity_score = 90.0  # Default: no cheating detected
    is_flagged = False

    system_token = jwt.encode(
        {"sub": "system-internal", "email": "system@ai-ats.com", "role": "recruiter", "exp": datetime.utcnow() + timedelta(hours=1)},
        settings.JWT_SECRET,
        algorithm=settings.JWT_ALGORITHM
    )
    system_headers = {"Authorization": f"Bearer {system_token}"}

    async with httpx.AsyncClient(timeout=30.0) as client:
        # Try running the soft-skills/integrity evaluation if available
        try:
            logger.info("Triggering communication & integrity evaluation...")
            integrity_resp = await client.post(
                "http://localhost:8000/api/v1/eval/soft-skills",
                headers=system_headers,
                json={
                    "session_id": session_id,
                    "transcript": full_transcript,
                    "telemetry_events": []
                }
            )
            if integrity_resp.status_code == 200:
                integrity_data = integrity_resp.json()
                if "integrity_score" in integrity_data:
                    integrity_score = float(integrity_data["integrity_score"])
                if "communication_score" in integrity_data:
                    # Use the LLM-evaluated comm score if available
                    communication_score = float(integrity_data["communication_score"])
                if integrity_data.get("is_flagged_for_review"):
                    is_flagged = True
                logger.info(f"Integrity evaluation response: integrity={integrity_score}, comm={communication_score}")
        except Exception as e:
            logger.warning(f"Communication & integrity evaluation not available: {e}")

        # -----------------------------------------------------------------
        # Step 4: Generate Decision & Report with REAL scores
        # -----------------------------------------------------------------
        decision = "Hold"
        overall_score = 0.0
        summary = "No summary generated."
        report_url = ""
        try:
            logger.info(f"Triggering decision with scores: resume={resume_score}, tech={technical_score}, comm={communication_score}, integrity={integrity_score}")
            report_resp = await client.post(
                "http://localhost:8000/api/v1/report/generate",
                headers=system_headers,
                json={
                    "session_id": session_id,
                    "candidate_id": candidate_id,
                    "evaluations": {
                        "resume_score": resume_score,
                        "ats_score": resume_score,
                        "technical_score": technical_score,
                        "communication_score": communication_score,
                        "integrity_score": integrity_score,
                        "is_flagged_for_review": is_flagged,
                        "evaluation_signals": evaluation_signals,
                        "strong_areas": strong_areas,
                        "weak_areas": weak_areas
                    }
                }
            )
            logger.info(f"Decision response: {report_resp.status_code}")
            if report_resp.status_code == 200:
                report_data = report_resp.json()
                decision = report_data.get("decision", "Hold")
                overall_score = report_data.get("overall_score", 0.0)
                summary = report_data.get("summary", "")
                report_url = report_data.get("report_url") or f"http://localhost:8000/api/v1/report/pdf/{session_id}"
                logger.info(f"Final decision: {decision}, Overall: {overall_score}")
        except Exception as e:
            logger.error(f"Decision & report generation failed: {e}")

        # -----------------------------------------------------------------
        # Step 5: Trigger Email Notifications (Recruiter & Candidate)
        # -----------------------------------------------------------------
        try:
            recruiter_email = os.getenv("RECRUITER_EMAIL") or os.getenv("SMTP_USERNAME") or "monishpandian2006@gmail.com"
            logger.info(f"Triggering recruiter email notification to {recruiter_email}...")
            recruiter_email_resp = await client.post(
                "http://localhost:8000/api/v1/notify/email",
                headers=system_headers,
                json={
                    "recipient_email": recruiter_email,
                    "subject": f"Interview Report - {candidate_name}",
                    "template_name": "recruiter_scorecard",
                    "template_data": {
                        "candidate_name": candidate_name,
                        "role_name": "Software Developer",
                        "overall_score": overall_score,
                        "scores": {
                            "resume_score": resume_score,
                            "technical_score": technical_score,
                            "communication_score": communication_score,
                            "integrity_score": integrity_score,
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

            target_cand_email = candidate_email or recruiter_email
            logger.info(f"Triggering candidate email notification to {target_cand_email}...")
            template = "candidate_invitation" if decision in ("Hire", "Strong Hire") else "rejection"
            candidate_email_resp = await client.post(
                "http://localhost:8000/api/v1/notify/email",
                headers=system_headers,
                json={
                    "recipient_email": target_cand_email,
                    "subject": f"Interview Result - {decision}",
                    "template_name": template,
                    "template_data": {
                        "candidate_name": candidate_name,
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
