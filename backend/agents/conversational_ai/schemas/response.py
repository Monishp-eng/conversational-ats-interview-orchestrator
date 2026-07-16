from pydantic import BaseModel, Field
from typing import Optional, Dict, Any, List

class ConverseResponse(BaseModel):
    session_id: str = Field(..., description="Interview session UUID string")
    candidate_transcript: str = Field(default="", description="Transcribed text from the candidate audio or input")
    interviewer_reply_text: str = Field(..., description="Interviewer reply text for the candidate")
    interviewer_reply_audio_url: str = Field(..., description="URL for the synthesized interviewer reply audio")
    is_current_step_complete: bool = Field(
        default=False,
        description="Whether the current internal stage is complete",
    )
    is_completed: bool = Field(
        default=False,
        description="Whether the entire interview has officially concluded"
    )
    difficulty_level: str = Field(
        default="Normal",
        description="Current adaptive difficulty level"
    )
    memory_state: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Internal structured memory and evaluation summary (FOR INTERNAL DIAGNOSTICS ONLY, NEVER EXPOSE TO CANDIDATE UI)"
    )

class MemoryStateResponse(BaseModel):
    session_id: str
    current_stage: str
    current_focus_topic: Optional[str] = None
    topics_covered: List[str] = []
    pending_topics: List[str] = []
    detected_skills: List[str] = []
    unexpected_topics: List[str] = []
    strong_areas: List[str] = []
    weak_areas: List[str] = []
    evaluation_signals: Dict[str, float] = {}
    difficulty_level: str = "Normal"
    conversation_history: List[Dict[str, str]] = []
