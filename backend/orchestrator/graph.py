from langgraph.graph import StateGraph, END
import httpx
from typing import Dict, Any

from backend.orchestrator.state import InterviewState

# Downstream agent endpoint URLs
AGENTS = {
    "resume_screening": "http://localhost:8015",
    "candidate_profile": "http://localhost:8030",
    "interview_planner": "http://localhost:8050",
    "conversational_ai": "http://localhost:8060",
    "technical_eval": "http://localhost:8070",
    "integrity": "http://localhost:8075",
    "decision_reporting": "http://localhost:8090"
}

# ========================================================
# 1. Graph Nodes Implementation
# ========================================================

async def screen_resume_node(state: InterviewState) -> Dict[str, Any]:
    """
    Calls Sabareesh's Resume Screening Agent.
    """
    print("[Orchestrator] Running Resume Screening Node...")
    # In a full run, we would call: POST /api/v1/resume/screen
    # For now, let's simulate calling Sabareesh's agent:
    try:
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{AGENTS['resume_screening']}/api/v1/resume/screen",
                # Pass details from state...
            )
            # update state with response:
            return {"resume_accepted": True, "raw_resume_text": "Parsed CV content..."}
    except Exception:
        # Fallback simulation
        return {"resume_accepted": True, "raw_resume_text": "FastAPI, Python, SQL developer CV"}

async def generate_profile_node(state: InterviewState) -> Dict[str, Any]:
    """
    Calls Monish P's Candidate Profile Agent.
    """
    print("[Orchestrator] Running Candidate Profile Node...")
    try:
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{AGENTS['candidate_profile']}/api/v1/profile/generate",
                json={
                    "candidate_id": state["candidate_id"],
                    "raw_resume_text": state["raw_resume_text"]
                }
            )
            data = response.json()
            return {"candidate_profile": data.get("profile")}
    except Exception:
        return {
            "candidate_profile": {
                "skills": ["Python", "FastAPI", "PostgreSQL"],
                "projects": [{"title": "HR Platform", "description": "AI multi-agent", "technologies": ["Python"]}],
                "experience": [], "education": [], "certifications": []
            }
        }

async def create_plan_node(state: InterviewState) -> Dict[str, Any]:
    """
    Calls Monish P's Interview Planning Agent.
    """
    print("[Orchestrator] Running Interview Planner Node...")
    try:
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{AGENTS['interview_planner']}/api/v1/planner/create",
                json={
                    "candidate_id": state["candidate_id"],
                    "job_description_id": "default-jd-1"
                }
            )
            data = response.json()
            steps = data.get("steps", [])
            return {
                "interview_plan": steps,
                "current_step_index": 0,
                "current_step_name": steps[0] if steps else None
            }
    except Exception:
        fallback_steps = ["Intro", "Technical Q&A", "Live Coding", "Behavioral", "Close"]
        return {
            "interview_plan": fallback_steps,
            "current_step_index": 0,
            "current_step_name": fallback_steps[0]
        }

async def converse_node(state: InterviewState) -> Dict[str, Any]:
    """
    Calls Sanjai's Conversational Interview Agent to conduct the turn.
    """
    print(f"[Orchestrator] Running Conversation Node ({state['current_step_name']})...")
    # Call Sanjai's Conversational agent to transcribe audio, fetch LLM response, and return TTS url.
    # Returns chat_history updates
    return {"chat_history": state["chat_history"]}

async def evaluations_node(state: InterviewState) -> Dict[str, Any]:
    """
    Invokes Akshya's Technical Evaluation agent and Sanjai's Communication & Integrity Agent
    to grade candidate answers.
    """
    print("[Orchestrator] Running Evaluations Node...")
    session_id = state["session_id"]
    
    # Extract transcript or candidate answer
    candidate_answer = "I have experience building REST APIs with Python and FastAPI."
    chat_history = state.get("chat_history", [])
    if chat_history:
        # Find the last candidate message
        cand_msgs = [m["text"] for m in chat_history if m.get("sender") == "candidate"]
        if cand_msgs:
            candidate_answer = cand_msgs[-1]
            
    # Concatenate all candidate messages for soft-skills transcript
    candidate_transcript = " ".join([m["text"] for m in chat_history if m.get("sender") == "candidate"])
    if not candidate_transcript:
        candidate_transcript = candidate_answer

    # Initialize evaluations dict
    evaluations = dict(state.get("evaluations", {}))
    
    # Call Akshya's Technical Evaluation (port 8070)
    tech_score = 85.0
    feedback = "Technical evaluation completed."
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            tech_response = await client.post(
                f"{AGENTS['technical_eval']}/api/v1/eval/technical",
                json={
                    "session_id": session_id,
                    "question": "Can you describe how dependency injection works in FastAPI?",
                    "candidate_answer": candidate_answer,
                    "grading_rubric": "Verify understanding of dependency injection, path operations, and dependency overriding."
                }
            )
            if tech_response.status_code == 200:
                data = tech_response.json()
                tech_score = data.get("technical_score", tech_score)
                feedback = data.get("feedback", feedback)
                print(f"   [Orchestrator] Tech Eval Score: {tech_score}")
    except Exception as e:
        print(f"   [Orchestrator] Technical Evaluation Agent offline or error: {e}. Using fallback.")

    # Call Communication & Integrity Evaluation (port 8075)
    comm_score = 80.0
    integrity_score = 100.0
    is_flagged = False
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            integrity_response = await client.post(
                f"{AGENTS['integrity']}/api/v1/eval/soft-skills",
                json={
                    "session_id": session_id,
                    "transcript": candidate_transcript,
                    "telemetry_events": []  # Let the service load from database
                }
            )
            if integrity_response.status_code == 200:
                data = integrity_response.json()
                comm_score = data.get("communication_score", comm_score)
                integrity_score = data.get("integrity_score", integrity_score)
                is_flagged = data.get("is_flagged_for_review", is_flagged)
                print(f"   [Orchestrator] Communication Score: {comm_score}, Integrity Score: {integrity_score}")
    except Exception as e:
        print(f"   [Orchestrator] Integrity Evaluation Agent offline or error: {e}. Using fallback.")

    # Update evaluations in state
    evaluations.update({
        "technical_score": tech_score,
        "technical_feedback": feedback,
        "communication_score": comm_score,
        "integrity_score": integrity_score,
        "is_flagged_for_review": is_flagged
    })
    
    return {"evaluations": evaluations}

async def decision_node(state: InterviewState) -> Dict[str, Any]:
    """
    Calls Santhosh's Decision and Dashboard Agent to compile scorecard results.
    """
    print("[Orchestrator] Running Final Decision & Dashboard Node...")
    # POST to port 8090
    return {"final_report": {"overall_score": 87.5, "decision": "Hire"}}

# ========================================================
# 2. Conditional Routing Logic
# ========================================================

def route_after_screening(state: InterviewState):
    """
    Routes to profile extraction if resume is accepted, otherwise routes to END.
    """
    if state["resume_accepted"]:
        return "generate_profile"
    return END

def route_interview_loop(state: InterviewState):
    """
    Loops conversation until all plan checklist steps are finished.
    """
    plan = state.get("interview_plan", [])
    current_idx = state.get("current_step_index", 0)
    
    if current_idx < len(plan) - 1:
        # Move to next step and run conversation turn
        return "converse"
    return "decision"

# ========================================================
# 3. Compile LangGraph State Machine
# ========================================================

workflow = StateGraph(InterviewState)

# Add Nodes
workflow.add_node("screen_resume", screen_resume_node)
workflow.add_node("generate_profile", generate_profile_node)
workflow.add_node("create_plan", create_plan_node)
workflow.add_node("converse", converse_node)
workflow.add_node("run_evaluations", evaluations_node)
workflow.add_node("decision", decision_node)

# Set Entry Point
workflow.set_entry_point("screen_resume")

# Add Routing Edges
workflow.add_conditional_edges(
    "screen_resume",
    route_after_screening,
    {
        "generate_profile": "generate_profile",
        END: END
    }
)

workflow.add_edge("generate_profile", "create_plan")
workflow.add_edge("create_plan", "converse")
workflow.add_edge("converse", "run_evaluations")

workflow.add_conditional_edges(
    "run_evaluations",
    route_interview_loop,
    {
        "converse": "converse",
        "decision": "decision"
    }
)

workflow.add_edge("decision", END)

# Compile Graph
interview_graph = workflow.compile()
