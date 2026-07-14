from pydantic import BaseModel, Field


class ConverseRequest(BaseModel):
    session_id: str = Field(..., description="Interview session UUID string")
    audio_filename: str = Field(..., description="Uploaded audio file name")
    audio_content_type: str = Field(..., description="Uploaded audio MIME type")
