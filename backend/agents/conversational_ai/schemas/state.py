from pydantic import BaseModel, Field
from typing import List, Dict, Any, Optional

class DialogueTurn(BaseModel):
    speaker: str = Field(description="Must be 'candidate' or 'interviewer'")
    text: str = Field(description="Text of the turn (transcribed or typed)")
    audio_url: Optional[str] = Field(default=None, description="URL of the audio file if generated")
    is_vague: bool = Field(default=False, description="Flagged by vagueness guardrail")
    is_insufficient: bool = Field(default=False, description="Flagged as insufficient answer")

class SkillCoverage(BaseModel):
    skill_name: str
    questions_asked: int = 0
    correctness_sum: float = 0.0
    depth_sum: float = 0.0
    reasoning_sum: float = 0.0

class InterviewState(BaseModel):
    session_id: str
    candidate_id: str
    current_question_index: int = 0
    skill_coverage: Dict[str, SkillCoverage] = Field(default_factory=dict)
    question_history: List[Dict[str, Any]] = Field(default_factory=list) # [{"question": "...", "skill": "...", "difficulty": 3, "scores": {...}}]
    chat_history: List[DialogueTurn] = Field(default_factory=list)
    vagueness_warnings_count: int = 0
    current_difficulty: int = 3 # 1 to 5
    current_skill: Optional[str] = None
    interview_complete: bool = False
