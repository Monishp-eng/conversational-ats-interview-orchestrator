from pydantic import BaseModel, Field
from typing import Optional

class StartInterviewRequest(BaseModel):
    session_id: Optional[str] = Field(default=None, description="Interview session UUID string")
    candidate_id: Optional[str] = Field(default=None, description="Candidate ID string")
    job_description_id: Optional[str] = Field(default="JD-SWE-AIML-EMEA-2026", description="Target job description ID")

class TurnRequest(BaseModel):
    session_id: str = Field(..., description="Interview session UUID string")
    candidate_transcript: Optional[str] = Field(default=None, description="Transcribed text spoken by the candidate")
    user_response: Optional[str] = Field(default=None, description="Transcribed text spoken by the candidate")

    def get_transcript(self) -> str:
        return self.candidate_transcript or self.user_response or ""

class ConverseRequest(BaseModel):
    session_id: str = Field(..., description="Interview session UUID string")
    audio_filename: str = Field(..., description="Uploaded audio file name")
    audio_content_type: str = Field(..., description="Uploaded audio MIME type")
