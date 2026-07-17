import sys
import os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from fastapi import FastAPI, Header, HTTPException, status
from pydantic import BaseModel, field_validator
from typing import List, Optional

from backend.orchestrator.graph import interview_graph

app = FastAPI(title="LangGraph Interview Orchestrator")

class StartInterviewRequest(BaseModel):
    candidate_id: str
    session_id: str

class StartInterviewResponse(BaseModel):
    session_id: str
    status: str
    steps: List[str]
    current_step: Optional[str] = None

class ConverseRequest(BaseModel):
    session_id: str
    candidate_id: str
    transcript: str

    @field_validator("transcript")
    @classmethod
    def transcript_must_not_be_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("transcript must not be blank")
        return value

class ConverseResponse(BaseModel):
    session_id: str
    current_step: Optional[str]
    interviewer_response: str
    is_completed: bool


def _session_config(session_id: str) -> dict:
    """Each interview session is one LangGraph thread — the checkpointer
    persists its state between /start and every /converse call."""
    return {"configurable": {"thread_id": session_id}}


@app.post("/api/v1/interview/start", response_model=StartInterviewResponse)
async def start_interview(
    payload: StartInterviewRequest,
    x_candidate_id: str = Header(default=""),
):
    """
    Kicks off the interview pipeline: runs resume screening, profile
    conversion, and interview planning, then PAUSES before the first
    conversation turn (interrupt_before=["converse"]).
    """
    initial_state = {
        "candidate_id": payload.candidate_id or x_candidate_id,
        "session_id": payload.session_id,
        "resume_accepted": False,
        "raw_resume_text": None,
        "candidate_profile": None,
        "interview_plan": None,
        "current_step_index": 0,
        "current_step_name": None,
        "chat_history": [],
        "candidate_transcript": None,
        "interviewer_response": None,
        "evaluations": {},
        "final_report": None,
        "notification_sent": None
    }

    if x_candidate_id and payload.candidate_id != x_candidate_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="candidate_id must match the authenticated candidate",
        )

    try:
        state = await interview_graph.ainvoke(initial_state, config=_session_config(payload.session_id))

        if not state.get("resume_accepted"):
            return StartInterviewResponse(
                session_id=payload.session_id,
                status="rejected_at_screening",
                steps=[],
            )

        return StartInterviewResponse(
            session_id=payload.session_id,
            status="planning_completed",
            steps=state.get("interview_plan") or [],
            current_step=state.get("current_step_name"),
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to start interview graph: {str(e)}"
        )


@app.post("/api/v1/interview/converse", response_model=ConverseResponse)
async def converse(payload: ConverseRequest, x_candidate_id: str = Header(default="")):
    """
    Processes ONE candidate dialogue turn:
      1. loads the session's REAL persisted state from the checkpointer,
      2. injects the candidate's transcript,
      3. resumes the graph (converse -> evaluations -> next pause or decision).
    """
    config = _session_config(payload.session_id)

    if x_candidate_id and payload.candidate_id != x_candidate_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="candidate_id must match the authenticated candidate",
        )

    snapshot = await interview_graph.aget_state(config)
    if snapshot is None or not snapshot.next:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No active interview found for this session_id (call /start first)"
        )

    if snapshot.values.get("candidate_id") != payload.candidate_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This interview session belongs to a different candidate",
        )

    try:
        # Inject this turn's transcript into the paused state, then resume
        await interview_graph.aupdate_state(config, {"candidate_transcript": payload.transcript})
        state = await interview_graph.ainvoke(None, config=config)

        completed = state.get("final_report") is not None
        return ConverseResponse(
            session_id=payload.session_id,
            current_step=state.get("current_step_name"),
            interviewer_response=state.get("interviewer_response") or "",
            is_completed=completed,
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Interview converse error: {str(e)}"
        )


@app.get("/health")
async def health():
    return {"status": "ok", "service": "orchestrator"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8020)
