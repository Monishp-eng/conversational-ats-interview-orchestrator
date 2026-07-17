from typing import TypedDict, List, Dict, Any, Optional

class InterviewState(TypedDict):
    """
    State definition for the LangGraph Orchestrator.
    This dict holds all state elements passed from node to node.
    """
    candidate_id: str
    session_id: str
    
    # Resume screening status
    resume_accepted: bool
    raw_resume_text: Optional[str]
    
    # Candidate profile extracted
    candidate_profile: Optional[Dict[str, Any]]
    
    # Interview planning
    interview_plan: Optional[List[str]]
    current_step_index: int
    current_step_name: Optional[str]
    
    # Chat conversation history
    # List of turns: [{"sender": "candidate/interviewer", "text": "...", "timestamp": "..."}]
    chat_history: List[Dict[str, Any]]

    # Current dialogue turn (set by /converse before resuming the graph,
    # consumed by the converse node)
    candidate_transcript: Optional[str]
    interviewer_response: Optional[str]
    
    # Accumulated evaluation results from technical, coding, soft-skills
    evaluations: Dict[str, Any]
    
    # Final recruitment decision synthesis
    final_report: Optional[Dict[str, Any]]

    # Notification status
    notification_sent: Optional[bool]
