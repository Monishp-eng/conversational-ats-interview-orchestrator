import logging
from typing import Any
from uuid import uuid4

import httpx
from fastapi import UploadFile

from backend.agents.conversational_ai.config import settings
from backend.agents.conversational_ai.schemas.response import ConverseResponse

logger = logging.getLogger(__name__)


def _extract_transcript_from_payload(payload: Any) -> str | None:
    if not isinstance(payload, dict):
        return None

    if text := payload.get("text"):
        return str(text).strip()

    if transcript := payload.get("transcript"):
        return str(transcript).strip()

    if results := payload.get("results"):
        if isinstance(results, dict):
            results_text = results.get("text")
            if results_text:
                return str(results_text).strip()
        if isinstance(results, list):
            joined = " ".join(
                str(item.get("text", "")).strip() for item in results if isinstance(item, dict)
            ).strip()
            return joined or None

    if segments := payload.get("segments"):
        if isinstance(segments, list):
            joined = " ".join(
                str(segment.get("text", "")).strip() for segment in segments if isinstance(segment, dict)
            ).strip()
            return joined or None

    if data := payload.get("data"):
        if isinstance(data, list):
            joined = " ".join(
                str(item.get("text", "")).strip() for item in data if isinstance(item, dict)
            ).strip()
            return joined or None

    return None


def _is_placeholder_whisper_url(url: str) -> bool:
    if not url:
        return True

    normalized = url.strip().lower()
    return (
        "<linux-server-ip>" in normalized
        or "example.com" in normalized
        or normalized.startswith("http://<")
        or normalized.startswith("https://<")
    )


async def transcribe_audio(audio: UploadFile) -> str:
    audio_bytes = await audio.read()
    if not audio_bytes:
        raise ValueError("No audio bytes were uploaded")

    whisper_url_raw = settings.WHISPER_SERVER_URL.strip()
    if _is_placeholder_whisper_url(whisper_url_raw):
        logger.warning("Whisper server URL is configured as a placeholder. Returning local mock transcript.")
        return (
            "I am running with a mock transcript because the Whisper server is not configured. "
            "Please set WHISPER_SERVER_URL to a real server endpoint to enable transcription."
        )

    whisper_url = f"{whisper_url_raw.rstrip('/')}/transcribe"
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(30.0, connect=10.0)) as client:
            files = {
                "file": (
                    audio.filename,
                    audio_bytes,
                    audio.content_type or "application/octet-stream",
                )
            }
            response = await client.post(whisper_url, files=files)
            response.raise_for_status()
            payload = response.json()

        transcript = _extract_transcript_from_payload(payload)
        if not transcript:
            logger.debug("Whisper payload could not be parsed: %s", payload)
            raise ValueError("Unexpected Whisper response format")

        return transcript
    except httpx.HTTPStatusError as exc:
        logger.error("Whisper transcription failed with status %s: %s", exc.response.status_code, exc.response.text)
        raise ValueError("Whisper service returned an error") from exc
    except httpx.RequestError as exc:
        logger.error("Whisper transcription request failed: %s", exc)
        raise ValueError("Unable to reach Whisper transcription service") from exc
    except ValueError:
        raise
    except Exception as exc:
        logger.exception("Unexpected error during Whisper transcription")
        raise ValueError("Whisper transcription failed") from exc


async def generate_interviewer_reply(session_id: str, transcript: str) -> str:
    if "fastapi" in transcript.lower():
        return (
            "That's a strong start. Can you tell me how FastAPI's dependency injection helps you build testable code?"
        )

    return (
        "Thanks for your answer. Could you expand on the most challenging project you worked on and the technologies you used?"
    )


async def create_tts_audio(reply_text: str) -> str:
    if settings.TTS_PROVIDER.lower() == "elevenlabs" and settings.ELEVENLABS_API_KEY:
        # Placeholder: integrate with ElevenLabs or other TTS providers here.
        return f"https://example.com/audio/{uuid4().hex}.mp3"

    return f"https://example.com/audio/{uuid4().hex}.mp3"


async def process_conversation(session_id: str, audio: UploadFile) -> ConverseResponse:
    transcript = await transcribe_audio(audio)
    reply_text = await generate_interviewer_reply(session_id=session_id, transcript=transcript)
    audio_url = await create_tts_audio(reply_text)

    return ConverseResponse(
        session_id=session_id,
        candidate_transcript=transcript,
        interviewer_reply_text=reply_text,
        interviewer_reply_audio_url=audio_url,
        is_current_step_complete=False,
    )
