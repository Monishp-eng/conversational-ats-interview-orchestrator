from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import MemorySaver
import httpx
from tenacity import AsyncRetrying, stop_after_attempt, wait_exponential
from typing import Dict, Any

from backend.orchestrator.state import InterviewState


async def post_with_retry(url: str, json_payload: dict | None = None, timeout: float = 30.0) -> httpx.Response:
    """
    Day 5 resilience: retries transient agent failures (3 attempts, exponential
    backoff 1s/2s/4s) before giving up and letting the node's fallback kick in.
    """
    async for attempt in AsyncRetrying(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=4),
        reraise=True,
    ):
        with attempt:
            async with httpx.AsyncClient() as client:
                response = await client.post(url, json=json_payload, timeout=timeout)
                response.raise_for_status()
                return response

# Downstream agent endpoint URLs
AGENTS = {
    "resume_screening": "http://localhost:8000",
    "candidate_profile": "http://localhost:8000",
    "interview_planner": "http://localhost:8000",
    "conversational_ai": "http://localhost:8000",
    "technical_eval": "http://localhost:8000",
    "integrity": "http://localhost:8000",
    "decision_reporting": "http://localhost:8000"
}


def _plan_step_label(step: Any, index: int) -> str:
    """Convert a rich planner step into a stable candidate-facing label."""
    if isinstance(step, str) and step.strip():
        return step.strip()
    if isinstance(step, dict):
        for key in ("objective", "focus_area", "title", "name"):
            value = step.get(key)
            if isinstance(value, str) and value.strip():
                return value.strip()
    return f"Interview stage {index + 1}"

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
        # Day 5: retried with exponential backoff (post_with_retry)
        response = await post_with_retry(
            f"{AGENTS['candidate_profile']}/api/v1/profile/generate",
            json_payload={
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
        # Day 5: retried with exponential backoff (post_with_retry)
        response = await post_with_retry(
            f"{AGENTS['interview_planner']}/api/v1/planner/create",
            json_payload={
                "candidate_id": state["candidate_id"],
                "job_description_id": "default-jd-1",
                "session_id": state["session_id"],
            }
        )
        data = response.json()
        raw_steps = data.get("steps", [])
        steps = [_plan_step_label(step, index) for index, step in enumerate(raw_steps)]
        if not steps:
            raise ValueError("Planner returned an empty interview plan")
        return {
            "interview_plan": steps,
            "current_step_index": 0,
            "current_step_name": steps[0] if steps else None
        }
    except Exception:
        fallback_steps = [
            "Introduction & Background Verification",
            "Deep-Dive into Past Projects",
            "Architectural Discussion & Problem Solving",
            "Behavioral & Team Collaboration",
            "Role Expectations & Candidate Q&A"
        ]
        return {
            "interview_plan": fallback_steps,
            "current_step_index": 0,
            "current_step_name": fallback_steps[0]
        }

async def converse_node(state: InterviewState) -> Dict[str, Any]:
    """
    Conducts ONE conversation turn.

    The graph is compiled with interrupt_before=["converse"], so execution
    PAUSES before this node until POST /api/v1/interview/converse injects
    the candidate's transcript (via update_state) and resumes the graph.

    NOTE: interviewer reply generation belongs to Sanjai's Conversational
    Agent (his current endpoint ingests audio directly from the frontend).
    How/whether the orchestrator fetches his reply text is an open interface
    decision for the team — until then this node uses a scripted reply and
    only advances the interview state.
    """
    step_name = state["current_step_name"]
    transcript = state.get("candidate_transcript") or ""
    print(f"[Orchestrator] Running Conversation Node ({step_name})...")

    interviewer_reply = f"[{step_name}] Thanks for that answer. Let's move on."
    # Use the conductor's adaptive reply when it is available.  Local
    # development remains usable if that optional service is offline.
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            response = await client.post(
                f"{AGENTS['conversational_ai']}/api/v1/interview/turn",
                json={
                    "session_id": state["session_id"],
                    "candidate_transcript": transcript,
                },
            )
            response.raise_for_status()
            reply = response.json().get("interviewer_reply_text")
            if isinstance(reply, str) and reply.strip():
                interviewer_reply = reply.strip()
    except (httpx.HTTPError, ValueError):
        pass

    # Advance the plan: this turn completed the current step
    plan = state.get("interview_plan") or []
    next_index = state.get("current_step_index", 0) + 1
    next_step = plan[next_index] if next_index < len(plan) else None

    new_history = list(state.get("chat_history") or [])
    new_history.append({"sender": "candidate", "text": transcript, "step": step_name})
    new_history.append({"sender": "interviewer", "text": interviewer_reply, "step": step_name})

    return {
        "chat_history": new_history,
        "interviewer_response": interviewer_reply,
        "candidate_transcript": None,          # consumed
        "current_step_index": next_index,
        "current_step_name": next_step,
    }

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
    evaluations = state.get("evaluations") or {}
    try:
        response = await post_with_retry(
            f"{AGENTS['decision_reporting']}/api/v1/report/generate",
            json_payload={
                "session_id": state["session_id"],
                "candidate_id": state["candidate_id"],
                "evaluations": evaluations,
            },
            timeout=10.0,
        )
        report = response.json()
        return {"final_report": {
            "overall_score": report.get("overall_score", 0.0),
            "decision": report.get("decision", "Hold"),
            "report_url": report.get("report_url"),
        }}
    except Exception:
        scores = [
            evaluations.get("technical_score"),
            evaluations.get("communication_score"),
            evaluations.get("integrity_score"),
        ]
        valid_scores = [float(score) for score in scores if isinstance(score, (int, float))]
        overall_score = round(sum(valid_scores) / len(valid_scores), 2) if valid_scores else 0.0
        decision = "Hire" if overall_score >= 75 and not evaluations.get("is_flagged_for_review") else "Hold"
        return {"final_report": {"overall_score": overall_score, "decision": decision}}

async def notification_node(state: InterviewState) -> Dict[str, Any]:
    """
    Calls Shaylaja's Notification Agent to send emails to candidate and recruiter
    after the final decision has been made.
    """
    print("[Orchestrator] Running Notification Node...")
    final_report = state.get("final_report") or {}
    session_id = state["session_id"]
    candidate_id = state["candidate_id"]
    decision = final_report.get("decision", "Hold")
    overall_score = final_report.get("overall_score", 0.0)

    # Fetch real candidate name & email from database
    candidate_name = candidate_id
    candidate_email = None
    recruiter_email = os.getenv("RECRUITER_EMAIL") or os.getenv("SMTP_USERNAME") or "monishpandian2006@gmail.com"

    try:
        from backend.shared.database.connection import SessionLocal
        from backend.shared.models.db_models import Candidate
        db_sess = SessionLocal()
        cand_row = db_sess.query(Candidate).filter(Candidate.id == candidate_id).first()
        if cand_row:
            candidate_name = cand_row.full_name or candidate_name
            candidate_email = cand_row.email
        db_sess.close()
    except Exception as dbe:
        print(f"   [Orchestrator] DB lookup warning: {dbe}")

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            # Send recruiter scorecard email
            await client.post(
                f"{AGENTS['decision_reporting']}/api/v1/notify/email",
                json={
                    "recipient_email": recruiter_email,
                    "subject": f"Interview Report - {candidate_name}",
                    "template_name": "recruiter_scorecard",
                    "template_data": {
                        "candidate_name": candidate_name,
                        "role_name": "Software Developer",
                        "overall_score": overall_score,
                        "scores": state.get("evaluations", {}),
                        "summary": final_report.get("summary", f"Decision: {decision}"),
                        "report_url": final_report.get("report_url") or f"http://localhost:8000/api/v1/report/pdf/{session_id}",
                    },
                    "session_id": session_id,
                }
            )
            print(f"   [Orchestrator] Recruiter scorecard email dispatched to {recruiter_email}.")

            # Send candidate notification email if real email available (or to recruiter as copy)
            target_candidate_email = candidate_email or recruiter_email
            template = "candidate_invitation" if decision in ("Hire", "Strong Hire") else "rejection"
            await client.post(
                f"{AGENTS['decision_reporting']}/api/v1/notify/email",
                json={
                    "recipient_email": target_candidate_email,
                    "subject": f"Interview Result - {decision} ({candidate_name})",
                    "template_name": template,
                    "template_data": {
                        "candidate_name": candidate_name,
                        "role_name": "Software Developer",
                        "decision": decision,
                        "overall_score": overall_score,
                    },
                    "session_id": session_id,
                }
            )
            print(f"   [Orchestrator] Candidate notification email dispatched to {target_candidate_email}.")
    except Exception as e:
        print(f"   [Orchestrator] Notification Agent offline or error: {e}. Skipping emails.")

    return {"notification_sent": True}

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
    converse_node increments current_step_index each turn, so this
    terminates once every step in the plan has been conducted.
    """
    plan = state.get("interview_plan") or []
    current_idx = state.get("current_step_index", 0)

    if current_idx < len(plan):
        # More steps remain: pause before the next conversation turn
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
workflow.add_node("send_notifications", notification_node)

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

workflow.add_edge("decision", "send_notifications")
workflow.add_edge("send_notifications", END)

# Compile Graph:
# - checkpointer persists state per session (thread_id = session_id) between
#   /start and each /converse call, so the interview survives across requests
# - interrupt_before=["converse"] pauses the graph each turn until the
#   candidate's answer arrives
# NOTE: MemorySaver is in-process only — swap for a Redis/Postgres checkpointer
# before the multi-worker demo deployment.
checkpointer = MemorySaver()
interview_graph = workflow.compile(
    checkpointer=checkpointer,
    interrupt_before=["converse"]
)
