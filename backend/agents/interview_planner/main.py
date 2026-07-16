import sys
import os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..")))

from fastapi import FastAPI, Depends, HTTPException, status
from sqlalchemy.orm import Session
import httpx
import json
import uuid

from backend.shared.config import settings
from backend.shared.database.connection import get_db
from backend.shared.models.db_models import CandidateProfile, InterviewSession, InterviewPlan
from backend.shared.schemas.agent_schemas import (
    CreatePlanRequest,
    CreatePlanResponse
)

app = FastAPI(title="Interview Planning Agent")

@app.post("/api/v1/planner/create", response_model=CreatePlanResponse)
async def create_plan(payload: CreatePlanRequest, db: Session = Depends(get_db)):
    """
    Interview Planning Agent:
    Assembles the candidate profile, queries the RAG Agent to fetch skills rubrics,
    calls the remote Gemma 3 model to generate a custom interview step agenda,
    stores it in PostgreSQL under the session, and returns the plan.
    """
    # 1. Fetch Candidate Profile from DB
    db_profile = db.query(CandidateProfile).filter(CandidateProfile.candidate_id == payload.candidate_id).first()
    if not db_profile:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Candidate profile not found for ID: {payload.candidate_id}. Run profile generation first."
        )

    profile_data = db_profile.profile_json
    skills = profile_data.get("skills", [])
    projects = [p.get("title", "") for p in profile_data.get("projects", [])]

    # 2. Retrieve grounded interview rubrics from Kiruthiga's RAG Agent
    rubrics_context = ""
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            # Query RAG service running on default port 8040
            rag_response = await client.post(
                "http://localhost:8040/api/v1/rag/retrieve",
                json={
                    "query": f"Fetch technical questions and evaluation rubrics for: {', '.join(skills[:3])}",
                    "category": "rubric",
                    "top_k": 2
                }
            )
            if rag_response.status_code == 200:
                results = rag_response.json().get("results", [])
                rubrics_context = "\n".join([r.get("text", "") for r in results])
    except Exception as e:
        # Fallback rubric context if RAG agent is not running yet
        print(f"RAG Retrieval failed: {e}. Using fallback default rubrics.")
        rubrics_context = """
        Default Python Rubric: Assess basic loops, list comprehensions, decorators, and FastAPI routers.
        Default Behavioral Rubric: Assess collaboration, team dynamics, and conflict resolution.
        """

    # 3. Call the remote Linux model server (Gemma 3 4B) to generate a customized interview flow
    prompt = f"""
    You are an expert HR Interview Planner. Create a structured step-by-step interview plan for a candidate based on their profile, target job context, and the grading rubrics.
    
    Candidate Skills: {', '.join(skills)}
    Candidate Projects: {', '.join(projects)}
    
    Grounded Evaluation Rubrics:
    {rubrics_context}
    
    Output MUST be a valid JSON object matching this schema:
    {{
        "steps": [
            "Step 1: Introduction (Icebreaker & Profile verification)",
            "Step 2: Project Discussion (Ask about specific candidate projects)",
            "Step 3: Core Technical assessment (Ask specific questions from the rubrics)",
            "Step 4: Live Coding problem",
            "Step 5: Behavioral & Soft skills assessment",
            "Step 6: Closing & Candidate Q&A"
        ]
    }}
    
    Output exactly between 5 to 7 steps total. Respond ONLY with the JSON object. Do not include markdown codeblocks or annotations.
    """

    plan_steps = []
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                f"{settings.MODEL_SERVER_URL}/api/generate",
                json={
                    "model": settings.MODEL_NAME,
                    "prompt": prompt,
                    "stream": False,
                    "format": "json"
                }
            )
            
            if response.status_code == 200:
                result = response.json()
                response_text = result.get("response", "").strip()
                plan_steps = json.loads(response_text).get("steps", [])
    except Exception as e:
        print(f"Error calling LLM planner: {e}")
        
    # Fallback plan steps if LLM call fails
    if not plan_steps:
        plan_steps = [
            "Introduction & Verification",
            f"Deep-dive: Projects ({', '.join(projects[:1]) if projects else 'Resume'})",
            f"Technical Assessment: {', '.join(skills[:2]) if skills else 'Programming'}",
            "Live Coding Challenge",
            "Behavioral & Soft Skills",
            "Closing & Candidate Q&A"
        ]

    # 4. Find or Create Active Interview Session
    session = db.query(InterviewSession).filter(
        InterviewSession.candidate_id == payload.candidate_id,
        InterviewSession.status == "Active"
    ).first()
    
    if not session:
        session = InterviewSession(candidate_id=payload.candidate_id, status="Active")
        db.add(session)
        db.commit()
        db.refresh(session)

    # 5. Save or Update Interview Plan in PostgreSQL
    db_plan = db.query(InterviewPlan).filter(InterviewPlan.session_id == session.id).first()
    if db_plan:
        db_plan.steps_order_json = plan_steps
        db_plan.current_step_index = 0
    else:
        db_plan = InterviewPlan(
            session_id=session.id,
            steps_order_json=plan_steps,
            current_step_index=0
        )
        db.add(db_plan)
        
    try:
        db.commit()
        db.refresh(db_plan)
    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Database error saving interview plan: {str(e)}"
        )

    # 6. Return response
    return CreatePlanResponse(
        plan_id=db_plan.id,
        steps=db_plan.steps_order_json,
        current_step_index=db_plan.current_step_index,
        session_id=session.id
    )

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8050)
