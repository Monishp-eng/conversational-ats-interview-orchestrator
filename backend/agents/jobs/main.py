import sys
import os
import uuid
import json
import logging
from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field
from fastapi import FastAPI, Depends, HTTPException, status
from sqlalchemy.orm import Session

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..")))

from backend.shared.config import settings
from backend.shared.database.connection import get_db
from backend.shared.models.db_models import Job, JobCriteria, AuditLog
from backend.shared.llm_factory import call_llm

logger = logging.getLogger("jobs_agent")
app = FastAPI(title="Jobs & Criteria Management Agent")

# Pydantic Schemas
class JobCriteriaSchema(BaseModel):
    required_skills: List[str] = Field(default_factory=list)
    preferred_skills: List[str] = Field(default_factory=list)
    min_experience: float = 0.0
    requirements: Dict[str, Any] = Field(default_factory=dict) # Certifications, Degree
    score_weights: Dict[str, float] = Field(default_factory=lambda: {
        "required_skills": 0.45,
        "experience": 0.20,
        "projects": 0.15,
        "preferred_skills": 0.10,
        "education": 0.10
    })

class JobCreateRequest(BaseModel):
    title: str
    department: Optional[str] = None
    location: Optional[str] = None
    description: str
    criteria: JobCriteriaSchema

class JobUpdateRequest(BaseModel):
    title: str
    department: Optional[str] = None
    location: Optional[str] = None
    description: str
    status: Optional[str] = "Active"
    criteria: JobCriteriaSchema

class JobDetailResponse(BaseModel):
    id: str
    title: str
    department: Optional[str]
    location: Optional[str]
    description: str
    status: str
    creator: Optional[str]
    version: int
    created_at: str
    criteria: JobCriteriaSchema

class ExtractSkillsRequest(BaseModel):
    description: str
    provider: Optional[str] = "local"

class ExtractSkillsResponse(BaseModel):
    required_skills: List[str]
    preferred_skills: List[str]
    min_experience: float
    requirements: Dict[str, Any]

# Utility to log audited recruiter actions
def audit_recruiter_action(db: Session, recruiter: str, action: str, details: dict):
    try:
        log = AuditLog(
            user_email=recruiter,
            action=action,
            details=details
        )
        db.add(log)
        db.commit()
    except Exception as e:
        logger.error(f"Failed to save audit log: {e}")

@app.post("/api/v1/jobs", response_model=JobDetailResponse, status_code=status.HTTP_201_CREATED)
async def create_job(payload: JobCreateRequest, db: Session = Depends(get_db)):
    recruiter_email = "recruiter@ai-ats.com" # Default fallback
    
    job_id = str(uuid.uuid4())
    db_job = Job(
        id=job_id,
        title=payload.title,
        department=payload.department,
        location=payload.location,
        description=payload.description,
        status="Active",
        creator=recruiter_email,
        version=1
    )
    
    db_criteria = JobCriteria(
        id=str(uuid.uuid4()),
        job_id=job_id,
        version=1,
        required_skills=payload.criteria.required_skills,
        preferred_skills=payload.criteria.preferred_skills,
        min_experience=payload.criteria.min_experience,
        requirements=payload.criteria.requirements,
        score_weights=payload.criteria.score_weights
    )
    
    try:
        db.add(db_job)
        db.add(db_criteria)
        db.commit()
        db.refresh(db_job)
        db.refresh(db_criteria)
        
        audit_recruiter_action(db, recruiter_email, "create_job", {"job_id": job_id, "title": payload.title})
        
        return JobDetailResponse(
            id=db_job.id,
            title=db_job.title,
            department=db_job.department,
            location=db_job.location,
            description=db_job.description,
            status=db_job.status,
            creator=db_job.creator,
            version=db_job.version,
            created_at=db_job.created_at.isoformat() if db_job.created_at else "",
            criteria=JobCriteriaSchema(
                required_skills=db_criteria.required_skills or [],
                preferred_skills=db_criteria.preferred_skills or [],
                min_experience=db_criteria.min_experience or 0.0,
                requirements=db_criteria.requirements or {},
                score_weights=db_criteria.score_weights or {}
            )
        )
    except Exception as e:
        db.rollback()
        logger.error(f"Failed to create job: {e}")
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")

@app.get("/api/v1/jobs", response_model=List[JobDetailResponse])
async def list_jobs(db: Session = Depends(get_db)):
    jobs = db.query(Job).all()
    results = []
    for job in jobs:
        # Retrieve the criteria version that matches the job's current version
        criteria = db.query(JobCriteria).filter(
            JobCriteria.job_id == job.id,
            JobCriteria.version == job.version
        ).first()
        
        if not criteria:
            criteria = db.query(JobCriteria).filter(JobCriteria.job_id == job.id).order_by(JobCriteria.version.desc()).first()
            
        results.append(
            JobDetailResponse(
                id=job.id,
                title=job.title,
                department=job.department,
                location=job.location,
                description=job.description,
                status=job.status,
                creator=job.creator,
                version=job.version,
                created_at=job.created_at.isoformat() if job.created_at else "",
                criteria=JobCriteriaSchema(
                    required_skills=criteria.required_skills if criteria else [],
                    preferred_skills=criteria.preferred_skills if criteria else [],
                    min_experience=criteria.min_experience if criteria else 0.0,
                    requirements=criteria.requirements if criteria else {},
                    score_weights=criteria.score_weights if criteria else {}
                )
            )
        )
    return results

@app.get("/api/v1/jobs/{job_id}", response_model=JobDetailResponse)
async def get_job(job_id: str, db: Session = Depends(get_db)):
    job = db.query(Job).filter(Job.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found.")
        
    criteria = db.query(JobCriteria).filter(
        JobCriteria.job_id == job.id,
        JobCriteria.version == job.version
    ).first()
    
    if not criteria:
        criteria = db.query(JobCriteria).filter(JobCriteria.job_id == job.id).order_by(JobCriteria.version.desc()).first()
        
    return JobDetailResponse(
        id=job.id,
        title=job.title,
        department=job.department,
        location=job.location,
        description=job.description,
        status=job.status,
        creator=job.creator,
        version=job.version,
        created_at=job.created_at.isoformat() if job.created_at else "",
        criteria=JobCriteriaSchema(
            required_skills=criteria.required_skills if criteria else [],
            preferred_skills=criteria.preferred_skills if criteria else [],
            min_experience=criteria.min_experience if criteria else 0.0,
            requirements=criteria.requirements if criteria else {},
            score_weights=criteria.score_weights if criteria else {}
        )
    )

@app.put("/api/v1/jobs/{job_id}", response_model=JobDetailResponse)
async def update_job(job_id: str, payload: JobUpdateRequest, db: Session = Depends(get_db)):
    job = db.query(Job).filter(Job.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found.")
        
    recruiter_email = "recruiter@ai-ats.com"
    
    # Increment version
    new_version = job.version + 1
    job.title = payload.title
    job.department = payload.department
    job.location = payload.location
    job.description = payload.description
    job.status = payload.status or "Active"
    job.version = new_version
    
    db_criteria = JobCriteria(
        id=str(uuid.uuid4()),
        job_id=job.id,
        version=new_version,
        required_skills=payload.criteria.required_skills,
        preferred_skills=payload.criteria.preferred_skills,
        min_experience=payload.criteria.min_experience,
        requirements=payload.criteria.requirements,
        score_weights=payload.criteria.score_weights
    )
    
    try:
        db.add(db_criteria)
        db.commit()
        db.refresh(job)
        db.refresh(db_criteria)
        
        audit_recruiter_action(db, recruiter_email, "update_job", {"job_id": job.id, "new_version": new_version})
        
        return JobDetailResponse(
            id=job.id,
            title=job.title,
            department=job.department,
            location=job.location,
            description=job.description,
            status=job.status,
            creator=job.creator,
            version=job.version,
            created_at=job.created_at.isoformat() if job.created_at else "",
            criteria=JobCriteriaSchema(
                required_skills=db_criteria.required_skills or [],
                preferred_skills=db_criteria.preferred_skills or [],
                min_experience=db_criteria.min_experience or 0.0,
                requirements=db_criteria.requirements or {},
                score_weights=db_criteria.score_weights or {}
            )
        )
    except Exception as e:
        db.rollback()
        logger.error(f"Failed to update job: {e}")
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")

@app.delete("/api/v1/jobs/{job_id}")
async def delete_job(job_id: str, db: Session = Depends(get_db)):
    job = db.query(Job).filter(Job.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found.")
        
    try:
        db.delete(job)
        db.commit()
        
        audit_recruiter_action(db, "recruiter@ai-ats.com", "delete_job", {"job_id": job_id})
        return {"status": "success", "message": "Job deleted successfully"}
    except Exception as e:
        db.rollback()
        logger.error(f"Failed to delete job: {e}")
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")

@app.post("/api/v1/jobs/extract-skills", response_model=ExtractSkillsResponse)
async def extract_skills(payload: ExtractSkillsRequest):
    prompt = f"""
    Analyze the following Job Description text and extract structured criteria including:
    1. 'required_skills': Minimum 3 to maximum 10 required skills (technologies, tools, core methods).
    2. 'preferred_skills': Additional preferred or nice-to-have skills.
    3. 'min_experience': Minimum years of experience as a number (e.g. 3.0, 5.0). Deduce from keywords like "3 years of experience" or similar. Default to 0.0 if not specified.
    4. 'requirements': Must-have certifications or educational qualifications (e.g. B.S., MS., AWS Certified). Return this as a key-value dictionary where keys are things like "education" or "certifications" and values are lists of strings.

    Job Description:
    {payload.description}

    Output format must be a single, valid JSON object in this exact layout:
    {{
        "required_skills": ["skill1", "skill2"],
        "preferred_skills": ["skill3"],
        "min_experience": 3.0,
        "requirements": {{
            "education": ["Bachelor's in Mechanical Engineering"],
            "certifications": ["NX CAD Certification"]
        }}
    }}

    Respond ONLY with the JSON object. Do not include any explanations or markdown syntax like ```json.
    """
    
    try:
        raw_response = await call_llm(prompt, provider=payload.provider, response_format="json")
        data = json.loads(raw_response)
        
        return ExtractSkillsResponse(
            required_skills=data.get("required_skills") or [],
            preferred_skills=data.get("preferred_skills") or [],
            min_experience=float(data.get("min_experience") or 0.0),
            requirements=data.get("requirements") or {}
        )
    except Exception as e:
        logger.error(f"Failed to extract skills via LLM: {e}")
        # Return fallback values
        return ExtractSkillsResponse(
            required_skills=["Software Engineering"],
            preferred_skills=[],
            min_experience=0.0,
            requirements={}
        )

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8010)
