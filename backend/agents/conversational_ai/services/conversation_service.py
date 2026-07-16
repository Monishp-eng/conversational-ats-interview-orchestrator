import logging
from uuid import uuid4
from fastapi import UploadFile
from sqlalchemy.orm import Session
from backend.agents.conversational_ai.schemas.response import ConverseResponse, MemoryStateResponse
from backend.agents.conversational_ai.services.speech_service import SpeechService
from backend.agents.conversational_ai.services.conductor_service import InterviewConductorService
from backend.agents.conversational_ai.services.memory_service import MemoryService

logger = logging.getLogger(__name__)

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

async def process_conversation(session_id: str, audio: UploadFile, db: Session) -> ConverseResponse:
    """Handles audio voice upload turn."""
    # 1. Transcribe audio
    transcript = await SpeechService.transcribe_audio(audio)
    
    # 2. Process turn via Conductor
    conductor = InterviewConductorService(db)
    reply_text, audio_url, is_completed, difficulty, memory_state = await conductor.process_turn(
        session_id=session_id,
        candidate_transcript=transcript
    )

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

async def process_text_turn(session_id: str, candidate_transcript: str, db: Session) -> ConverseResponse:
    """Handles text/WebSpeech turn without file upload."""
    conductor = InterviewConductorService(db)
    reply_text, audio_url, is_completed, difficulty, memory_state = await conductor.process_turn(
        session_id=session_id,
        candidate_transcript=candidate_transcript
    )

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
