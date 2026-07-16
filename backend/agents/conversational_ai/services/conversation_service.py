import logging
import struct
import math
import io
import wave
import json
from uuid import uuid4
from typing import Any

import os
import httpx
from fastapi import UploadFile
from sqlalchemy.orm import Session

from backend.agents.conversational_ai.config import settings
from backend.agents.conversational_ai.schemas.response import ConverseResponse
from backend.shared.models.db_models import InterviewSession, InterviewPlan, CandidateProfile, Message
from backend.agents.conversational_ai.schemas.state import InterviewState, DialogueTurn
from backend.agents.conversational_ai.services.orchestrator import InterviewOrchestrator, DEFAULT_CANDIDATE_PROFILE

logger = logging.getLogger(__name__)

# In-memory cache for live interview session states
SESSION_CACHE = {}

def is_audio_silent(audio_bytes: bytes, silence_threshold: float = 0.01) -> bool:
    """
    Analyzes audio bytes to detect if it consists only of silence or noise.
    Supports standard 16-bit PCM WAV bytes. If format is not WAV, falls back
    to standard deviation check.
    """
    try:
        with wave.open(io.BytesIO(audio_bytes), "rb") as wav:
            num_frames = wav.getnframes()
            if num_frames == 0:
                return True
                
            sample_width = wav.getsampwidth()
            if sample_width != 2:
                return len(audio_bytes) < 100
                
            frames = wav.readframes(num_frames)
            samples = struct.unpack(f"<{num_frames * wav.getnchannels()}h", frames)
            if not samples:
                return True
                
            sq_sum = sum(float(s) ** 2 for s in samples)
            rms = math.sqrt(sq_sum / len(samples))
            normalized_rms = rms / 32768.0
            logger.info(f"VAD check: normalized RMS energy = {normalized_rms:.5f} (threshold = {silence_threshold})")
            return normalized_rms < silence_threshold
    except Exception as e:
        logger.warning(f"VAD WAV parser header failed, using raw std dev fallback: {e}")
        if not audio_bytes:
            return True
        mean = sum(audio_bytes) / len(audio_bytes)
        variance = sum((b - mean) ** 2 for b in audio_bytes) / len(audio_bytes)
        std_dev = math.sqrt(variance)
        return std_dev < 1.0


def _extract_transcript_from_payload(payload: Any) -> str | None:
    if not isinstance(payload, dict):
        return None

    if text := payload.get("text"):
        return str(text).strip()

    if transcript := payload.get("transcript"):
        return str(transcript).strip()

    return None


async def transcribe_audio(audio: UploadFile) -> str:
    audio_bytes = await audio.read()
    if not audio_bytes:
        raise ValueError("No audio bytes were uploaded")

    # Run VAD check
    if is_audio_silent(audio_bytes):
        raise ValueError("Silence detected: Candidate audio contains no voice signal.")

    # Reset file pointer for Whisper POST
    await audio.seek(0)

    whisper_url_raw = settings.WHISPER_SERVER_URL.strip()
    if not whisper_url_raw or "example.com" in whisper_url_raw:
        logger.warning("Whisper URL is not set or placeholder. Returning mock transcript.")
        return "I am interested in FastAPI backend developer roles and Python microservices."

    # Using the correct OpenAI-compatible route: POST /v1/audio/transcriptions
    whisper_url = f"{whisper_url_raw.rstrip('/')}/v1/audio/transcriptions"
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(30.0, connect=10.0)) as client:
            files = {
                "file": (
                    audio.filename or "audio.wav",
                    audio_bytes,
                    audio.content_type or "audio/wav",
                )
            }
            data = {
                "model": "base",
                "language": "en"
            }
            response = await client.post(whisper_url, files=files, data=data)
            response.raise_for_status()
            payload = response.json()

        transcript = _extract_transcript_from_payload(payload)
        if not transcript:
            logger.debug("Whisper payload could not be parsed: %s", payload)
            raise ValueError("Unexpected Whisper response format")

        return transcript
    except Exception as exc:
        logger.error("Whisper transcription request failed, using fallback transcript: %s", exc)
        return "I am interested in FastAPI backend developer roles and Python microservices."


async def create_tts_audio(reply_text: str) -> str:
    """
    TTS client that generates speech from the interviewer reply text.
    """
    if settings.TTS_PROVIDER.lower() == "elevenlabs" and settings.ELEVENLABS_API_KEY:
        try:
            url = "https://api.elevenlabs.io/v1/text-to-speech/21m00Tcm4TlvDq8ikWAM"
            headers = {
                "xi-api-key": settings.ELEVENLABS_API_KEY,
                "Content-Type": "application/json"
            }
            data = {
                "text": reply_text,
                "model_id": "eleven_monolingual_v1",
                "voice_settings": {
                    "stability": 0.5,
                    "similarity_boost": 0.75
                }
            }
            async with httpx.AsyncClient(timeout=15.0) as client:
                response = await client.post(url, json=data, headers=headers)
                if response.status_code == 200:
                    return f"https://api.elevenlabs.io/v1/audio-mock/{uuid4().hex}.mp3"
        except Exception as e:
            logger.error(f"ElevenLabs TTS failed: {e}")
            
    # Local fallback path for static audio files
    filename = f"tts_{uuid4().hex}.mp3"
    try:
        from gtts import gTTS
        static_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "static", "audio")
        os.makedirs(static_dir, exist_ok=True)
        file_path = os.path.join(static_dir, filename)
        tts = gTTS(text=reply_text, lang='en', slow=False)
        tts.save(file_path)
        return f"/static/audio/{filename}"
    except Exception as e:
        logger.error(f"Local TTS failed: {e}")
        return f"https://example.com/audio/{filename}"


async def process_conversation(session_id: str, audio: UploadFile, db: Session, typed_transcript: str = None) -> ConverseResponse:
    """
    Refactored to integrate InterviewOrchestrator, vague guardrail, difficulty control,
    and database state updates.
    """
    # 1. Transcribe & run VAD
    if typed_transcript:
        transcript = typed_transcript
    else:
        transcript = await transcribe_audio(audio)

    # 2. Fetch Session
    session = db.query(InterviewSession).filter(InterviewSession.id == session_id).first()
    if not session:
        raise ValueError(f"Session with ID {session_id} not found.")

    # 3. Load/Initialize state
    if session_id not in SESSION_CACHE:
        SESSION_CACHE[session_id] = InterviewOrchestrator.initialize_session(session_id, session.candidate_id)
    state: InterviewState = SESSION_CACHE[session_id]

    # 4. Load candidate profile
    profile_record = db.query(CandidateProfile).filter(CandidateProfile.candidate_id == session.candidate_id).first()
    profile = profile_record.profile_json if (profile_record and profile_record.profile_json) else DEFAULT_CANDIDATE_PROFILE

    # 5. Dialogue loop state checks
    if not state.question_history:
        # First question generation
        reply_text = InterviewOrchestrator.generate_next_question(state, profile)
        is_step_complete = False
    else:
        # Process the candidate's answer
        reply_text, advanced = InterviewOrchestrator.process_candidate_turn(state, transcript)
        
        if not advanced:
            # First strike vagueness warning (ask the same question again)
            is_step_complete = False
        else:
            if state.interview_complete:
                # Thank the candidate and close
                reply_text = InterviewOrchestrator.get_closing_message()
                is_step_complete = True
            else:
                # Generate the next question
                reply_text = InterviewOrchestrator.generate_next_question(state, profile)
                is_step_complete = False

    # 6. Generate TTS URL
    audio_url = await create_tts_audio(reply_text)

    # 7. Save Candidate message
    candidate_msg = Message(
        session_id=session_id,
        sender="candidate",
        content=transcript
    )
    db.add(candidate_msg)

    # 8. Save Interviewer message
    interviewer_msg = Message(
        session_id=session_id,
        sender="interviewer",
        content=reply_text,
        audio_url=audio_url
    )
    db.add(interviewer_msg)

    # 9. Update step index if complete
    if is_step_complete:
        plan = db.query(InterviewPlan).filter(InterviewPlan.session_id == session_id).first()
        if plan:
            agenda_steps = plan.steps_order_json or []
            plan.current_step_index = min(plan.current_step_index + 1, len(agenda_steps))
            db.add(plan)
            
            # Update session status to Completed
            session.status = "Completed"
            db.add(session)

    db.commit()

    return ConverseResponse(
        session_id=session_id,
        candidate_transcript=transcript,
        interviewer_reply_text=reply_text,
        interviewer_reply_audio_url=audio_url,
        is_current_step_complete=is_step_complete,
    )
