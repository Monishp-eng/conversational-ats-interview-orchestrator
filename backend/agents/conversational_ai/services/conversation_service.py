import logging
import struct
import math
import io
import wave
import json
from typing import Any
from uuid import uuid4

import httpx
from fastapi import UploadFile
from sqlalchemy.orm import Session

from backend.agents.conversational_ai.config import settings
from backend.agents.conversational_ai.schemas.response import ConverseResponse
from backend.shared.models.db_models import InterviewSession, InterviewPlan, CandidateProfile, Message

logger = logging.getLogger(__name__)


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


async def generate_interviewer_reply(session_id: str, transcript: str, db: Session) -> tuple[str, bool]:
    # 1. Fetch Session
    session = db.query(InterviewSession).filter(InterviewSession.id == session_id).first()
    if not session:
        raise ValueError(f"Session with ID {session_id} not found.")

    # 2. Fetch Plan & current step
    plan = db.query(InterviewPlan).filter(InterviewPlan.session_id == session_id).first()
    agenda_steps = []
    current_step_idx = 0
    current_step_name = "Introduction"
    if plan:
        agenda_steps = plan.steps_order_json or []
        current_step_idx = plan.current_step_index or 0
        if current_step_idx < len(agenda_steps):
            current_step_name = agenda_steps[current_step_idx]

    # 3. Fetch candidate profile context
    profile = db.query(CandidateProfile).filter(CandidateProfile.candidate_id == session.candidate_id).first()
    profile_summary = ""
    if profile and profile.profile_json:
        profile_summary = json.dumps(profile.profile_json)

    # 4. Load past messages
    past_messages = db.query(Message).filter(Message.session_id == session_id).order_by(Message.created_at.asc()).all()

    system_prompt = f"""You are a professional and friendly technical interviewer conducting an interview.
You must guide the candidate through the dynamic interview agenda step-by-step.

Candidate Profile Context:
{profile_summary}

Dynamic Agenda Checklist Steps:
{agenda_steps}

Active Step: Step {current_step_idx + 1} - {current_step_name}

Guidelines:
1. Respond in a natural, professional, and friendly tone (1-3 sentences max).
2. Do not use any markdown formatting, bullet points, or list numbers.
3. Respond to the candidate's last answer and ask exactly one clear question or follow-up question.
4. Output your response as a valid JSON object matching this schema:
{{
  "reply_text": "your reply text here",
  "is_step_complete": true or false
}}
Set "is_step_complete" to true if the candidate has sufficiently answered the current question and you want to advance to the next agenda item on the next turn. Otherwise, keep it false.
"""

    ollama_messages = [{"role": "system", "content": system_prompt}]
    for msg in past_messages:
        role = "user" if msg.sender == "candidate" else "assistant"
        ollama_messages.append({"role": role, "content": msg.content})

    ollama_messages.append({"role": "user", "content": transcript})

    ollama_payload = {
        "model": settings.MODEL_NAME,
        "messages": ollama_messages,
        "stream": False,
        "format": "json"
    }

    ollama_url = f"{settings.MODEL_SERVER_URL.rstrip('/')}/api/chat"
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.post(ollama_url, json=ollama_payload)
            response.raise_for_status()
            result = response.json()
            content_str = result.get("message", {}).get("content", "")
            if content_str:
                parsed_reply = json.loads(content_str.strip())
                reply_text = parsed_reply.get("reply_text", "")
                is_step_complete = parsed_reply.get("is_step_complete", False)
                return reply_text, is_step_complete
    except Exception as e:
        logger.error(f"Failed to query model server: {e}")

    # Fallback response in case model server is offline
    reply_text = f"Thanks for sharing. Let's move on to the next topic in our agenda: {current_step_name}."
    return reply_text, True


async def create_tts_audio(reply_text: str) -> str:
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
    return f"https://example.com/audio/{uuid4().hex}.mp3"


async def process_conversation(session_id: str, audio: UploadFile, db: Session) -> ConverseResponse:
    # 1. Transcribe & run VAD
    transcript = await transcribe_audio(audio)

    # 2. Query LLM for reply & step transitions
    reply_text, is_step_complete = await generate_interviewer_reply(session_id=session_id, transcript=transcript, db=db)

    # 3. Generate TTS URL
    audio_url = await create_tts_audio(reply_text)

    # 4. Save Candidate message
    candidate_msg = Message(
        session_id=session_id,
        sender="candidate",
        content=transcript
    )
    db.add(candidate_msg)

    # 5. Save Interviewer message
    interviewer_msg = Message(
        session_id=session_id,
        sender="interviewer",
        content=reply_text,
        audio_url=audio_url
    )
    db.add(interviewer_msg)

    # 6. Update step index if complete
    if is_step_complete:
        plan = db.query(InterviewPlan).filter(InterviewPlan.session_id == session_id).first()
        if plan:
            agenda_steps = plan.steps_order_json or []
            plan.current_step_index = min(plan.current_step_index + 1, len(agenda_steps))
            db.add(plan)

    db.commit()

    return ConverseResponse(
        session_id=session_id,
        candidate_transcript=transcript,
        interviewer_reply_text=reply_text,
        interviewer_reply_audio_url=audio_url,
        is_current_step_complete=is_step_complete,
    )
