import sys
import os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from fastapi import FastAPI, HTTPException, status
from pydantic import BaseModel
from typing import List, Dict, Any, Optional

from backend.orchestrator.graph import interview_graph

app = FastAPI(title="LangGraph Interview Orchestrator")

class StartInterviewRequest(BaseModel):
    candidate_id: str
    session_id: str

class StartInterviewResponse(BaseModel):
    session_id: str
    status: str
    steps: List[str]

class ConverseRequest(BaseModel):
    session_id: str
    candidate_id: str
    transcript: str

class ConverseResponse(BaseModel):
    session_id: str
    current_step: str
    interviewer_response: str
    is_completed: bool

@app.post("/api/v1/interview/start", response_model=StartInterviewResponse)
async def start_interview(payload: StartInterviewRequest):
    """
    Kicks off the interview pipeline: runs resume screening,
    profile conversion, and interview planning stages.
    """
    initial_state = {
        "candidate_id": payload.candidate_id,
        "session_id": payload.session_id,
        "resume_accepted": False,
        "raw_resume_text": None,
        "candidate_profile": None,
        "interview_plan": None,
        "current_step_index": 0,
        "current_step_name": None,
        "chat_history": [],
        "evaluations": {},
        "final_report": None
    }

    try:
        # Run graph execution synchronously up to the first conversation turn
        # StateGraph compile supports async running
        final_state = await interview_graph.ainvoke(initial_state)
        
        return StartInterviewResponse(
            session_id=payload.session_id,
            status="planning_completed",
            steps=final_state.get("interview_plan", [])
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to start interview graph: {str(e)}"
        )

@app.post("/api/v1/interview/converse", response_model=ConverseResponse)
async def converse(payload: ConverseRequest):
    """
    Processes a candidate dialogue turn. Updates chat history,
    triggers parallel evaluation agents, and checks if all plan steps are finished.
    """
    # 1. Fetch current session state from database or memory cache (e.g. Redis)
    # For now, we simulate pulling the current state and updating the turn:
    current_state = {
        "candidate_id": payload.candidate_id,
        "session_id": payload.session_id,
        "resume_accepted": True,
        "raw_resume_text": "Parsed CV text...",
        "candidate_profile": {},
        "interview_plan": ["Intro", "Technical Q&A", "Live Coding", "Behavioral", "Close"],
        "current_step_index": 1,
        "current_step_name": "Technical Q&A",
        "chat_history": [{"sender": "candidate", "text": payload.transcript}],
        "evaluations": {},
        "final_report": None
    }

    try:
        # 2. Invoke the graph loop for evaluations and state increments
        final_state = await interview_graph.ainvoke(current_state)
        
        plan = final_state.get("interview_plan", [])
        idx = final_state.get("current_step_index", 0)
        
        return ConverseResponse(
            session_id=payload.session_id,
            current_step=final_state.get("current_step_name", "Technical Q&A"),
            interviewer_response="Good answer. Let's move to the next question...",
            is_completed=(idx >= len(plan) - 1)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Interview converse error: {str(e)}"
        )

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8020)
