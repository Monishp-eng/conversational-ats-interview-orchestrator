import sys
import os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..")))

from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from pydantic import BaseModel

app = FastAPI(title="Conversational Interview Agent")

class ConversationResponse(BaseModel):
    transcript: str
    interviewer_reply: str
    audio_url: str

@app.post("/api/v1/interview/converse", response_model=ConversationResponse)
async def converse(
    session_id: str = Form(...),
    audio_file: UploadFile = File(...)
):
    """
    Simulates speech-to-text transcription via Whisper and returns
    interviewer reply text and audio generation URL.
    """
    return ConversationResponse(
        transcript="I have experience building REST APIs with Python and FastAPI.",
        interviewer_reply="That sounds great. Can you describe how dependency injection works in FastAPI?",
        audio_url=f"/static/audio/{session_id}/turn_1.mp3"
    )

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8060)
