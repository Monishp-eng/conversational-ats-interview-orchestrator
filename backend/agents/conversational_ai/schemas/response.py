from pydantic import BaseModel, Field


class ConverseResponse(BaseModel):
    session_id: str = Field(..., description="Interview session UUID string")
    candidate_transcript: str = Field(..., description="Transcribed text from the candidate audio")
    interviewer_reply_text: str = Field(..., description="Interviewer reply text for the candidate")
    interviewer_reply_audio_url: str = Field(..., description="URL for the synthesized interviewer reply audio")
    is_current_step_complete: bool = Field(
        default=False,
        description="Whether the current interview step is complete",
    )
