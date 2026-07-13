from langgraph.graph import StateGraph, END
import httpx
from typing import Dict, Any

from backend.orchestrator.state import InterviewState

# Downstream agent endpoint URLs
AGENTS = {
    "resume_screening": "http://localhost:8020",
    "candidate_profile": "http://localhost:8030",
    "interview_planner": "http://localhost:8050",
    "conversational_ai": "http://localhost:8060",
    "technical_eval": "http://localhost:8070",
    "coding_eval": "http://localhost:8080",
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
    Invokes Akshya's Technical Evaluation and Shaylaja's Coding Assessment
    agents in parallel based on the current interview stage, updating scores.
    """
    print("[Orchestrator] Running Parallel Evaluations Node...")
    # Gather logs and submit to eval ports 8070 (Akshya) and 8080 (Shaylaja)
    return {"evaluations": {"technical_score": 85.0, "coding_score": 90.0}}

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
