from fastapi import APIRouter, File, Form, HTTPException, UploadFile, Depends
from sqlalchemy.orm import Session

from backend.shared.database.connection import get_db
from backend.agents.conversational_ai.schemas.response import ConverseResponse
from backend.agents.conversational_ai.services.conversation_service import process_conversation

router = APIRouter(prefix="/api/v1/interview", tags=["converse"])


@router.post("/converse", response_model=ConverseResponse)
async def converse(
    session_id: str = Form(..., description="UUID string for the interview session"),
    audio: UploadFile = File(..., description="Candidate audio file upload"),
    db: Session = Depends(get_db)
) -> ConverseResponse:
    if audio.content_type not in (
        "audio/wav",
        "audio/x-wav",
        "audio/mpeg",
        "audio/mp3",
        "audio/x-m4a",
        "audio/x-mp3",
    ):
        raise HTTPException(status_code=400, detail="Unsupported audio content type")

    try:
        return await process_conversation(session_id=session_id, audio=audio, db=db)
    except ValueError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
