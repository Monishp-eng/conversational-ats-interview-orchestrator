import sys
import os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..")))

from fastapi import FastAPI, Depends, HTTPException, status, Body
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
import httpx
import json
import uuid
from pydantic import BaseModel
import logging
from typing import List, Optional, Dict, Any

logger = logging.getLogger("interview_planner")

from backend.shared.config import settings
from backend.shared.database.connection import get_db
from backend.shared.models.db_models import CandidateProfile, InterviewSession, InterviewPlan, Candidate, Resume
from backend.shared.schemas.agent_schemas import (
    CreatePlanRequest,
    CreatePlanResponse
)

app = FastAPI(title="Interview Planning Agent")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class SeedProfileRequest(BaseModel):
    candidate_id: Optional[str] = None
    full_name: str = "Monish P (AI/ML Engineer)"
    skills: List[str] = ["Python", "FastAPI", "PyTorch", "LLM Fine-tuning", "Kubernetes"]
    projects: List[Dict[str, Any]] = [
        {"title": "Conversational ATS Orchestrator", "description": "Agentic AI interview system with multi-agent orchestration."},
        {"title": "Real-time Voice Screening Engine", "description": "WebRTC and Whisper powered live assessment loop."}
    ]


class UpdatePlanRequest(BaseModel):
    session_id: str
    candidate_summary: Optional[str] = None
    technical_domains: Optional[List[str]] = None
    steps: List[Any]

@app.get("/api/v1/planner/profiles")
async def list_profiles(db: Session = Depends(get_db)):
    """List all available candidate profiles for testing inside the standalone UI."""
    profiles = db.query(CandidateProfile).all()
    result = []
    for p in profiles:
        cand = db.query(Candidate).filter(Candidate.id == p.candidate_id).first()
        name = cand.full_name if cand else f"Candidate ({p.candidate_id[:8]}...)"
        result.append({
            "candidate_id": str(p.candidate_id),
            "full_name": name,
            "skills": p.profile_json.get("skills", []) if p.profile_json else []
        })
    return {"profiles": result}

@app.post("/api/v1/planner/seed_profile")
async def seed_profile(payload: SeedProfileRequest, db: Session = Depends(get_db)):
    """Seed or update a candidate profile on the fly for standalone testing of the Planner Agent."""
    cand_id = payload.candidate_id or str(uuid.uuid4())
    cand = db.query(Candidate).filter(Candidate.id == cand_id).first()
    if not cand:
        cand = Candidate(id=cand_id, email=f"{cand_id[:8]}@example.com", password_hash="hashed", full_name=payload.full_name)
        db.add(cand)
        db.commit()
    
    prof_json = {
        "skills": payload.skills,
        "projects": payload.projects,
        "experience": [{"company": "AI Research Labs", "role": "SWE Intern", "duration": "1 year"}],
        "education": [{"degree": "B.Tech Computer Science", "school": "Tech University"}]
    }
    
    db_prof = db.query(CandidateProfile).filter(CandidateProfile.candidate_id == cand_id).first()
    if db_prof:
        db_prof.profile_json = prof_json
    else:
        db_prof = CandidateProfile(candidate_id=cand_id, profile_json=prof_json)
        db.add(db_prof)
    
    db.commit()
    db.refresh(db_prof)
    return {"status": "success", "candidate_id": cand_id, "profile": prof_json}

@app.get("/api/v1/planner/session/{session_id}", response_model=CreatePlanResponse)
@app.get("/api/v1/planner/{session_id}", response_model=CreatePlanResponse)
async def get_plan_by_session(session_id: str, db: Session = Depends(get_db)):
    """Fetch the generated interview plan for a given session ID (or seed default if not exists)."""
    db_plan = db.query(InterviewPlan).filter(InterviewPlan.session_id == session_id).first()
    if not db_plan:
        # Create default initial 4-stage plan for this session
        default_steps = [
            {"step_number": 1, "objective": "Technical Background & Key Projects", "focus_area": "Experience", "skills_probed": ["React", "TypeScript", "Frontend Architecture"], "topics_to_explore": ["Component Design", "State Management"]},
            {"step_number": 2, "objective": "State Management & Performance Optimization", "focus_area": "Performance", "skills_probed": ["Redux", "Hooks", "Virtual DOM"], "topics_to_explore": ["Memoization", "Bundle Splitting"]},
            {"step_number": 3, "objective": "REST APIs & Asynchronous Data Flow", "focus_area": "API Integration", "skills_probed": ["Async/Await", "Error Handling", "WebSockets"], "topics_to_explore": ["Data Fetching", "Caching"]},
            {"step_number": 4, "objective": "Team Collaboration & Testing Practices", "focus_area": "Soft Skills & Testing", "skills_probed": ["Unit Testing", "Jest", "Git"], "topics_to_explore": ["Code Review", "CI/CD"]}
        ]
        db_plan = InterviewPlan(
            session_id=session_id,
            steps_order_json={"steps": default_steps, "candidate_summary": "Candidate technical profile", "technical_domains": ["Frontend", "Full Stack"]},
            current_step_index=0
        )
        db.add(db_plan)
        db.commit()
        db.refresh(db_plan)
    
    plan_data = db_plan.steps_order_json
    if isinstance(plan_data, str):
        try:
            plan_data = json.loads(plan_data)
        except Exception:
            plan_data = {}
            
    candidate_summary = plan_data.get("candidate_summary", "")
    technical_domains = plan_data.get("technical_domains", [])
    projects_to_explore = plan_data.get("projects_to_explore", [])
    competencies = plan_data.get("competencies", [])
    steps = plan_data.get("steps", [])
    
    normalized_steps = []
    for step in steps:
        if isinstance(step, str):
            normalized_steps.append({
                "step_number": len(normalized_steps) + 1,
                "objective": step,
                "focus_area": step,
                "skills_probed": [],
                "topics_to_explore": [],
                "rubric_anchor": ""
            })
        elif isinstance(step, dict):
            sp = step.get("skills_probed", [])
            if isinstance(sp, str):
                if "," in sp:
                    sp_list = [x.strip() for x in sp.split(",") if x.strip()]
                else:
                    sp_list = [x.strip() for x in sp.split() if x.strip()]
            elif isinstance(sp, list):
                sp_list = sp
            else:
                sp_list = []
                
            te = step.get("topics_to_explore", [])
            if isinstance(te, str):
                te_list = [x.strip() for x in te.split(",") if x.strip()] if "," in te else [te]
            elif isinstance(te, list):
                te_list = te
            else:
                te_list = []
                
            normalized_steps.append({
                "step_number": step.get("step_number") or (len(normalized_steps) + 1),
                "objective": step.get("objective") or step.get("focus_area") or "",
                "focus_area": step.get("focus_area") or step.get("objective") or "",
                "skills_probed": sp_list,
                "topics_to_explore": te_list,
                "rubric_anchor": step.get("rubric_anchor") or ""
            })

    return CreatePlanResponse(
        plan_id=db_plan.id,
        session_id=session_id,
        candidate_summary=candidate_summary,
        technical_domains=technical_domains,
        projects_to_explore=projects_to_explore,
        competencies=competencies,
        steps=normalized_steps,
        current_step_index=db_plan.current_step_index
    )


@app.post("/api/v1/planner/update", response_model=CreatePlanResponse)
async def update_plan(payload: UpdatePlanRequest, db: Session = Depends(get_db)):
    """Manually update/override the interview plan steps."""
    from sqlalchemy.orm.attributes import flag_modified
    logger = logging.getLogger("interview_planner")
    logger.info(f"Updating plan for session {payload.session_id}")
    
    db_plan = db.query(InterviewPlan).filter(InterviewPlan.session_id == payload.session_id).first()
    if not db_plan:
        db_plan = InterviewPlan(
            session_id=payload.session_id,
            steps_order_json={"steps": payload.steps, "candidate_summary": payload.candidate_summary or "Candidate profile", "technical_domains": payload.technical_domains or ["Technical"]},
            current_step_index=0
        )
        db.add(db_plan)
    else:
        # Load current json
        plan_data = db_plan.steps_order_json
        if isinstance(plan_data, str):
            try:
                plan_data = json.loads(plan_data)
            except Exception:
                plan_data = {}
        elif not isinstance(plan_data, dict):
            plan_data = {}
                
        # Update fields
        if payload.candidate_summary is not None:
            plan_data["candidate_summary"] = payload.candidate_summary
        if payload.technical_domains is not None:
            plan_data["technical_domains"] = payload.technical_domains
            
        # Update steps
        plan_data["steps"] = payload.steps
        
        # Save back to database
        db_plan.steps_order_json = dict(plan_data)
        flag_modified(db_plan, "steps_order_json")
        
    try:
        db.commit()
        db.refresh(db_plan)
        logger.info(f"Successfully updated plan in database for session {payload.session_id}")
    except Exception as exc:
        db.rollback()
        logger.error(f"Failed to save updated plan: {exc}")
        
    # Return normalized plan
    return await get_plan_by_session(payload.session_id, db)


@app.post("/api/v1/planner/create", response_model=CreatePlanResponse)
async def create_plan(payload: CreatePlanRequest, db: Session = Depends(get_db)):
    """
    Comprehensive Interview Planning Agent:
    Leverages full candidate knowledge from RAG, candidate profile, and job description
    to discover projects, extract competency groups, and generate adaptive interview objectives.
    """
    # 1. Fetch Candidate Profile & Candidate Entity from DB
    db_profile = db.query(CandidateProfile).filter(CandidateProfile.candidate_id == payload.candidate_id).first()
    if not db_profile:
        # Ensure Candidate parent record exists to prevent ForeignKeyViolation
        cand_record = db.query(Candidate).filter(Candidate.id == payload.candidate_id).first()
        if not cand_record:
            cand_record = Candidate(
                id=payload.candidate_id,
                email=f"{payload.candidate_id[:8]}@example.com",
                password_hash="hashed",
                full_name=payload.candidate_id
            )
            db.add(cand_record)
            db.commit()

        resume = db.query(Resume).filter(Resume.candidate_id == payload.candidate_id).first()
        if resume and resume.parsed_json:
            prof_json = {
                "skills": resume.parsed_json.get("technologies", []) or ["Python", "System Design", "Algorithms"],
                "projects": [{"name": "Key Engineering Work", "description": resume.parsed_json.get("resume_summary", "Candidate resume experience and projects.")}],
                "experience": [],
                "education": []
            }
        else:
            prof_json = {
                "skills": ["Python", "FastAPI", "AI/ML", "Microservices", "System Design"],
                "projects": [{"name": "Engineering Platform", "description": "Developed scalable systems and distributed AI applications."}],
                "experience": [{"company": "Technology Labs", "role": "Senior Engineer", "duration": "5+ years"}],
                "education": [{"degree": "Computer Science", "school": "Technical University"}]
            }
        db_profile = CandidateProfile(candidate_id=payload.candidate_id, profile_json=prof_json)
        db.add(db_profile)
        db.commit()
        db.refresh(db_profile)

    profile_data = db_profile.profile_json or {}
    skills = profile_data.get("skills", [])
    raw_projects = profile_data.get("projects", [])
    experiences = profile_data.get("experience", [])
    education = profile_data.get("education", [])

    # Fetch candidate name
    cand = db.query(Candidate).filter(Candidate.id == payload.candidate_id).first()
    cand_name = cand.full_name if (cand and cand.full_name) else payload.candidate_id

    # 2. Query RAG Knowledge Base using the comprehensive retrieval prompt
    rag_retrieved_context = ""
    rubrics_context = ""
    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            # Primary RAG Query: Entire Resume Context
            retrieval_query = (
                "Retrieve every important piece of information from the candidate's resume that should be explored during a technical interview. "
                "Include: Professional summary, Experience, Projects, Technical skills, Frameworks, Architecture, Databases, Cloud, AI/ML, "
                "Leadership, Research, Certifications, Achievements, Engineering decisions, Technologies, Communication experience. Group similar topics together."
            )
            rag_resp = await client.post(
                "http://localhost:8000/api/v1/rag/retrieve",
                json={"query": retrieval_query, "category": payload.candidate_id, "top_k": 8}
            )
            if rag_resp.status_code == 200:
                results = rag_resp.json().get("results", [])
                rag_retrieved_context = "\n".join([f"• {r.get('text', '')} (score: {r.get('score', 0.9):.2f})" for r in results])

            # Secondary RAG Query: Technical & Behavioral Rubrics
            rubric_resp = await client.post(
                "http://localhost:8000/api/v1/rag/retrieve",
                json={"query": f"Evaluation rubrics and deep dive topics for: {', '.join(skills[:5])}", "category": "rubric", "top_k": 4}
            )
            if rubric_resp.status_code == 200:
                rub_results = rubric_resp.json().get("results", [])
                rubrics_context = "\n".join([f"• {r.get('text', '')}" for r in rub_results])
    except Exception as e:
        print(f"RAG Retrieval failed or offline ({e}). Using full candidate profile fallback grounding.")
        rag_retrieved_context = f"Full Profile Skills: {', '.join(skills)}\nProjects Count: {len(raw_projects)}\nExperience: {json.dumps(experiences)}"
        rubrics_context = "Assess system design tradeoffs, architectural mastery, practical coding proficiency, and clear communication."

    # 3. Build Competency Groups (Do not limit to 2 skills!)
    competencies_list = []
    domain_buckets = {
        "Backend Engineering": ["FastAPI", "Python", "REST APIs", "Spring Boot", "Java", "Node.js", "Django", "Flask", "GraphQL", "gRPC"],
        "Distributed Systems & Data": ["Kafka", "Redis", "PostgreSQL", "Microservices", "RabbitMQ", "Cassandra", "MongoDB", "SQL", "Spark"],
        "Cloud & DevOps": ["Docker", "Kubernetes", "AWS", "Terraform", "CI/CD", "GCP", "Azure", "Linux", "Prometheus", "Grafana"],
        "AI & Machine Learning": ["RAG", "Vector Databases", "LLMs", "Embeddings", "PyTorch", "TensorFlow", "Fine-tuning", "LangChain", "Milvus"],
        "Frontend & UI": ["React", "TypeScript", "Next.js", "JavaScript", "HTML", "CSS", "Tailwind", "Vue"],
        "System Design & Scalability": ["Scalability", "Caching", "Observability", "Load Balancing", "Architecture", "High Availability"],
        "Behavioral & Leadership": ["Leadership", "Communication", "Problem Solving", "Mentorship", "Agile", "Ownership", "Code Reviews"]
    }

    found_domains = []
    for domain, keywords in domain_buckets.items():
        matched = [s for s in skills if any(k.lower() in s.lower() or s.lower() in k.lower() for k in keywords)]
        for proj in raw_projects:
            desc = proj.get("description", "") if isinstance(proj, dict) else ""
            for k in keywords:
                if k.lower() in desc.lower() and k not in matched:
                    matched.append(k)
        if matched or domain in ["System Design & Scalability", "Behavioral & Leadership"]:
            unique_matched = list(dict.fromkeys(matched))
            if not unique_matched and domain == "System Design & Scalability":
                unique_matched = ["Microservices Architecture", "Latency Optimization", "Data Modeling"]
            if not unique_matched and domain == "Behavioral & Leadership":
                unique_matched = ["Teamwork", "Agile Delivery", "Technical Communication"]
            competencies_list.append({
                "domain": domain,
                "skills": unique_matched,
                "evaluation_focus": f"Assess depth in {domain.lower()} including production reliability, tradeoffs, and best practices."
            })
            found_domains.append(domain)

    # 4. Project Discovery (Extract ALL important projects)
    discovered_projects = []
    for p in raw_projects:
        if isinstance(p, dict):
            p_name = p.get("title") or p.get("name") or "Core Project"
            p_desc = p.get("description", "")
            p_tech = p.get("technologies", [])
            if not p_tech and isinstance(skills, list):
                p_tech = [s for s in skills if s.lower() in p_desc.lower()][:4]
                if not p_tech:
                    p_tech = skills[:3]
            discovered_projects.append({
                "name": p_name,
                "description": p_desc,
                "technologies": p_tech,
                "focus_areas": [
                    f"Examine architectural choices and data flow in {p_name}.",
                    "Explore key engineering decisions, scaling bottlenecks, and production tradeoffs."
                ]
            })
        elif isinstance(p, str):
            discovered_projects.append({
                "name": p,
                "description": f"Engineering project focusing on {', '.join(skills[:3])}.",
                "technologies": skills[:3],
                "focus_areas": [f"Deep dive into design and implementation of {p}."]
            })

    if not discovered_projects:
        discovered_projects.append({
            "name": "Primary Engineering Platform",
            "description": f"System architecture and development utilizing {', '.join(skills[:4])}.",
            "technologies": skills[:4] if skills else ["Python", "FastAPI"],
            "focus_areas": ["Architecture tradeoffs", "Scaling bottlenecks", "Deployment pipeline"]
        })

    # 5. Adaptive Planning against Job Description
    jd_id = (payload.job_description_id or "").lower()
    adaptive_priority = "General Engineering & Full-Stack"
    if "ai" in jd_id or "ml" in jd_id or any("ai" in s.lower() or "llm" in s.lower() or "rag" in s.lower() for s in skills):
        adaptive_priority = "AI/ML Systems, RAG Pipelines, Vector Databases & Model Evaluation"
    elif "backend" in jd_id or "swe" in jd_id:
        adaptive_priority = "Distributed Systems, High-Concurrency APIs, Caching & Scalable Database Design"
    elif "platform" in jd_id or "devops" in jd_id or "cloud" in jd_id:
        adaptive_priority = "Kubernetes Infrastructure, Cloud Deployment, CI/CD Pipelines & Observability"

    candidate_summary = (
        f"Experienced software engineer ({cand_name}) with comprehensive technical background spanning "
        f"{', '.join(found_domains[:4])}. Demonstrated expertise across {len(discovered_projects)} primary engineering projects "
        f"and mastery in {len(skills)} technical competencies. Adaptive plan prioritized for {adaptive_priority} role alignment."
    )

    # 6. Call LLM to synthesize the objective steps and refine plan structure
    prompt = f"""
    You are an expert AI Interview Planner. Generate a comprehensive, adaptive interview plan for Conductor Agent.
    
    Candidate Summary: {candidate_summary}
    Candidate Skills: {', '.join(skills)}
    Discovered Projects: {json.dumps(discovered_projects)}
    Retrieved RAG Resume Context: {rag_retrieved_context}
    Retrieved RAG Rubrics: {rubrics_context}
    Adaptive Priority: {adaptive_priority}
    
    Output MUST be a valid JSON object matching exactly this schema:
    {{
        "candidate_summary": "{candidate_summary}",
        "technical_domains": {json.dumps(found_domains)},
        "projects_to_explore": {json.dumps(discovered_projects)},
        "competencies": {json.dumps(competencies_list)},
        "steps": [
            {{
                "step_number": 1,
                "objective": "Evaluate Background & Technical Foundations",
                "focus_area": "Candidate Career Walkthrough & Core Technologies",
                "skills_probed": {json.dumps(skills[:4] if skills else ['Python', 'System Architecture'])},
                "topics_to_explore": [
                    "Examine career trajectory and ownership of technical outcomes.",
                    "Verify hands-on depth across core programming languages and frameworks."
                ],
                "rubric_anchor": "Assess clarity of communication, technical rigor, and authentic contribution."
            }},
            {{
                "step_number": 2,
                "objective": "Deep Dive into Primary Project Architecture",
                "focus_area": "Project Deep Dive: Core Project",
                "skills_probed": {json.dumps(discovered_projects[0].get('technologies', skills[:3]) if discovered_projects else skills[:3])},
                "topics_to_explore": [
                    "Analyze architectural decisions, data flow, and technology selection tradeoffs.",
                    "Probe handling of system bottlenecks, latency, and failure recovery."
                ],
                "rubric_anchor": "Evaluate architectural maturity, system design tradeoffs, and engineering depth."
            }},
            {{
                "step_number": 3,
                "objective": "Assess Adaptive Domain Priority & Distributed Systems",
                "focus_area": "Domain Evaluation: {adaptive_priority}",
                "skills_probed": {json.dumps(skills[2:6] if len(skills)>3 else skills)},
                "topics_to_explore": [
                    "Examine deep domain concepts anchored around target role requirements.",
                    "Investigate scalability patterns, caching strategies, and production observability."
                ],
                "rubric_anchor": "Check for advanced engineering mastery, edge-case awareness, and best practices."
            }},
            {{
                "step_number": 4,
                "objective": "Evaluate Secondary Project & Engineering Versatility",
                "focus_area": "Project Exploration: Secondary Project",
                "skills_probed": {json.dumps(discovered_projects[1].get('technologies', skills[:3]) if len(discovered_projects)>1 else skills[:3])},
                "topics_to_explore": [
                    "Explore secondary project contributions and cross-domain integrations.",
                    "Discuss database schemas, API performance, or deployment workflows."
                ],
                "rubric_anchor": "Assess versatility, practical execution speed, and problem-solving resilience."
            }},
            {{
                "step_number": 5,
                "objective": "Evaluate Behavioral Competencies & Team Collaboration",
                "focus_area": "Behavioral Dynamics, Leadership & Role Alignment",
                "skills_probed": ["Leadership", "Conflict Resolution", "Code Reviews", "Ownership"],
                "topics_to_explore": [
                    "Explore handling of technical disagreements, tight deadlines, or shifting requirements.",
                    "Discuss mentorship, collaborative code reviews, and candidate Q&A."
                ],
                "rubric_anchor": "Evaluate emotional intelligence, teamwork mindset, and organizational fit."
            }}
        ]
    }}
    
    IMPORTANT: Do NOT generate static interview questions. Only generate objectives, focus areas, competencies to evaluate, and topic sequencing. Output ONLY valid JSON.
    """

    plan_steps = []
    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            resp = await client.post(
                f"{settings.MODEL_SERVER_URL}/api/generate",
                json={"model": settings.MODEL_NAME, "prompt": prompt, "stream": False, "format": "json"}
            )
            if resp.status_code == 200:
                result = resp.json()
                raw_resp = result.get("response", "").strip()
                if not raw_resp and result.get("thinking"):
                    raw_resp = result.get("thinking", "").strip()
                
                # Strip markdown code fences if present
                if raw_resp.startswith("```"):
                    lines = raw_resp.split("\n")
                    if lines[0].startswith("```"):
                        lines = lines[1:]
                    if lines and lines[-1].strip().startswith("```"):
                        lines = lines[:-1]
                    raw_resp = "\n".join(lines).strip()
                
                parsed = json.loads(raw_resp)
                if isinstance(parsed.get("steps"), list) and len(parsed.get("steps")) > 0:
                    plan_steps = parsed.get("steps")
                if parsed.get("candidate_summary"):
                    c_sum = parsed.get("candidate_summary")
                    if isinstance(c_sum, dict):
                        candidate_summary = c_sum.get("summary") or c_sum.get("text") or json.dumps(c_sum)
                    else:
                        candidate_summary = str(c_sum)
                if parsed.get("technical_domains"):
                    t_doms = parsed.get("technical_domains")
                    if isinstance(t_doms, list):
                        found_domains = [str(x) for x in t_doms]
                if parsed.get("projects_to_explore"):
                    p_explore = parsed.get("projects_to_explore")
                    if isinstance(p_explore, list):
                        discovered_projects = p_explore
                if parsed.get("competencies"):
                    comps = parsed.get("competencies")
                    if isinstance(comps, list):
                        competencies_list = comps
    except Exception as e:
        import traceback
        traceback.print_exc()
        print(f"LLM synthesis offline/timeout ({e}). Using deterministic rich RAG + profile synthesis.")

    # Fallback to rich deterministic steps if LLM did not return valid steps
    if not plan_steps or not isinstance(plan_steps, list) or (len(plan_steps) > 0 and isinstance(plan_steps[0], str)):
        proj_1 = discovered_projects[0] if len(discovered_projects) > 0 else {"name": "Primary Platform", "technologies": skills[:3]}
        proj_2 = discovered_projects[1] if len(discovered_projects) > 1 else proj_1

        plan_steps = [
            {
                "step_number": 1,
                "objective": "Evaluate Background & Technical Foundations",
                "focus_area": "Candidate Career Walkthrough & Core Technologies",
                "skills_probed": skills[:4] if skills else ["Python", "FastAPI", "Kubernetes"],
                "topics_to_explore": [
                    "Examine career progression and authentic ownership of engineering outcomes.",
                    "Verify hands-on technical depth across primary languages and frameworks listed on resume."
                ],
                "rubric_anchor": "Assess clarity of communication, technical rigor, and authentic contribution."
            },
            {
                "step_number": 2,
                "objective": "Deep Dive into Primary Project Architecture",
                "focus_area": f"Project Deep Dive: {proj_1['name']}",
                "skills_probed": proj_1["technologies"],
                "topics_to_explore": [
                    f"Analyze architectural decisions, data flow, and technology selection tradeoffs in {proj_1['name']}.",
                    "Probe handling of system bottlenecks, concurrency, latency, and failure recovery."
                ],
                "rubric_anchor": "Evaluate architectural maturity, system design tradeoffs, and engineering depth."
            },
            {
                "step_number": 3,
                "objective": f"Assess Adaptive Domain Priority ({adaptive_priority[:30]}...)",
                "focus_area": f"Domain Evaluation: {adaptive_priority}",
                "skills_probed": skills[2:7] if len(skills)>3 else skills,
                "topics_to_explore": [
                    f"Examine deep domain mastery anchored around {adaptive_priority}.",
                    "Investigate scalability patterns, caching strategies, and production observability."
                ],
                "rubric_anchor": "Check for advanced engineering mastery, edge-case awareness, and adherence to best practices."
            },
            {
                "step_number": 4,
                "objective": "Evaluate Secondary Project & Engineering Versatility",
                "focus_area": f"Project Exploration: {proj_2['name']}",
                "skills_probed": proj_2["technologies"],
                "topics_to_explore": [
                    f"Explore secondary project contributions and cross-domain integrations in {proj_2['name']}.",
                    "Discuss database schemas, API performance tuning, or infrastructure deployments."
                ],
                "rubric_anchor": "Assess versatility, practical execution speed, and problem-solving resilience."
            },
            {
                "step_number": 5,
                "objective": "Evaluate Behavioral Competencies & Team Collaboration",
                "focus_area": "Behavioral Dynamics, Leadership & Role Alignment",
                "skills_probed": ["Leadership", "Conflict Resolution", "Code Reviews", "Mentorship", "Ownership"],
                "topics_to_explore": [
                    "Explore real-world scenarios handling technical disagreements, tight deadlines, or shifting requirements.",
                    "Discuss cross-functional collaboration, collaborative code reviews, and answer candidate Q&A."
                ],
                "rubric_anchor": "Evaluate emotional intelligence, teamwork mindset, leadership maturity, and cultural alignment."
            }
        ]

    # Use the caller's session when present.  Without this, a plan can be
    # stored against a different active session from the orchestrator's one.
    session = None
    if payload.session_id:
        session = db.query(InterviewSession).filter(
            InterviewSession.id == payload.session_id
        ).first()
        if session and session.candidate_id != payload.candidate_id:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="The supplied session belongs to a different candidate."
            )
        if not session:
            session = InterviewSession(
                id=payload.session_id,
                candidate_id=payload.candidate_id,
                status="Active",
            )
            db.add(session)
            db.commit()
            db.refresh(session)

    if not session:
        session = db.query(InterviewSession).filter(
            InterviewSession.candidate_id == payload.candidate_id,
            InterviewSession.status == "Active"
        ).first()
    if not session:
        session = InterviewSession(candidate_id=payload.candidate_id, status="Active")
        db.add(session)
        db.commit()
        db.refresh(session)

    # 8. Save comprehensive plan structure in PostgreSQL
    full_plan_store = {
        "candidate_summary": candidate_summary,
        "technical_domains": found_domains,
        "projects_to_explore": discovered_projects,
        "competencies": competencies_list,
        "steps": plan_steps
    }
    db_plan = db.query(InterviewPlan).filter(InterviewPlan.session_id == session.id).first()
    if db_plan:
        db_plan.steps_order_json = full_plan_store
        db_plan.current_step_index = 0
    else:
        db_plan = InterviewPlan(
            session_id=session.id,
            steps_order_json=full_plan_store,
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

    # 9. Return comprehensive response matching exact user requirement
    return CreatePlanResponse(
        plan_id=db_plan.id,
        session_id=session.id,
        candidate_summary=candidate_summary,
        technical_domains=found_domains,
        projects_to_explore=discovered_projects,
        competencies=competencies_list,
        steps=plan_steps,
        current_step_index=0
    )

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8050)
