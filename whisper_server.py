import logging
import tempfile
from pathlib import Path

import uvicorn
from fastapi import FastAPI, File, UploadFile
from faster_whisper import WhisperModel

app = FastAPI(title="Whisper Speech-to-Text Server", version="1.0.0")

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

MODEL_SIZE = "base"
model = None


def load_model():
    """Load the Whisper model on startup."""
    global model
    logger.info(f"Loading Whisper model: {MODEL_SIZE}")
    model = WhisperModel(MODEL_SIZE, device="cpu", compute_type="int8")
    logger.info("Whisper model loaded successfully")


@app.on_event("startup")
async def startup_event():
    load_model()


@app.get("/")
async def health():
    return {"status": "ok", "service": "whisper"}


@app.post("/v1/audio/transcriptions")
async def transcribe(file: UploadFile = File(...)):
    """Transcribe audio file using Whisper (OpenAI-compatible endpoint)."""
    if not file.filename:
        return {"error": "No file uploaded"}, 400

    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=".wav") as tmp:
            contents = await file.read()
            tmp.write(contents)
            tmp_path = tmp.name

        logger.info(f"Transcribing file: {file.filename}")
        segments, info = model.transcribe(tmp_path, language="en")
        transcript = " ".join(segment.text for segment in segments).strip()

        Path(tmp_path).unlink()

        logger.info(f"Transcription complete: {transcript[:50]}...")
        return {"text": transcript}

    except Exception as exc:
        logger.exception("Transcription failed")
        return {"error": str(exc)}, 500


if __name__ == "__main__":
    load_model()
    uvicorn.run(app, host="0.0.0.0", port=9000, log_level="info")
