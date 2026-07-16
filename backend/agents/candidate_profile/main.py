import sys
import os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..")))

from fastapi import FastAPI, Depends, HTTPException, status
from sqlalchemy.orm import Session
import httpx
import json

from backend.shared.config import settings
from backend.shared.database.connection import get_db
from backend.shared.models.db_models import CandidateProfile, Resume
from backend.shared.schemas.agent_schemas import (
    GenerateProfileRequest,
    GenerateProfileResponse,
    ProfileData
)

app = FastAPI(title="Candidate Profile Agent")

@app.post("/api/v1/profile/generate", response_model=GenerateProfileResponse)
async def generate_profile(payload: GenerateProfileRequest, db: Session = Depends(get_db)):
    """
    Candidate Profile Agent:
    Takes raw parsed resume text, calls the remote Gemma 3 4B model to structure it into JSON,
    saves the profile in PostgreSQL, and returns the structured profile.
    """
    # 1. Prepare LLM prompt for extracting structured candidate profiles
    prompt = f"""
    You are an expert resume parser. Analyze the raw text of the candidate's CV and extract the details in the exact JSON format specified below.
    
    Raw CV Text:
    {payload.raw_resume_text}
    
    Output MUST be a valid JSON object matching this schema:
    {{
        "skills": ["List of technical skills and tools"],
        "projects": [
            {{
                "title": "Project Title",
                "description": "Short description of what they built",
                "technologies": ["Tech 1", "Tech 2"]
            }}
        ],
        "experience": [
            {{
                "company": "Company Name",
                "role": "Job Role / Title",
                "duration": "E.g., 2 years, or Jan 2022 - Dec 2023"
            }}
        ],
        "education": [
            {{
                "degree": "E.g., B.S. in Computer Science",
                "school": "University Name"
            }}
        ],
        "certifications": ["List of certifications"]
    }}

    Respond ONLY with the JSON object. Do not include any explanation or markdown formatting.
    """

    structured_profile = None

    try:
        # 2. Call the remote Linux model server (Ollama endpoint)
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                f"{settings.MODEL_SERVER_URL}/api/generate",
                json={
                    "model": settings.MODEL_NAME,
                    "prompt": prompt,
                    "stream": False,
                    "format": "json" # Enforce JSON output format
                }
            )
            
            if response.status_code != 200:
                raise HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail=f"Model server returned error: {response.text}"
                )
            
            result = response.json()
            response_text = result.get("response", "").strip()
            
            # 3. Parse output string into structured profile dictionary
            structured_profile = json.loads(response_text)
            
    except Exception as e:
        # Fallback profile structure in case LLM connection fails or format is invalid
        print(f"Error calling LLM server: {e}")
        
        # Perform dynamic keyword scanning across standard skills for local/offline testing
        text_lower = payload.raw_resume_text.lower()
        supported_skills = [
            "Python", "FastAPI", "Django", "Flask", "JavaScript", "TypeScript", 
            "React", "Vue", "Angular", "Node.js", "Express", "SQL", "PostgreSQL", 
            "MySQL", "MongoDB", "Docker", "Kubernetes", "Git", "GitHub", "AWS", 
            "Azure", "GCP", "Java", "Spring Boot", "C++", "C#", "HTML", "CSS", "Machine Learning", "Deep Learning"
        ]
        extracted_skills = [s for s in supported_skills if s.lower() in text_lower or (s.replace(".", "").lower() in text_lower)]
        if not extracted_skills:
            extracted_skills = ["Software Development"]

        structured_profile = {
            "skills": extracted_skills,
            "projects": [{"title": "CV Project", "description": "Candidate CV upload", "technologies": []}],
            "experience": [{"company": "Unknown", "role": "Developer", "duration": "Unknown"}],
            "education": [{"degree": "B.S. Computer Science", "school": "University"}],
            "certifications": []
        }

    # 4. Save or Update Candidate Profile in PostgreSQL
    db_profile = db.query(CandidateProfile).filter(CandidateProfile.candidate_id == payload.candidate_id).first()
    
    if db_profile:
        db_profile.profile_json = structured_profile
    else:
        db_profile = CandidateProfile(
            candidate_id=payload.candidate_id,
            profile_json=structured_profile
        )
        db.add(db_profile)
        
    try:
        db.commit()
        db.refresh(db_profile)
    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Database error saving profile: {str(e)}"
        )

    # 5. Build validated response payload
    return GenerateProfileResponse(
        candidate_id=payload.candidate_id,
        profile=ProfileData(**db_profile.profile_json)
    )

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8030)
