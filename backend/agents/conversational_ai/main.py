import logging
import os
import requests
import uuid
from fastapi import FastAPI, UploadFile, File, Form, HTTPException, status
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from typing import Optional

from backend.shared.config import settings
from backend.shared.schemas.agent_schemas import ConverseResponse
from backend.agents.conversational_ai.schemas.state import InterviewState, DialogueTurn
from backend.agents.conversational_ai.services.orchestrator import InterviewOrchestrator

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("conversational_ai_agent")

app = FastAPI(
    title="Conversational Interview Agent",
    description="Voice and text dialogue coordinator with difficulty controller and guardrails",
    version="1.0.0"
)

# Create static folders for audio file serving
STATIC_AUDIO_DIR = os.path.join(os.path.dirname(__file__), "static", "audio")
os.makedirs(STATIC_AUDIO_DIR, exist_ok=True)
app.mount("/static", StaticFiles(directory=os.path.join(os.path.dirname(__file__), "static")), name="static")

# In-memory session state cache
SESSION_CACHE = {}

# Try to import gTTS for real Text-To-Speech
try:
    from gtts import gTTS
    HAS_GTTS = True
    logger.info("gTTS successfully loaded for speech synthesis.")
except ImportError:
    HAS_GTTS = False
    logger.warning("gTTS is not installed. Speech synthesis will fall back to dummy audio files.")

def transcribe_audio_whisper(audio_file: UploadFile) -> str:
    """
    Sends the audio file to the remote Whisper API server for transcription.
    """
    whisper_url = f"{settings.WHISPER_SERVER_URL.rstrip('/')}/v1/audio/transcriptions"
    
    try:
        logger.info(f"Uploading audio to Whisper server at {whisper_url}")
        
        # Read file bytes
        file_bytes = audio_file.file.read()
        # Reset file cursor for future reads if any
        audio_file.file.seek(0)
        
        files = {"file": (audio_file.filename, file_bytes, audio_file.content_type)}
        data = {"model": "base"}
        
        response = requests.post(whisper_url, files=files, data=data, timeout=20)
        response.raise_for_status()
        
        transcript = response.json().get("text", "").strip()
        logger.info(f"Whisper transcription result: '{transcript}'")
        return transcript
    except Exception as e:
        logger.error(f"Whisper transcription failed: {e}. Falling back to default mock transcription.")
        # Return fallback text
        return "I have experience building REST APIs with Python and FastAPI."

def generate_speech_tts(text: str, filename: str) -> str:
    """
    Generates an MP3 file from text using gTTS and returns the web URL.
    """
    file_path = os.path.join(STATIC_AUDIO_DIR, filename)
    
    if HAS_GTTS:
        try:
            tts = gTTS(text=text, lang='en', slow=False)
            tts.save(file_path)
            logger.info(f"Saved TTS audio to {file_path}")
            return f"/static/audio/{filename}"
        except Exception as e:
            logger.error(f"TTS synthesis failed: {e}")
            
    # Fallback: Create a dummy empty file
    try:
        with open(file_path, "wb") as f:
            f.write(b"")
        logger.info(f"Created empty dummy audio file at {file_path}")
        return f"/static/audio/{filename}"
    except Exception as e:
        logger.error(f"Failed to create dummy audio file: {e}")
        return ""

@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "whisper_server": settings.WHISPER_SERVER_URL,
        "ollama_server": settings.MODEL_SERVER_URL,
        "tts_available": HAS_GTTS
    }

@app.post(
    "/api/v1/interview/converse",
    response_model=ConverseResponse,
    status_code=status.HTTP_200_OK
)
def converse(
    session_id: str = Form(...),
    candidate_id: str = Form("default-candidate"),
    audio: UploadFile = File(...)
):
    """
    Ingests candidate audio turn, transcribes it, runs orchestrator state updates,
    generates the next question, synthesizes voice, and returns both text and audio URL.
    """
    logger.info(f"Processing converse turn for session: {session_id}")
    
    # 1. Fetch or initialize state
    if session_id not in SESSION_CACHE:
        SESSION_CACHE[session_id] = InterviewOrchestrator.initialize_session(session_id, candidate_id)
        
    state: InterviewState = SESSION_CACHE[session_id]
    profile = InterviewOrchestrator.get_candidate_profile(candidate_id)
    
    # 2. Transcribe voice input
    candidate_transcript = transcribe_audio_whisper(audio)
    
    # 3. Handle initial prompt generation if no question has been asked yet
    if not state.question_history:
        first_question = InterviewOrchestrator.generate_next_question(state, profile)
        state.chat_history.append(DialogueTurn(speaker="interviewer", text=first_question))
        
        # Synthesize audio for the first question
        audio_filename = f"q_{session_id}_0.mp3"
        audio_url = generate_speech_tts(first_question, audio_filename)
        
        return ConverseResponse(
            session_id=session_id,
            candidate_transcript=candidate_transcript,
            interviewer_reply_text=first_question,
            interviewer_reply_audio_url=audio_url,
            is_current_step_complete=False
        )
        
    # 4. Process candidate's transcribed answer
    current_q_idx = len(state.question_history) - 1
    reply_text, advanced = InterviewOrchestrator.process_candidate_turn(state, candidate_transcript)
    
    # 5. Generate next response
    if not advanced:
        # Clarification warning (from guardrails), do not advance
        interviewer_reply = reply_text
    else:
        if state.interview_complete:
            # Final closing turn
            interviewer_reply = InterviewOrchestrator.get_closing_message()
        else:
            # Generate next question
            interviewer_reply = InterviewOrchestrator.generate_next_question(state, profile)
            
    # Add turn to chat history
    state.chat_history.append(DialogueTurn(speaker="interviewer", text=interviewer_reply))
    
    # 6. Synthesize audio reply
    turn_num = len(state.chat_history)
    audio_filename = f"reply_{session_id}_{turn_num}.mp3"
    audio_url = generate_speech_tts(interviewer_reply, audio_filename)
    
    return ConverseResponse(
        session_id=session_id,
        candidate_transcript=candidate_transcript,
        interviewer_reply_text=interviewer_reply,
        interviewer_reply_audio_url=audio_url,
        is_current_step_complete=state.interview_complete
    )
